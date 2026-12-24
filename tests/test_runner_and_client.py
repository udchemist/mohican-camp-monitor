import datetime as dt
import json
import shutil

import pytest
import requests

from camp_monitor.notify import ConsoleNotifier, Notifier, NotifyError
from camp_monitor.releases import EASTERN
from camp_monitor.reserveohio import (ReserveOhioClient, ReserveOhioError, ReserveOhioFormatError,
                                      Snapshot, parse_grid)
from camp_monitor.runner import Paths, run_check, run_release_watch
from camp_monitor.sites import load_sites
from camp_monitor.state import State
from conftest import D, FIXTURES, ROOT, UTC, make_snapshot

PREF = (D(2027, 6, 18), D(2027, 6, 27))


@pytest.fixture
def project(tmp_path):
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    (tmp_path / "booked.yaml").write_text("reservations: []\n")   # tests don't use your real bookings
    (tmp_path / "data").mkdir()
    shutil.copy(ROOT / "data" / "sites.csv", tmp_path / "data" / "sites.csv")
    return Paths(tmp_path)


def real_snapshot():
    return Snapshot.from_json(json.loads((FIXTURES / "snapshot_2026-12-20_jun-jul.json").read_text()))


def silent():
    return ConsoleNotifier(out=lambda *_: None)


# ------------------------------------------------------------- real data

def test_real_december_snapshot_parses_as_verified():
    snap = real_snapshot()
    assert snap.last_bookable_arrival == D(2027, 6, 20)
    assert snap.max_stay == 14
    book = load_sites(ROOT / "data" / "sites.csv")
    elec = [s for s in book.by_number.values() if s.type == "Campsite Electric"]
    full = [s for s in book.by_number.values() if s.type == "Campsite Full Hookup"]
    assert len(elec) == 100 and len(full) == 51      # incl. phone-only 45, 47, 56, 105, 132
    assert not book.get(132).web_bookable and not book.get(56).web_bookable


def test_full_check_on_real_data(project):
    n = silent()
    code = run_check(project, n, now=dt.datetime(2026, 12, 20, 23, 0, tzinfo=UTC), snapshot=real_snapshot())
    assert code == 0
    st = State.load(project.state)
    assert st.window_edge == "2027-06-20" and st.last_success
    assert (project.site_dir / "index.html").exists()
    html = (project.site_dir / "index.html").read_text(encoding="utf-8")
    assert "Your preferred stay" in html and "Release calendar" in html
    # split stay seen in real data is announced once
    assert any("campsite change" in m.title for m in n.sent)
    n2 = silent()
    run_check(project, n2, now=dt.datetime(2026, 12, 20, 23, 30, tzinfo=UTC), snapshot=real_snapshot())
    assert not [m for m in n2.sent if "campsite change" in m.title]


def test_runs_skip_when_not_due(project):
    now = dt.datetime(2027, 1, 5, 17, tzinfo=UTC)
    cfg = project.config.read_text(encoding="utf-8")
    project.config.write_text(cfg.replace("check_interval_minutes: 10", "check_interval_minutes: 30"), encoding="utf-8")
    run_check(project, silent(), now=now, snapshot=real_snapshot())
    before = State.load(project.state).last_attempt
    run_check(project, silent(), now=now + dt.timedelta(minutes=10), snapshot=real_snapshot())
    assert State.load(project.state).last_attempt == before
    run_check(project, silent(), now=now + dt.timedelta(minutes=30), snapshot=real_snapshot())
    assert State.load(project.state).last_attempt != before


# ------------------------------------------------------------- failures

class BrokenClient:
    def __init__(self, exc):
        self.exc = exc

    def snapshot(self, *a, **k):
        raise self.exc


def test_network_failures_alert_after_three_in_a_row(project):
    n = silent()
    t = dt.datetime(2027, 1, 5, 17, tzinfo=UTC)
    codes = [run_check(project, n, BrokenClient(ReserveOhioError("timeout")), now=t + dt.timedelta(minutes=30 * i))
             for i in range(3)]
    assert codes == [0, 0, 1]
    assert len([m for m in n.sent if "can't read" in m.title]) == 1
    st = State.load(project.state)
    assert st.consecutive_failures == 3 and st.failure_alert_sent
    # recovery message once things work again
    n2 = silent()
    run_check(project, n2, now=t + dt.timedelta(hours=2), snapshot=real_snapshot())
    assert any("working again" in m.title for m in n2.sent)


def test_website_change_alerts_immediately(project):
    n = silent()
    code = run_check(project, n, BrokenClient(ReserveOhioFormatError("changed")),
                     now=dt.datetime(2027, 1, 5, 17, tzinfo=UTC))
    assert code == 1 and any("can't read" in m.title for m in n.sent)


def test_sudden_drop_in_sites_sends_no_false_alerts(project):
    snap = make_snapshot({20: [PREF], 22: [PREF]}, numbers=range(1, 30))   # far fewer sites than expected
    n = silent()
    code = run_check(project, n, now=dt.datetime(2027, 1, 5, 17, tzinfo=UTC), snapshot=snap)
    assert code == 1
    assert [m.title for m in n.sent] == ["⚠️ ReserveOhio data looks different"]


class FailingNotifier(Notifier):
    def send(self, messages):
        raise NotifyError("webhook gone")


def test_discord_failure_keeps_alerts_for_next_time(project):
    snap = make_snapshot({20: [PREF]})
    t = dt.datetime(2027, 1, 5, 17, tzinfo=UTC)
    assert run_check(project, FailingNotifier(), now=t, snapshot=snap) == 1
    n = silent()
    run_check(project, n, now=t + dt.timedelta(minutes=30), snapshot=snap)
    assert any("newly available" in m.title for m in n.sent)


# ------------------------------------------------------------- release watch

def test_release_watch_polls_and_logs_window_move(project):
    # Jan 4 2027 is the release day for arrival Jul 4
    clock_t = [dt.datetime(2027, 1, 4, 6, 20, tzinfo=EASTERN)]
    calls = []

    class Client:
        def snapshot(self, fid, first, last):
            calls.append(clock_t[0])
            t = clock_t[0].astimezone(EASTERN)
            edge = D(2027, 7, 4) if t.time() >= dt.time(7, 0) else D(2027, 7, 3)
            return make_snapshot({20: [(D(2027, 7, 4), D(2027, 7, 13))]}, edge=edge)

    def sleep(sec):
        clock_t[0] += dt.timedelta(seconds=sec)

    State(window_edge="2027-07-03").save(project.state)
    n = silent()
    code = run_release_watch(project, n, Client(), clock=lambda: clock_t[0], sleep=sleep)
    assert code == 0
    assert calls[0].astimezone(EASTERN).time() == dt.time(6, 50)
    assert len(calls) == 40          # every 60 s from 6:50 to 7:30
    st = State.load(project.state)
    moved = [e for e in st.release_log if e["edge_after"] == "2027-07-04"]
    assert moved and moved[0]["during_release_watch"]
    assert dt.datetime.fromisoformat(moved[0]["seen_at"]).astimezone(EASTERN).time() == dt.time(7, 0)
    assert any("Booking window moved" in "\n".join(m.lines) for m in n.sent)
    assert any("newly available" in m.title for m in n.sent)


def test_release_watch_does_nothing_on_other_days(project):
    State(window_edge="2027-07-31").save(project.state)
    called = []
    code = run_release_watch(project, silent(), None,
                             clock=lambda: dt.datetime(2027, 3, 1, 6, 30, tzinfo=EASTERN),
                             sleep=lambda s: called.append(s))
    assert code == 0 and not called


# ------------------------------------------------------------- client

def grid_payload():
    return {"MaxDate": "2027-06-20", "Facility": {
        "FacilityId": 515, "Name": "Mohican Campground",
        "Restrictions": {"FutureBookingEnds": "2027-06-20T00:00:00-04:00", "MaximumStay": 14},
        "Units": {"1": {"UnitId": 21854, "ShortName": "001", "Name": "Campsite Electric #001",
                        "AllowWebBooking": True, "IsWebViewable": True,
                        "MapInfo": {"Latitude": 40.61, "Longitude": -82.26},
                        "Slices": {"2027-06-18T00:00:00": {"Date": "2027-06-18", "IsFree": True, "MinStay": 2}}}}}}


def test_parse_grid_extracts_fields():
    s = parse_grid(grid_payload())
    site = s.sites["001"]
    assert site.number == 1 and site.type_name == "Campsite Electric"
    assert site.is_free(D(2027, 6, 18)) and site.min_stay(D(2027, 6, 18)) == 2
    assert not site.is_free(D(2027, 6, 19))   # missing night = not available
    assert s.last_bookable_arrival == D(2027, 6, 20)


def test_parse_grid_rejects_changed_format():
    with pytest.raises(ReserveOhioFormatError):
        parse_grid({"Something": "else"})


class Sess:
    def __init__(self, outcomes):
        self.outcomes, self.headers, self.calls = list(outcomes), {}, 0

    def post(self, url, json=None, timeout=None):
        self.calls += 1
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        r = requests.Response()
        r.status_code = o
        r._content = __import__("json").dumps(grid_payload()).encode()
        return r


def test_client_retries_transient_errors():
    s = Sess([requests.ConnectionError("x"), 503, 200])
    c = ReserveOhioClient(session=s, sleep=lambda *_: None)
    snap = c.snapshot(515, D(2027, 6, 11), D(2027, 7, 30))
    assert s.calls == 3 and "001" in snap.sites


def test_client_gives_up_after_retries():
    s = Sess([503, 503, 503])
    with pytest.raises(ReserveOhioError, match="after 3 tries"):
        ReserveOhioClient(session=s, sleep=lambda *_: None).snapshot(515, D(2027, 6, 11), D(2027, 7, 30))


def test_client_does_not_retry_on_moved_endpoint():
    s = Sess([404])
    with pytest.raises(ReserveOhioFormatError):
        ReserveOhioClient(session=s, sleep=lambda *_: None).snapshot(515, D(2027, 6, 11), D(2027, 7, 30))
    assert s.calls == 1


def test_regular_checks_pause_during_release_watch(project):
    from camp_monitor.config import load_config
    from camp_monitor.runner import release_watch_active
    cfg = load_config(project.config)
    st = State(window_edge="2027-07-03")
    at = lambda h, m: dt.datetime(2027, 1, 4, h, m, tzinfo=EASTERN)
    assert not release_watch_active(cfg, st, at(6, 30))
    assert release_watch_active(cfg, st, at(6, 46))
    st.window_edge = "2027-07-04"           # window opened at 7:00 - watch still in charge
    assert release_watch_active(cfg, st, at(7, 10))
    assert not release_watch_active(cfg, st, at(7, 31))
    assert not release_watch_active(cfg, st, dt.datetime(2027, 3, 4, 7, 0, tzinfo=EASTERN))
    State(window_edge="2027-07-03").save(project.state)
    called = []
    code = run_check(project, silent(), BrokenClient(AssertionError("should not fetch")),
                     now=at(7, 5).astimezone(UTC))
    assert code == 0 and State.load(project.state).last_attempt is None


def test_manual_check_now_runs_even_during_release_watch(project):
    """A person pressing "check now" always gets a real check."""
    State(window_edge="2027-07-03").save(project.state)
    at = dt.datetime(2027, 1, 4, 7, 5, tzinfo=EASTERN).astimezone(UTC)
    run_check(project, silent(), now=at, force=True, snapshot=real_snapshot())
    assert State.load(project.state).last_attempt is not None


def test_alerts_wait_until_discord_is_set_up(project):
    """Checks run before the webhook exists must not use up the alerts."""
    from camp_monitor.notify import ConsoleNotifier
    now = dt.datetime(2026, 12, 20, 23, 30, tzinfo=UTC)
    printed = ConsoleNotifier(out=lambda *_: None, delivers=False)
    run_check(project, printed, now=now, snapshot=real_snapshot())
    assert printed.sent                                   # something was found
    later = silent()
    run_check(project, later, now=now + dt.timedelta(minutes=30), force=True, snapshot=real_snapshot())
    assert [m.title for m in later.sent if "campsite change" in m.title]


def test_pc_timer_checks_when_due_even_in_the_release_window(project):
    """If the release watch failed to start, the 10-minute timer still checks."""
    State(window_edge="2027-07-03").save(project.state)
    at = dt.datetime(2027, 1, 4, 7, 5, tzinfo=EASTERN).astimezone(UTC)
    run_check(project, silent(), now=at, timer=True, snapshot=real_snapshot())
    first = State.load(project.state).last_attempt
    assert first is not None
    run_check(project, silent(), now=at + dt.timedelta(minutes=5), timer=True, snapshot=real_snapshot())
    assert State.load(project.state).last_attempt == first        # not due yet
    run_check(project, silent(), now=at + dt.timedelta(minutes=10), timer=True, snapshot=real_snapshot())
    assert State.load(project.state).last_attempt != first
