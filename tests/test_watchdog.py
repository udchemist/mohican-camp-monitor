"""Offline warning: posted when the PC doing the checks goes quiet."""
import datetime as dt
import json
import shutil
from pathlib import Path

from conftest import make_cfg

from camp_monitor.notify import ConsoleNotifier
from camp_monitor.reserveohio import Snapshot
from camp_monitor.runner import Paths, run_check
from camp_monitor.state import State
from camp_monitor.watchdog import back_online_message, offline_alert

UTC = dt.timezone.utc
ROOT = Path(__file__).resolve().parents[1]
T0 = dt.datetime(2027, 1, 10, 15, 0, tzinfo=UTC)          # last successful check


def state_at(t=T0):
    return State(last_success=t.isoformat(), window_edge="2027-07-09")


def test_no_alert_while_checks_are_recent():
    cfg = make_cfg()
    assert offline_alert(cfg, state_at(), T0 + dt.timedelta(hours=2, minutes=59)) is None


def test_no_alert_before_the_first_ever_check():
    assert offline_alert(make_cfg(), State(), T0) is None


def test_alert_after_threshold_then_one_per_day():
    cfg = make_cfg()
    st = state_at()
    first = offline_alert(cfg, st, T0 + dt.timedelta(hours=3))
    same_day = offline_alert(cfg, st, T0 + dt.timedelta(hours=20))
    next_day = offline_alert(cfg, st, T0 + dt.timedelta(hours=27))
    assert first and same_day and next_day
    assert first.key == same_day.key            # same warning -> sent only once
    assert next_day.key != first.key            # daily reminder is a new warning
    assert "offline" in first.message.title and "day 2" in next_day.message.title
    assert all(ch.isalnum() or ch == "-" for ch in first.key)   # safe as a cache key


def test_new_outage_gets_a_new_key():
    cfg = make_cfg()
    a = offline_alert(cfg, state_at(T0), T0 + dt.timedelta(hours=4))
    b = offline_alert(cfg, state_at(T0 + dt.timedelta(days=2)), T0 + dt.timedelta(days=2, hours=4))
    assert a.key != b.key


def test_threshold_is_configurable():
    cfg = make_cfg(monitoring__offline_alert_hours=6)
    assert offline_alert(cfg, state_at(), T0 + dt.timedelta(hours=5)) is None
    assert offline_alert(cfg, state_at(), T0 + dt.timedelta(hours=6)) is not None


def test_alert_mentions_an_upcoming_release_morning():
    cfg = make_cfg()
    msg = offline_alert(cfg, state_at(), T0 + dt.timedelta(hours=4)).message
    assert any("release morning" in line for line in msg.lines)


def test_back_online_message_only_after_a_gap():
    cfg = make_cfg()
    assert back_online_message(cfg, state_at(), T0 + dt.timedelta(hours=1)) is None
    m = back_online_message(cfg, state_at(), T0 + dt.timedelta(hours=5))
    assert m and "back online" in m.title


def test_check_after_outage_says_back_online(tmp_path):
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    (tmp_path / "booked.yaml").write_text("reservations: []\n")   # tests don't use your real bookings
    (tmp_path / "data").mkdir()
    shutil.copy(ROOT / "data" / "sites.csv", tmp_path / "data" / "sites.csv")
    paths = Paths(tmp_path)
    snap = Snapshot.from_json(json.loads(
        (ROOT / "tests" / "fixtures" / "snapshot_2026-12-20_jun-jul.json").read_text()))
    now = dt.datetime(2026, 12, 20, 23, 30, tzinfo=UTC)
    State(last_success=(now - dt.timedelta(hours=8)).isoformat()).save(paths.state)
    n = ConsoleNotifier(out=lambda *_: None)
    run_check(paths, n, now=now, force=True, snapshot=snap)
    assert any("back online" in m.title for m in n.sent)
    n2 = ConsoleNotifier(out=lambda *_: None)
    run_check(paths, n2, now=now + dt.timedelta(minutes=30), force=True, snapshot=snap)
    assert not any("back online" in m.title for m in n2.sent)
