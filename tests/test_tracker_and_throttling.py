import datetime as dt

from camp_monitor.analysis import DateRange, analyze
from camp_monitor.state import State
from camp_monitor.tracker import update
from conftest import D, UTC, make_snapshot

PREF = DateRange(D(2027, 6, 18), D(2027, 6, 27))
T0 = dt.datetime(2027, 1, 5, 12, 0, tzinfo=UTC)


def run(state, cfg, book, free, now):
    a = analyze(cfg, make_snapshot(free), book)
    return update(state, cfg, a, book, now, lambda s: "Electric")


def keys(plan):
    return {s.key for s in plan.singles}


def test_new_opportunity_notified_once(cfg, book):
    st = State()
    free = {20: [(PREF.arrival, PREF.departure)]}
    p1 = run(st, cfg, book, free, T0)
    assert "single:20:2027-06-18_2027-06-27" in keys(p1)
    o = st.opportunities["single:20:2027-06-18_2027-06-27"]
    assert o.first_seen and o.last_seen and o.last_notified
    # unchanged availability on later runs -> nothing re-sent, even hours later
    for minutes in (30, 60, 240, 1440):
        assert run(st, cfg, book, free, T0 + dt.timedelta(minutes=minutes)).empty()


def test_identity_uses_site_and_dates_not_just_site(cfg, book):
    st = State()
    run(st, cfg, book, {20: [(PREF.arrival, PREF.departure)]}, T0)
    # Same site, different dates become available -> that IS new
    p = run(st, cfg, book, {20: [(PREF.arrival, PREF.departure), (D(2027, 7, 10), D(2027, 7, 19))]},
            T0 + dt.timedelta(minutes=30))
    assert any(":20:2027-07-10_2027-07-19" in k for k in keys(p))
    assert "single:20:2027-06-18_2027-06-27" not in keys(p)


def test_disappear_and_reappear_with_hourly_throttle(cfg, book):
    st = State()
    free = {20: [(PREF.arrival, PREF.departure)]}
    k = "single:20:2027-06-18_2027-06-27"
    run(st, cfg, book, free, T0)
    gone = run(st, cfg, book, {}, T0 + dt.timedelta(minutes=10))
    assert k in [o.key for o in gone.gone]
    o = st.opportunities[k]
    assert not o.available and o.gone_at
    # comes back 20 min after the first alert -> held (less than 1 hour)
    back = run(st, cfg, book, free, T0 + dt.timedelta(minutes=20))
    assert k not in keys(back)
    assert st.opportunities[k].reappeared_at and st.opportunities[k].times_reappeared == 1
    # still available after the hour -> now sent, marked "available again"
    later = run(st, cfg, book, free, T0 + dt.timedelta(minutes=65))
    assert k in keys(later) and k in later.singles_back
    # and not again
    assert k not in keys(run(st, cfg, book, free, T0 + dt.timedelta(minutes=95)))


def test_reappear_after_an_hour_is_sent_immediately(cfg, book):
    st = State()
    free = {20: [(PREF.arrival, PREF.departure)]}
    run(st, cfg, book, free, T0)
    run(st, cfg, book, {}, T0 + dt.timedelta(minutes=30))
    p = run(st, cfg, book, free, T0 + dt.timedelta(minutes=90))
    assert "single:20:2027-06-18_2027-06-27" in keys(p)


def test_throttle_does_not_suppress_other_sites(cfg, book):
    st = State()
    run(st, cfg, book, {20: [(PREF.arrival, PREF.departure)]}, T0)
    p = run(st, cfg, book, {20: [(PREF.arrival, PREF.departure)], 22: [(PREF.arrival, PREF.departure)]},
            T0 + dt.timedelta(minutes=5))
    assert "single:22:2027-06-18_2027-06-27" in keys(p)
    assert {k.split(":")[1] for k in keys(p)} == {"22"}   # site 20 not repeated


def test_duplicate_runs_at_same_time_do_not_duplicate(cfg, book):
    st = State()
    free = {20: [(PREF.arrival, PREF.departure)]}
    assert keys(run(st, cfg, book, free, T0))
    assert run(st, cfg, book, free, T0).empty()


def test_state_survives_save_and_load(tmp_path, cfg, book):
    st = State()
    free = {20: [(PREF.arrival, PREF.departure)]}
    run(st, cfg, book, free, T0)
    st.save(tmp_path / "state.json")
    st2 = State.load(tmp_path / "state.json")
    assert st2.opportunities.keys() == st.opportunities.keys()
    assert run(st2, cfg, book, free, T0 + dt.timedelta(minutes=30)).empty()
    assert st2.events and st2.events[0]["kind"] == "new"


def test_group_notifications_on_increase_decrease_and_held_changes(cfg, book):
    st = State()
    two = {20: [(PREF.arrival, PREF.departure)], 22: [(PREF.arrival, PREF.departure)]}
    three = {**two, 24: [(PREF.arrival, PREF.departure)]}
    p = run(st, cfg, book, two, T0)
    g = [x for x in p.groups if x[0] and x[0].range == PREF]
    assert g and g[0][1] == "new" and g[0][0].total == 2
    # increase within the hour -> held
    p = run(st, cfg, book, three, T0 + dt.timedelta(minutes=30))
    assert not [x for x in p.groups if x[0] and x[0].range == PREF]
    # after the hour -> "increased from 2"
    p = run(st, cfg, book, three, T0 + dt.timedelta(minutes=61))
    g = [x for x in p.groups if x[0] and x[0].range == PREF][0]
    assert g[1] == "increased" and g[2] == 2 and g[0].total == 3
    # decrease after another hour
    p = run(st, cfg, book, two, T0 + dt.timedelta(minutes=125))
    g = [x for x in p.groups if x[0] and x[0].range == PREF][0]
    assert g[1] == "decreased" and g[3] == 3   # max seen remembered
    assert st.group_ranges[f"grouprange:{PREF.key}"].max_total == 3


def test_history_records_all_lifecycle_times(cfg, book):
    st = State()
    free = {20: [(PREF.arrival, PREF.departure)]}
    run(st, cfg, book, free, T0)
    run(st, cfg, book, {}, T0 + dt.timedelta(minutes=30))
    run(st, cfg, book, free, T0 + dt.timedelta(minutes=120))
    o = st.opportunities["single:20:2027-06-18_2027-06-27"]
    assert o.first_seen.startswith("2027-01-05T12:00")
    assert o.reappeared_at.startswith("2027-01-05T14:00")
    assert o.last_notified.startswith("2027-01-05T14:00")
    kinds = [e["kind"] for e in st.events if e["key"] == o.key]
    assert kinds == ["new", "gone", "back"]
