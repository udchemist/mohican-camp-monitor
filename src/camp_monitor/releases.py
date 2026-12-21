"""Reservation release calendar.

Verified (live ReserveOhio data, 2026-12-20): the booking window ends exactly
6 calendar months ahead, and it limits the ARRIVAL date only — once an arrival
date is open you can book up to 14 nights, even past the window edge.
Release time of day is 7:00 AM Eastern (confirmed by ReserveOhio by phone, Dec 21, 2026); the
monitor records the actual time it observes on release mornings.
"""
from __future__ import annotations

import calendar
import datetime as dt
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from .config import Config

EASTERN = ZoneInfo("America/New_York")
DAY = dt.timedelta(days=1)


def months_back(d: dt.date, months: int = 6) -> dt.date:
    y, m = d.year, d.month - months
    while m <= 0:
        m += 12
        y -= 1
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def release_date(arrival: dt.date) -> dt.date:
    """First day on which `arrival` can be booked (6 months earlier).
    If that month is shorter (e.g. arrival Aug 31 -> Feb 28), the clamped day
    is used; such edge cases are flagged as estimates."""
    return months_back(arrival, 6)


@dataclass(frozen=True)
class Release:
    release_day: dt.date
    arrival: dt.date
    preferred: bool
    opened: bool            # already bookable according to the latest data
    estimated: bool         # day-of-month had to be clamped


def calendar_for(cfg: Config, window_edge: dt.date | None) -> list[Release]:
    out = []
    a = cfg.earliest_arrival
    while a <= cfg.last_arrival:
        rd = release_date(a)
        out.append(Release(
            release_day=rd, arrival=a, preferred=(a == cfg.preferred_arrival),
            opened=window_edge is not None and a <= window_edge,
            estimated=rd.day != a.day,
        ))
        a += DAY
    return out


def releases_on(cfg: Config, day: dt.date, window_edge: dt.date | None = None) -> list[Release]:
    return [r for r in calendar_for(cfg, window_edge) if r.release_day == day]


def next_release(cfg: Config, today: dt.date, window_edge: dt.date | None = None) -> Release | None:
    future = [r for r in calendar_for(cfg, window_edge) if r.release_day >= today and not r.opened]
    return future[0] if future else None


def now_eastern() -> dt.datetime:
    return dt.datetime.now(EASTERN)
