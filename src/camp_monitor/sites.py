"""Campsite reference data (data/sites.csv) and proximity calculations.

Positions come from the map pins ReserveOhio itself stores for every site
(latitude/longitude). Areas come from the official ODNR campground map
(mohicancampmap.pdf). Distances are straight-line, pin to pin — they do not
account for roads or the river and should be read as approximate (±10–20 m).
"""
from __future__ import annotations

import csv
import itertools
import math
from dataclasses import dataclass
from pathlib import Path

from .reserveohio import Snapshot

# Areas read from the official campground map (see docs/SITE-MAP-ANALYSIS.md).
AREAS: list[tuple[str, int, int, str]] = [
    ("A", 1, 26, "Entrance row (electric)"),
    ("B", 27, 44, "Full-service east (by camp store)"),
    ("C", 45, 64, "Full-service west"),
    ("D", 65, 86, "Riverside row"),
    ("E", 87, 108, "Loop south row"),
    ("F", 110, 132, "Loop inner rows"),
    ("G", 133, 145, "West end full-service"),
    ("H", 146, 153, "West end electric"),
]
AREA_NAMES = {code: name for code, _, _, name in AREAS}

CSV_FIELDS = ["site", "label", "unit_id", "type", "area", "area_name", "lat", "lon",
              "web_bookable", "position_confidence", "notes"]


def area_for(number: int | None) -> str:
    if number is None:
        return "?"
    for code, lo, hi, _ in AREAS:
        if lo <= number <= hi:
            return code
    return "?"


@dataclass(frozen=True)
class SiteInfo:
    site: int
    label: str
    unit_id: int
    type: str
    area: str
    lat: float | None
    lon: float | None
    web_bookable: bool
    position_confidence: str   # high / medium / low
    notes: str = ""

    @property
    def type_short(self) -> str:
        return {"Campsite Electric": "Electric", "Campsite Full Hookup": "Full hookup"}.get(self.type, self.type)

    @property
    def area_name(self) -> str:
        return AREA_NAMES.get(self.area, "Unknown area")


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class SiteBook:
    """Reference data for all campsites plus distance / adjacency helpers."""

    def __init__(self, sites: list[SiteInfo], adjacent_meters: float = 35.0):
        self.by_number = {s.site: s for s in sites}
        self.adjacent_meters = adjacent_meters
        self._dist: dict[tuple[int, int], float | None] = {}

    def __contains__(self, n: int) -> bool:
        return n in self.by_number

    def get(self, n: int) -> SiteInfo | None:
        return self.by_number.get(n)

    def distance(self, a: int, b: int) -> float | None:
        if a == b:
            return 0.0
        key = (a, b) if a < b else (b, a)
        if key not in self._dist:
            sa, sb = self.by_number.get(a), self.by_number.get(b)
            if not sa or not sb or None in (sa.lat, sa.lon, sb.lat, sb.lon):
                self._dist[key] = None
            else:
                self._dist[key] = haversine_m(sa.lat, sa.lon, sb.lat, sb.lon)
        return self._dist[key]

    def adjacency(self, a: int, b: int) -> tuple[bool, str]:
        """(is_adjacent, confidence). Adjacent = numbered next to each other
        (difference 1 or 2, same area) AND pins within adjacent_meters."""
        d = self.distance(a, b)
        sa, sb = self.by_number.get(a), self.by_number.get(b)
        if d is None or not sa or not sb:
            return False, "low"
        numbered_next = abs(a - b) <= 2 and sa.area == sb.area
        close = d <= self.adjacent_meters
        if numbered_next and close:
            conf = "high" if "low" not in (sa.position_confidence, sb.position_confidence) else "medium"
            return True, conf
        return False, "high" if not close else "medium"

    def nearest(self, site: int, candidates, limit: int = 3) -> list[tuple[int, float]]:
        out = []
        for c in candidates:
            if c == site:
                continue
            d = self.distance(site, c)
            if d is not None:
                out.append((c, d))
        return sorted(out, key=lambda t: (t[1], t[0]))[:limit]


@dataclass(frozen=True)
class Proximity:
    tier: int          # 1 adjacent chain, 2 same area, 3 walking distance, 4 far / unknown
    label: str
    diameter_m: float  # largest pin-to-pin distance in the group
    spread_m: float    # total length of the shortest network linking all sites
    confidence: str
    avg_pair_m: float = 0.0   # average distance between any two campers


    @property
    def sort_key(self):
        # Average distance between every pair of sites first (favours keeping
        # most of the group together), then the widest gap.
        return (self.tier, round(self.avg_pair_m), round(self.diameter_m))


TIER_LABELS = {1: "Adjacent", 2: "Same area", 3: "Walking distance", 4: "Spread out"}


def group_proximity(book: SiteBook, sites, walking_meters: float = 400.0) -> Proximity:
    sites = sorted(set(sites))
    if len(sites) <= 1:
        return Proximity(1, "Single site", 0.0, 0.0, "high")
    dists, unknown = {}, False
    for a, b in itertools.combinations(sites, 2):
        d = book.distance(a, b)
        if d is None:
            unknown = True
            d = float("inf")
        dists[(a, b)] = d
    diameter = max(dists.values())
    avg = sum(dists.values()) / len(dists)
    # Minimum spanning tree (Prim) — total walking "chain" length
    in_tree, spread = {sites[0]}, 0.0
    while len(in_tree) < len(sites):
        best = min(((dists[tuple(sorted((a, b)))], b) for a in in_tree for b in sites if b not in in_tree))
        spread += best[0]
        in_tree.add(best[1])
    if unknown:
        return Proximity(4, "Distance unknown", diameter, spread, "low", avg)
    # Tier 1: every site linked through a chain of adjacent pairs
    adj_conf = []
    graph = {s: set() for s in sites}
    for a, b in itertools.combinations(sites, 2):
        ok, conf = book.adjacency(a, b)
        if ok:
            graph[a].add(b)
            graph[b].add(a)
            adj_conf.append(conf)
    seen, stack = set(), [sites[0]]
    while stack:
        s = stack.pop()
        if s not in seen:
            seen.add(s)
            stack.extend(graph[s] - seen)
    if len(seen) == len(sites):
        conf = "high" if all(c == "high" for c in adj_conf) else "medium"
        return Proximity(1, TIER_LABELS[1], diameter, spread, conf, avg)
    areas = {book.get(s).area for s in sites}
    if len(areas) == 1:
        return Proximity(2, TIER_LABELS[2], diameter, spread, "high", avg)
    if diameter <= walking_meters:
        return Proximity(3, TIER_LABELS[3], diameter, spread, "medium", avg)
    return Proximity(4, TIER_LABELS[4], diameter, spread, "medium", avg)


# ---------------------------------------------------------------- CSV I/O

def load_sites(path: str | Path = "data/sites.csv", adjacent_meters: float = 35.0) -> SiteBook:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(SiteInfo(
                site=int(r["site"]), label=r["label"], unit_id=int(r["unit_id"] or 0),
                type=r["type"], area=r["area"] or area_for(int(r["site"])),
                lat=float(r["lat"]) if r["lat"] else None, lon=float(r["lon"]) if r["lon"] else None,
                web_bookable=r["web_bookable"].strip().lower() in ("yes", "true", "1"),
                position_confidence=r["position_confidence"] or "medium", notes=r.get("notes", ""),
            ))
    return SiteBook(rows, adjacent_meters)


def build_site_rows(snap: Snapshot, map_only_sites=()) -> list[dict]:
    """Create reference rows from live ReserveOhio data (campsites with numbers only)."""
    camp = {s.number: s for s in snap.sites.values()
            if s.number is not None and s.type_name.startswith("Campsite")}
    rows = []
    for n in sorted(camp):
        s = camp[n]
        notes = []
        if not s.web_bookable:
            notes.append("Exists in ReserveOhio but NOT bookable online (phone only / held)")
        # Consistency check: a site's numbered neighbours (±1, ±2) should be nearby.
        conf = "high"
        if s.lat is None:
            conf = "low"
            notes.append("No map pin in ReserveOhio")
        else:
            near = [haversine_m(s.lat, s.lon, camp[m].lat, camp[m].lon)
                    for m in (n - 2, n - 1, n + 1, n + 2) if m in camp and camp[m].lat is not None]
            if near and min(near) > 45:
                conf = "medium"
                notes.append(f"Nearest numbered neighbour is {min(near):.0f} m away (end of a row?)")
        rows.append({
            "site": n, "label": s.label, "unit_id": s.unit_id, "type": s.type_name,
            "area": area_for(n), "area_name": AREA_NAMES.get(area_for(n), ""),
            "lat": f"{s.lat:.7f}" if s.lat is not None else "", "lon": f"{s.lon:.7f}" if s.lon is not None else "",
            "web_bookable": "yes" if s.web_bookable else "no", "position_confidence": conf,
            "notes": "; ".join(notes),
        })
    for n in map_only_sites:
        if n not in camp:
            rows.append({"site": n, "label": f"{n:03d}", "unit_id": 0, "type": "Unknown",
                         "area": area_for(n), "area_name": AREA_NAMES.get(area_for(n), ""),
                         "lat": "", "lon": "", "web_bookable": "no", "position_confidence": "low",
                         "notes": "Shown on printed map but not found in ReserveOhio"})
    return sorted(rows, key=lambda r: r["site"])


def write_sites(rows: list[dict], path: str | Path = "data/sites.csv") -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(rows)
