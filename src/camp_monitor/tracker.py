"""Compare this check with the last one, update history, decide what to send.

Notification identity
  * single-site stay:  single:<site>:<arrival>_<departure>
  * split stay:        split:<arrival>_<departure>:<site@start/end,...>
  * group date range:  grouprange:<arrival>_<departure>
Rules
  * Something is announced when it is NEW or comes BACK after disappearing.
  * Unchanged availability is never re-announced.
  * The same opportunity is never announced more than once per
    `min_minutes_between_repeats` (default 60); if it flickers back within
    that time it is held and sent on a later check if still available.
  * Other sites/opportunities are never held back by one being throttled.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .analysis import Analysis, BackupCandidate, GroupResult, Itinerary, Stay
from .config import Config
from .sites import SiteBook
from .state import GroupRangeState, Opportunity, State, iso, parse_time


@dataclass
class Plan:
    singles: list[Stay] = field(default_factory=list)
    singles_back: set[str] = field(default_factory=set)       # keys that reappeared
    splits: list[Itinerary] = field(default_factory=list)
    gone: list[Opportunity] = field(default_factory=list)
    groups: list[tuple[GroupResult, str, int, int]] = field(default_factory=list)  # result, change, prev, max_seen
    backup_new: list[BackupCandidate] = field(default_factory=list)   # backup watch: newly free
    backup_back: set[str] = field(default_factory=set)
    backup_gone: list[Opportunity] = field(default_factory=list)

    def empty(self) -> bool:
        return not (self.singles or self.splits or self.gone or self.groups
                    or self.backup_new or self.backup_gone)


def single_summary(book: SiteBook, s: Stay, type_name: str) -> str:
    return f"Site {s.site} ({type_name}) · {s.range.label()}"


def split_summary(it: Itinerary) -> str:
    parts = " → ".join(f"Site {g.site} {g.start:%b} {g.start.day}–{g.end:%b} {g.end.day}" for g in it.segments)
    return f"{it.range.label()}: {parts}"


def _throttle_ok(o: Opportunity, now: dt.datetime, minutes: int) -> bool:
    last = parse_time(o.last_notified)
    return last is None or (now - last) >= dt.timedelta(minutes=minutes)


def update(state: State, cfg: Config, analysis: Analysis, book: SiteBook, now: dt.datetime,
           type_of) -> Plan:
    plan = Plan()
    now_s = iso(now)
    current: dict[str, tuple[str, str, object]] = {}
    for st in analysis.single_stays_ranked(cfg):
        current[st.key] = ("single", single_summary(book, st, type_of(st.site)), st)
    for it in analysis.itineraries:
        current[it.key] = ("split", split_summary(it), it)

    # --- appeared / still here / came back
    for key, (kind, summary, obj) in current.items():
        o = state.opportunities.get(key)
        dep = obj.range.departure.isoformat()
        if o is None:
            o = Opportunity(key=key, kind=kind, summary=summary, first_seen=now_s, last_seen=now_s,
                            departure=dep)
            state.opportunities[key] = o
            state.add_event(now, "new", key, summary)
        elif not o.available:
            o.available, o.gone_at = True, None
            o.reappeared_at, o.times_reappeared = now_s, o.times_reappeared + 1
            o.needs_notify, o.gone_notified = True, False
            state.add_event(now, "back", key, summary)
        o.last_seen, o.summary = now_s, summary
        if o.needs_notify and _throttle_ok(o, now, cfg.min_minutes_between_repeats):
            o.needs_notify = False
            o.last_notified = now_s
            if o.times_reappeared and kind == "single":
                plan.singles_back.add(key)
            (plan.singles if kind == "single" else plan.splits).append(obj)

    # --- disappeared
    for key, o in state.opportunities.items():
        if key not in current and o.available:
            o.available, o.gone_at = False, now_s
            state.add_event(now, "gone", key, o.summary)
            if cfg.notify_when_gone and o.last_notified and not o.gone_notified:
                o.gone_notified = True
                plan.gone.append(o)

    # --- groups (2+ sites; single sites are covered by individual alerts)
    seen_ranges = set()
    for g in analysis.groups:
        seen_ranges.add(g.key)
        gs = state.group_ranges.setdefault(g.key, GroupRangeState())
        best = list(g.best.sites) if g.best else []
        if g.total > gs.max_total:
            gs.max_total, gs.max_total_at = g.total, now_s
        prev_total = gs.last_notified_total
        gs.last_total, gs.last_sites = g.total, sorted(g.available + g.booked)
        if g.total < 2 and prev_total < 2:
            continue
        change = None
        if g.total > prev_total:
            change = "new" if prev_total == 0 else "increased"
        elif g.total < prev_total and cfg.notify_when_gone:
            change = "decreased"
        elif g.total == prev_total and best != gs.last_notified_best and g.total >= 2:
            change = "changed"
        if not change:
            continue
        last = parse_time(gs.last_notified)
        if last and (now - last) < dt.timedelta(minutes=cfg.min_minutes_between_repeats):
            continue  # held; compared again next check
        plan.groups.append((g, change, prev_total, gs.max_total))
        gs.last_notified, gs.last_notified_total, gs.last_notified_best = now_s, g.total, best

    for key, gs in state.group_ranges.items():
        if key not in seen_ranges:
            prev = gs.last_notified_total
            gs.last_total, gs.last_sites = 0, []
            if prev >= 2 and cfg.notify_when_gone:
                last = parse_time(gs.last_notified)
                if not last or (now - last) >= dt.timedelta(minutes=cfg.min_minutes_between_repeats):
                    gs.last_notified, gs.last_notified_total, gs.last_notified_best = now_s, 0, []
                    plan.groups.append((None, "gone:" + key, prev, gs.max_total))

    _update_backup(state, cfg, analysis, now, plan)
    state.prune(now.date())
    return plan


def _update_backup(state: State, cfg: Config, analysis: Analysis, now: dt.datetime, plan: Plan) -> None:
    """Backup watch: same rules as single sites, kept in its own history."""
    now_s = iso(now)
    res = analysis.backup
    current = {c.key: c for c in res.candidates} if res else {}
    for key in list(state.backup_sites):           # dates changed in config.yaml: forget old ones quietly
        if res is None or not key.endswith(":" + res.range.key):
            del state.backup_sites[key]
    for key, c in current.items():
        summary = f"Backup dates: Site {c.site} · {c.range.label()}"
        o = state.backup_sites.get(key)
        if o is None:
            o = Opportunity(key=key, kind="backup", summary=summary, first_seen=now_s, last_seen=now_s,
                            departure=c.range.departure.isoformat())
            state.backup_sites[key] = o
            state.add_event(now, "new", key, summary)
        elif not o.available:
            o.available, o.gone_at = True, None
            o.reappeared_at, o.times_reappeared = now_s, o.times_reappeared + 1
            o.needs_notify, o.gone_notified = True, False
            state.add_event(now, "back", key, summary)
        o.last_seen, o.summary = now_s, summary
        if o.needs_notify and _throttle_ok(o, now, cfg.min_minutes_between_repeats):
            o.needs_notify, o.last_notified = False, now_s
            if o.times_reappeared:
                plan.backup_back.add(key)
            plan.backup_new.append(c)
    for key, o in state.backup_sites.items():
        if key not in current and o.available:
            o.available, o.gone_at = False, now_s
            state.add_event(now, "gone", key, o.summary)
            if cfg.notify_when_gone and o.last_notified and not o.gone_notified:
                o.gone_notified = True
                plan.backup_gone.append(o)
