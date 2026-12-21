"""Find qualifying stays, split stays, and group options in a Snapshot.

Rules (all verified against ReserveOhio's live data, Dec 2026):
  * A night is usable only if ReserveOhio marks it free (IsFree).
  * A reservation can only START on or before the 6-month window edge
    (snapshot.last_bookable_arrival), but may run past it, up to max_stay nights.
  * Each reservation must be at least as long as the largest "minimum stay"
    of the nights it covers.
"""
from __future__ import annotations

import datetime as dt
import itertools
from dataclasses import dataclass, field

from .config import Booking, Config
from .reserveohio import Snapshot
from .sites import Proximity, SiteBook, group_proximity

DAY = dt.timedelta(days=1)


# ---------------------------------------------------------------- date ranges

@dataclass(frozen=True, order=True)
class DateRange:
    arrival: dt.date
    departure: dt.date

    @property
    def nights(self) -> int:
        return (self.departure - self.arrival).days

    def night_dates(self) -> list[dt.date]:
        return [self.arrival + i * DAY for i in range(self.nights)]

    @property
    def key(self) -> str:
        return f"{self.arrival.isoformat()}_{self.departure.isoformat()}"

    def label(self) -> str:
        a, d = self.arrival, self.departure
        return f"{a:%a %b} {a.day} → {d:%a %b} {d.day} ({self.nights} nights)"


def candidate_ranges(cfg: Config) -> list[DateRange]:
    """Every arrival/departure pair inside the configured bounds."""
    out = []
    a = cfg.earliest_arrival
    while a <= cfg.last_arrival:
        for n in range(cfg.min_nights, cfg.max_nights + 1):
            d = a + n * DAY
            if d <= cfg.latest_departure:
                out.append(DateRange(a, d))
        a += DAY
    return out


def is_preferred(cfg: Config, r: DateRange) -> bool:
    return r.arrival == cfg.preferred_arrival and r.departure == cfg.preferred_departure


def date_distance(cfg: Config, r: DateRange) -> int:
    """Days away from the preferred stay (0 = exactly the preferred dates)."""
    return abs((r.arrival - cfg.preferred_arrival).days) + abs((r.departure - cfg.preferred_departure).days)


def date_rank_key(cfg: Config, r: DateRange):
    return (date_distance(cfg, r), -r.nights, r.arrival)


# ---------------------------------------------------------------- eligibility

@dataclass
class Context:
    cfg: Config
    snap: Snapshot
    book: SiteBook
    bookings: list[Booking] = field(default_factory=list)

    def __post_init__(self):
        self.eligible = {}
        for s in self.snap.sites.values():
            if s.number is None or not s.web_bookable:
                continue
            if s.type_name not in self.cfg.allowed_types:
                continue
            if s.number in self.cfg.excluded_sites:
                continue
            self.eligible[s.number] = s
        self.held = {(b.site, night) for b in self.bookings for night in DateRange(b.arrival, b.departure).night_dates()}

    def free(self, site: int, night: dt.date) -> bool:
        s = self.eligible.get(site)
        return bool(s and s.is_free(night)) and (site, night) not in self.held

    def segment_ok(self, site: int, start: dt.date, end: dt.date) -> bool:
        """Can `site` be reserved for nights start..end-1 as ONE reservation right now?"""
        n = (end - start).days
        if n < 1 or n > self.snap.max_stay or start > self.snap.last_bookable_arrival:
            return False
        nights = [start + i * DAY for i in range(n)]
        if not all(self.free(site, x) for x in nights):
            return False
        s = self.eligible[site]
        return n >= max(s.min_stay(x) for x in nights)

    def type_of(self, site: int) -> str:
        info = self.book.get(site)
        if info:
            return info.type_short
        t = self.eligible[site].type_name
        return {"Campsite Electric": "Electric", "Campsite Full Hookup": "Full hookup"}.get(t, t)


# ---------------------------------------------------------------- single-site stays

@dataclass(frozen=True)
class Stay:
    site: int
    range: DateRange

    @property
    def key(self) -> str:
        return f"single:{self.site}:{self.range.key}"


def single_stays(ctx: Context, ranges: list[DateRange]) -> dict[DateRange, list[int]]:
    """For each date range, the sites free for the whole stay (sorted)."""
    out = {}
    for r in ranges:
        sites = sorted(s for s in ctx.eligible if ctx.segment_ok(s, r.arrival, r.departure))
        if sites:
            out[r] = sites
    return out


# ---------------------------------------------------------------- split stays

@dataclass(frozen=True)
class Segment:
    site: int
    start: dt.date
    end: dt.date

    @property
    def nights(self) -> int:
        return (self.end - self.start).days


@dataclass(frozen=True)
class Itinerary:
    range: DateRange
    segments: tuple[Segment, ...]
    move_distance_m: float

    @property
    def moves(self) -> int:
        return len(self.segments) - 1

    @property
    def key(self) -> str:
        parts = ",".join(f"{s.site}@{s.start.isoformat()}/{s.end.isoformat()}" for s in self.segments)
        return f"split:{self.range.key}:{parts}"

    def has_gap(self) -> bool:
        if self.segments[0].start != self.range.arrival or self.segments[-1].end != self.range.departure:
            return True
        return any(a.end != b.start for a, b in zip(self.segments, self.segments[1:]))


def best_itinerary(ctx: Context, r: DateRange, max_moves: int) -> Itinerary | None:
    """Fewest moves, then shortest walking distance between consecutive sites.
    Only continuous chains (no missing nights) are ever returned."""
    nights = r.night_dates()
    n = len(nights)
    # state: (position, last_site) -> (segments_used, distance, path)
    best: dict[tuple[int, int | None], tuple[int, float, tuple]] = {(0, None): (0, 0.0, ())}
    for pos in range(n):
        states = [(k, v) for k, v in best.items() if k[0] == pos]
        if not states:
            continue
        free_now = [s for s in ctx.eligible if ctx.free(s, nights[pos])]
        for (p, last), (segs, dist, path) in states:
            if segs >= max_moves + 1:
                continue
            for s in free_now:
                if s == last:
                    continue
                step = 0.0
                if last is not None:
                    d = ctx.book.distance(last, s)
                    step = d if d is not None else 10_000.0
                end = pos
                while end < n and ctx.free(s, nights[end]):
                    end += 1
                for stop in range(pos + 1, end + 1):
                    if not ctx.segment_ok(s, nights[pos], nights[pos] + (stop - pos) * DAY):
                        continue
                    cand = (segs + 1, dist + step, path + (Segment(s, nights[pos], nights[pos] + (stop - pos) * DAY),))
                    key = (stop, s)
                    if key not in best or (cand[0], cand[1], _path_key(cand[2])) < (best[key][0], best[key][1], _path_key(best[key][2])):
                        best[key] = cand
    finals = [v for k, v in best.items() if k[0] == n and k[1] is not None]
    if not finals:
        return None
    segs, dist, path = min(finals, key=lambda v: (v[0], v[1], _path_key(v[2])))
    it = Itinerary(r, path, dist)
    assert not it.has_gap()
    return it


def _path_key(path):
    # prefer longer first segment (fewer early moves), then lower site numbers
    return tuple((-s.nights, s.site) for s in path)


# ---------------------------------------------------------------- groups

@dataclass(frozen=True)
class GroupOption:
    range: DateRange
    sites: tuple[int, ...]          # all sites incl. already-booked ones
    booked: tuple[int, ...]         # subset already booked by you
    proximity: Proximity

    @property
    def size(self) -> int:
        return len(self.sites)

    @property
    def new_sites(self) -> tuple[int, ...]:
        return tuple(s for s in self.sites if s not in self.booked)

    @property
    def key(self) -> str:
        return f"group:{self.range.key}:{'-'.join(map(str, self.sites))}"


@dataclass
class GroupResult:
    range: DateRange
    available: list[int]            # sites free for every night of this range
    booked: list[int]               # sites you already hold for exactly these dates
    options: dict[int, list[GroupOption]]   # group size -> best options (up to 3)
    desired: int
    minimum: int

    @property
    def total(self) -> int:
        return len(self.available) + len(self.booked)

    @property
    def best(self) -> GroupOption | None:
        for size in sorted(self.options, reverse=True):
            if self.options[size]:
                return self.options[size][0]
        return None

    @property
    def status(self) -> str:
        if self.total >= self.desired:
            return "complete"
        if self.total >= self.minimum:
            return "complete-min"
        return "partial"

    def needed_for(self, n: int) -> int:
        return max(0, n - self.total)

    @property
    def key(self) -> str:
        return f"grouprange:{self.range.key}"


def _best_groups(ctx: Context, r: DateRange, fixed: list[int], pool: list[int], k: int, keep: int = 3) -> list[GroupOption]:
    """Choose k sites from pool (plus the fixed, already-booked ones) that are
    as close together as possible. Exhaustive for small pools, otherwise a
    greedy nearest-neighbour search from every starting site."""
    if k <= 0:
        combos = [()]
    elif len(pool) <= 14:
        combos = itertools.combinations(sorted(pool), k)
    else:
        seen = set()
        seeds = [(f,) for f in fixed] if fixed else [(p,) for p in pool]
        combos = []
        for seed in seeds:
            chosen = list(fixed)
            if not fixed:
                chosen = [seed[0]]
            picks = [c for c in chosen if c in pool]
            while len(picks) < k:
                rest = [p for p in pool if p not in chosen]
                if not rest:
                    break
                def cost(p):
                    ds = [ctx.book.distance(p, c) for c in chosen]
                    ds = [d if d is not None else 1e7 for d in ds]
                    return (max(ds), sum(ds), p)
                nxt = min(rest, key=cost)
                chosen.append(nxt)
                picks.append(nxt)
            t = tuple(sorted(picks))
            if len(t) == k and t not in seen:
                seen.add(t)
                combos.append(t)
    opts = []
    for c in combos:
        sites = tuple(sorted(set(c) | set(fixed)))
        prox = group_proximity(ctx.book, sites, ctx.cfg.walking_meters)
        opts.append(GroupOption(r, sites, tuple(sorted(fixed)), prox))
    opts.sort(key=lambda o: (o.proximity.sort_key, o.sites))
    return opts[:keep]


def group_results(ctx: Context, singles: dict[DateRange, list[int]], ranges: list[DateRange]) -> list[GroupResult]:
    cfg = ctx.cfg
    results = []
    for r in ranges:
        avail = singles.get(r, [])
        booked = sorted({b.site for b in ctx.bookings if b.arrival == r.arrival and b.departure == r.departure})
        if not avail and not booked:
            continue
        total = len(avail) + len(booked)
        options: dict[int, list[GroupOption]] = {}
        sizes = sorted({min(total, cfg.desired_sites), min(total, cfg.minimum_full_group)}, reverse=True)
        for size in sizes:
            k = size - len(booked)
            if k < 0:
                continue
            options[size] = _best_groups(ctx, r, booked, avail, k)
        results.append(GroupResult(r, avail, booked, options, cfg.desired_sites, cfg.minimum_full_group))
    results.sort(key=lambda g: group_rank_key(cfg, g))
    return results


def group_rank_key(cfg: Config, g: GroupResult):
    """Your ranking: 1) number of sites, 2) length of stay, 3) proximity
    (then closeness to the preferred dates as a tie-breaker)."""
    best = g.best
    prox = best.proximity.sort_key if best else (9, 0, 0)
    return (-min(g.total, cfg.desired_sites), -g.range.nights, prox, date_rank_key(cfg, g.range))


# ---------------------------------------------------------------- backup watch

@dataclass
class BackupCandidate:
    site: int
    range: DateRange
    nearest: int | None          # which of your held sites it's closest to
    distance_m: float | None
    adjacent: bool

    @property
    def key(self) -> str:
        return f"backup:{self.site}:{self.range.key}"


@dataclass
class BackupResult:
    range: DateRange
    near_sites: list[int]
    candidates: list[BackupCandidate]          # nearest first
    best_add: list[int]                        # nearest sites to fill the group
    proximity: Proximity | None                # of near_sites + best_add
    needed_for: dict[int, int]                 # group size -> sites still missing


def backup_watch(ctx: Context) -> BackupResult | None:
    """Sites free for the whole backup stay, nearest to the sites you hold first."""
    bw = ctx.cfg.backup_watch
    if bw is None:
        return None
    r = DateRange(bw.arrival, bw.departure)
    near = list(bw.near_sites)
    cands = []
    for site in sorted(ctx.eligible):
        if site in near or not ctx.segment_ok(site, r.arrival, r.departure):
            continue
        best = None
        for h in near:
            d = ctx.book.distance(site, h)
            if d is not None and (best is None or d < best[1]):
                best = (h, d)
        adjacent = any(ctx.book.adjacency(site, h)[0] for h in near)
        cands.append(BackupCandidate(site, r, best[0] if best else None, best[1] if best else None, adjacent))
    cands.sort(key=lambda c: (not c.adjacent, c.distance_m if c.distance_m is not None else 1e9, c.site))
    want = max(0, ctx.cfg.desired_sites - len(near))
    best_add = [c.site for c in cands[:want]]
    prox = group_proximity(ctx.book, near + best_add, ctx.cfg.walking_meters) if best_add else None
    have = len(near) + len(cands)
    needed = {n: max(0, n - have) for n in sorted({ctx.cfg.minimum_full_group, ctx.cfg.desired_sites})}
    return BackupResult(r, near, cands, best_add, prox, needed)


# ---------------------------------------------------------------- everything at once

@dataclass
class Analysis:
    ranges: list[DateRange]
    singles: dict[DateRange, list[int]]
    itineraries: list[Itinerary]
    groups: list[GroupResult]
    window_edge: dt.date
    eligible_count: int
    backup: BackupResult | None = None

    def single_stays_ranked(self, cfg: Config) -> list[Stay]:
        stays = [Stay(s, r) for r, sites in self.singles.items() for s in sites]
        return sorted(stays, key=lambda st: (date_rank_key(cfg, st.range), st.site))


def analyze(cfg: Config, snap: Snapshot, book: SiteBook, bookings: list[Booking] | None = None) -> Analysis:
    ctx = Context(cfg, snap, book, bookings or [])
    ranges = candidate_ranges(cfg)
    singles = single_stays(ctx, ranges)
    itins = []
    if cfg.split_enabled and cfg.max_moves > 0:
        for r in ranges:
            if r in singles:
                continue  # a single site is always preferred
            if r.arrival > snap.last_bookable_arrival:
                continue
            it = best_itinerary(ctx, r, cfg.max_moves)
            if it:
                itins.append(it)
        itins.sort(key=lambda i: (date_rank_key(cfg, i.range), i.moves, i.move_distance_m))
    groups = group_results(ctx, singles, ranges)
    return Analysis(ranges, singles, itins, groups, snap.last_bookable_arrival, len(ctx.eligible),
                    backup_watch(ctx))
