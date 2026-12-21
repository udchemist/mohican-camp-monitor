"""Shared helpers: build fake configs, site maps and availability snapshots."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from camp_monitor.config import parse_config  # noqa: E402
from camp_monitor.reserveohio import Night, Site, Snapshot  # noqa: E402
from camp_monitor.sites import SiteBook, SiteInfo, area_for  # noqa: E402

D = dt.date
UTC = dt.timezone.utc
FIXTURES = ROOT / "tests" / "fixtures"


def make_cfg(**over):
    raw = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    for path, value in over.items():
        cur = raw
        parts = path.split("__")
        for p in parts[:-1]:
            cur = cur[p]
        cur[parts[-1]] = value
    return parse_config(raw)


def site_type(n: int) -> str:
    return "Campsite Full Hookup" if (27 <= n <= 64 or 133 <= n <= 145) else "Campsite Electric"


def make_book(numbers=range(1, 154), spacing_m: float = 15.0) -> SiteBook:
    """Sites laid out in a straight east-west line, `spacing_m` apart per number,
    with an extra 150 m gap between areas so areas are clearly separate."""
    infos = []
    lat0, lon0 = 40.61, -82.26
    m_per_deg_lon = 111320 * 0.7589  # cos(40.61°)
    x = 0.0
    prev_area = None
    for n in numbers:
        a = area_for(n)
        if prev_area is not None:
            x += spacing_m + (150 if a != prev_area else 0)
        prev_area = a
        infos.append(SiteInfo(n, f"{n:03d}", 20000 + n, site_type(n), a, lat0, lon0 - x / m_per_deg_lon,
                              True, "high"))
    return SiteBook(infos, 35.0)


def make_snapshot(free: dict[int, list[tuple[dt.date, dt.date]] | set], edge=D(2027, 7, 31),
                  first=D(2027, 6, 1), last=D(2027, 8, 5), min_stay: dict | None = None,
                  extra_sites: dict | None = None, numbers=range(1, 154), max_stay=14) -> Snapshot:
    """free: site -> list of (start, end_exclusive) free periods, or a set of dates."""
    sites = {}
    book = make_book(numbers)
    for n in numbers:
        info = book.get(n)
        periods = free.get(n, [])
        free_days = set()
        if isinstance(periods, set):
            free_days = periods
        else:
            for a, b in periods:
                d = a
                while d < b:
                    free_days.add(d)
                    d += dt.timedelta(days=1)
        nights = {}
        d = first
        while d <= last:
            ms = (min_stay or {}).get((n, d), 1)
            nights[d] = Night(d in free_days, ms)
            d += dt.timedelta(days=1)
        sites[info.label] = Site(info.unit_id, info.label, n, info.type, True, info.lat, info.lon, nights)
    for label, s in (extra_sites or {}).items():
        sites[label] = s
    return Snapshot(dt.datetime(2026, 12, 20, 12, tzinfo=UTC), 515, "Mohican Campground", edge, max_stay, sites)


@pytest.fixture
def cfg():
    return make_cfg()


@pytest.fixture
def book():
    return make_book()
