"""Offline warning.

The availability checks run on a PC at home (ReserveOhio blocks GitHub's
servers). If that PC is off, asleep or signed out, the checks simply stop and
nothing would say so. This module runs on GitHub's servers instead (it never
contacts ReserveOhio): it reads the monitor's saved memory and decides whether
to post "the monitor is offline" to Discord.

Each warning has a key (last successful check + day number). The workflow
remembers which keys were already sent, so you get one warning when the
checks stop, then one reminder per day while they stay stopped.
"""
from __future__ import annotations

import datetime as dt
import os
import re
from dataclasses import dataclass

from . import messages as M
from .config import Config
from .releases import EASTERN, next_release
from .state import State, parse_time


@dataclass
class OfflineAlert:
    key: str            # unique per (last success, day number); safe for cache keys
    message: M.Message


def _when(t: dt.datetime) -> str:
    return t.astimezone(EASTERN).strftime("%a %b %d, %I:%M %p ET").replace(" 0", " ")


def _hours(delta: dt.timedelta) -> str:
    h = delta.total_seconds() / 3600
    return f"{h:.0f} hours" if h < 48 else f"{h / 24:.1f} days"


def offline_gap(cfg: Config, state: State, now: dt.datetime) -> dt.timedelta | None:
    """How long since the last successful check, if that counts as offline."""
    last = parse_time(state.last_success)
    if last is None:
        return None
    gap = now - last
    return gap if gap >= dt.timedelta(hours=cfg.offline_alert_hours) else None


def offline_alert(cfg: Config, state: State, now: dt.datetime) -> OfflineAlert | None:
    gap = offline_gap(cfg, state, now)
    if gap is None:
        return None
    last = parse_time(state.last_success)
    day = int((gap - dt.timedelta(hours=cfg.offline_alert_hours)) // dt.timedelta(days=1))
    key = re.sub(r"[^0-9A-Za-z]", "", state.last_success or "") + f"-d{day}"

    lines = [
        f"No successful check since **{_when(last)}** (about {_hours(gap)} ago).",
        "The checks run on your PC. Make sure it's **on, plugged in and signed in**.",
        "Still stuck? See TROUBLESHOOTING.md → 'Checks stay Queued / the runner is offline'.",
    ]
    today = now.astimezone(EASTERN).date()
    edge = dt.date.fromisoformat(state.window_edge) if state.window_edge else None
    nxt = next_release(cfg, today, edge)
    if nxt and (nxt.release_day - today).days <= 2:
        lines.append(f"⏰ Next release morning: **{nxt.release_day:%a %b} {nxt.release_day.day}** "
                     f"(arrival {nxt.arrival:%b} {nxt.arrival.day}). The PC needs to be on by about 6:15 AM ET.")
    title = "⚠️ Campsite monitor is offline" if day == 0 else f"⚠️ Campsite monitor still offline (day {day + 1})"
    repo = os.environ.get("GITHUB_REPOSITORY")
    url = f"https://github.com/{repo}/settings/actions/runners" if repo else None
    return OfflineAlert(key, M.Message(title, lines, url, M.RED))


def back_online_message(cfg: Config, state: State, now: dt.datetime) -> M.Message | None:
    """Sent by a successful check that follows an offline gap (call before record_success)."""
    gap = offline_gap(cfg, state, now)
    if gap is None:
        return None
    last = parse_time(state.last_success)
    return M.status_message("✅ Campsite monitor is back online",
                            [f"Checks resumed after a gap of about {_hours(gap)} "
                             f"(last successful check {_when(last)})."], ok=True)
