"""Persistent memory between runs: availability history + notification log.

Stored as state/state.json (on the repository's `monitor-state` branch when
running on GitHub). Plain JSON so it can be read in a browser if needed.
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass, field
from pathlib import Path

STATE_VERSION = 1
MAX_EVENTS = 600
PRUNE_GONE_DAYS = 21


def _iso(t: dt.datetime | None) -> str | None:
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds") if t else None


def _parse(s: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(s) if s else None


@dataclass
class Opportunity:
    key: str
    kind: str                       # single | split
    summary: str
    first_seen: str
    last_seen: str
    available: bool = True
    gone_at: str | None = None
    reappeared_at: str | None = None
    times_reappeared: int = 0
    last_notified: str | None = None
    needs_notify: bool = True
    gone_notified: bool = False
    departure: str = ""             # for pruning


@dataclass
class GroupRangeState:
    max_total: int = 0
    max_total_at: str | None = None
    last_total: int = 0
    last_sites: list[int] = field(default_factory=list)
    last_notified: str | None = None
    last_notified_total: int = 0
    last_notified_best: list[int] = field(default_factory=list)


@dataclass
class State:
    version: int = STATE_VERSION
    last_attempt: str | None = None
    last_success: str | None = None
    consecutive_failures: int = 0
    last_error: str | None = None
    failure_alert_sent: str | None = None
    website_alert_sent: str | None = None
    mismatches: int = 0                    # checks in a row that disagreed with ReserveOhio's search
    mismatch_alert_sent: str | None = None
    window_edge: str | None = None
    window_edge_seen_at: str | None = None
    release_log: list[dict] = field(default_factory=list)
    reminders_sent: list[str] = field(default_factory=list)
    opportunities: dict[str, Opportunity] = field(default_factory=dict)
    group_ranges: dict[str, GroupRangeState] = field(default_factory=dict)
    backup_sites: dict[str, Opportunity] = field(default_factory=dict)   # backup watch
    events: list[dict] = field(default_factory=list)
    previous_success: str | None = None

    # ------------------------------------------------------------ persistence
    @classmethod
    def load(cls, path: str | Path) -> "State":
        p = Path(path)
        if not p.exists():
            return cls()
        raw = json.loads(p.read_text(encoding="utf-8"))
        st = cls(**{k: v for k, v in raw.items() if k not in ("opportunities", "group_ranges", "backup_sites")
                    and k in cls.__dataclass_fields__})
        st.opportunities = {k: Opportunity(**v) for k, v in raw.get("opportunities", {}).items()}
        st.group_ranges = {k: GroupRangeState(**v) for k, v in raw.get("group_ranges", {}).items()}
        st.backup_sites = {k: Opportunity(**v) for k, v in raw.get("backup_sites", {}).items()}
        return st

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {k: getattr(self, k) for k in self.__dataclass_fields__}
        data["opportunities"] = {k: vars(v) for k, v in self.opportunities.items()}
        data["group_ranges"] = {k: vars(v) for k, v in self.group_ranges.items()}
        data["backup_sites"] = {k: vars(v) for k, v in self.backup_sites.items()}
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
        tmp.replace(p)

    # ------------------------------------------------------------ helpers
    def add_event(self, now: dt.datetime, kind: str, key: str, summary: str) -> None:
        self.events.append({"at": _iso(now), "kind": kind, "key": key, "summary": summary})
        if len(self.events) > MAX_EVENTS:
            self.events = self.events[-MAX_EVENTS:]

    def record_success(self, now: dt.datetime) -> None:
        self.previous_success = self.last_success
        self.last_attempt = self.last_success = _iso(now)
        self.consecutive_failures = 0
        self.last_error = None

    def record_failure(self, now: dt.datetime, error: str) -> None:
        self.last_attempt = _iso(now)
        self.consecutive_failures += 1
        self.last_error = error

    def due(self, now: dt.datetime, interval_minutes: int) -> bool:
        last = _parse(self.last_attempt)
        # 2-minute grace so a slightly-early scheduled run isn't skipped
        return last is None or (now - last) >= dt.timedelta(minutes=interval_minutes) - dt.timedelta(minutes=2)

    def note_window_edge(self, now: dt.datetime, edge: dt.date, during_watch: bool = False) -> bool:
        """Returns True if the booking window moved since the last check."""
        old = self.window_edge
        new = edge.isoformat()
        if old == new:
            return False
        self.release_log.append({
            "edge_before": old, "edge_after": new, "seen_at": _iso(now),
            "previous_check": self.last_success, "during_release_watch": during_watch,
        })
        self.release_log = self.release_log[-120:]
        self.window_edge, self.window_edge_seen_at = new, _iso(now)
        return old is not None

    def prune(self, today: dt.date) -> None:
        cutoff = dt.datetime.combine(today - dt.timedelta(days=PRUNE_GONE_DAYS), dt.time(), dt.timezone.utc)
        for k in list(self.opportunities):
            o = self.opportunities[k]
            if o.departure and dt.date.fromisoformat(o.departure) < today:
                del self.opportunities[k]
            elif not o.available and o.gone_at and _parse(o.gone_at) < cutoff:
                del self.opportunities[k]
        for k in list(self.backup_sites):
            o = self.backup_sites[k]
            if o.departure and dt.date.fromisoformat(o.departure) < today:
                del self.backup_sites[k]


iso = _iso
parse_time = _parse
