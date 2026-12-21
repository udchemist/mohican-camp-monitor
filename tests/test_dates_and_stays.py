import datetime as dt

from camp_monitor.analysis import (DateRange, analyze, candidate_ranges, date_rank_key, is_preferred)
from camp_monitor.releases import calendar_for, release_date
from conftest import D, make_cfg, make_snapshot


def test_candidate_ranges_respect_all_boundaries(cfg):
    rs = candidate_ranges(cfg)
    assert rs
    assert all(r.arrival >= D(2027, 6, 11) for r in rs)
    assert all(r.departure <= D(2027, 7, 31) for r in rs)
    assert all(r.departure.month != 8 for r in rs)
    assert all(7 <= r.nights <= 9 for r in rs)
    assert DateRange(D(2027, 6, 18), D(2027, 6, 27)) in rs
    assert DateRange(D(2027, 7, 24), D(2027, 7, 31)) in rs          # last possible 7-night stay
    assert DateRange(D(2027, 7, 24), D(2027, 8, 1)) not in rs        # would check out in August
    assert DateRange(D(2027, 6, 10), D(2027, 6, 17)) not in rs        # too early
    # every combination is evaluated, not just the preferred dates
    arrivals = {r.arrival for r in rs}
    assert len(arrivals) == (D(2027, 7, 24) - D(2027, 6, 11)).days + 1


def test_preferred_stay_ranks_first_then_by_closeness(cfg):
    rs = sorted(candidate_ranges(cfg), key=lambda r: date_rank_key(cfg, r))
    assert is_preferred(cfg, rs[0])
    assert (rs[0].arrival, rs[0].departure) == (D(2027, 6, 18), D(2027, 6, 27))
    # next ones are one day off the preferred dates
    assert sum(abs((r.arrival - D(2027, 6, 18)).days) + abs((r.departure - D(2027, 6, 27)).days)
               for r in rs[1:3]) == 2
    assert rs[-1].arrival.month == 7


def test_whole_stay_must_be_free(cfg, book):
    # site 20 free Jun 18-26 nights only (checkout Jun 27 OK); site 22 has one taken night
    snap = make_snapshot({20: [(D(2027, 6, 18), D(2027, 6, 27))],
                          22: [(D(2027, 6, 18), D(2027, 6, 22)), (D(2027, 6, 23), D(2027, 6, 27))]})
    a = analyze(cfg, snap, book)
    pref = DateRange(D(2027, 6, 18), D(2027, 6, 27))
    assert a.singles[pref] == [20]


def test_arrivals_past_window_edge_are_not_reported(cfg, book):
    snap = make_snapshot({20: [(D(2027, 6, 11), D(2027, 7, 31))]}, edge=D(2027, 6, 20))
    a = analyze(cfg, snap, book)
    assert all(r.arrival <= D(2027, 6, 20) for r in a.singles)
    # ...but a stay may run past the edge (verified ReserveOhio behaviour)
    assert DateRange(D(2027, 6, 20), D(2027, 6, 29)) in a.singles


def test_minimum_stay_rule_applies(cfg, book):
    # Split stay where the 1-night piece lands on a night requiring 2 nights -> rejected
    free = {20: [(D(2027, 6, 18), D(2027, 6, 26))], 22: [(D(2027, 6, 26), D(2027, 6, 27))]}
    snap = make_snapshot(free, min_stay={(22, D(2027, 6, 26)): 2})
    a = analyze(cfg, snap, book)
    pref = DateRange(D(2027, 6, 18), D(2027, 6, 27))
    assert not any(it.range == pref for it in a.itineraries)
    snap2 = make_snapshot(free)
    assert any(it.range == pref for it in analyze(cfg, snap2, book).itineraries)


def test_max_stay_respected(book):
    cfg = make_cfg(trip__max_nights=14, trip__min_nights=7)
    snap = make_snapshot({20: [(D(2027, 6, 11), D(2027, 7, 31))]}, max_stay=8)
    a = analyze(cfg, snap, book)
    assert max(r.nights for r in a.singles) == 8


def test_year_is_configurable(book):
    cfg = make_cfg(trip__earliest_arrival="2028-06-11", trip__latest_departure="2028-07-31",
                   trip__preferred_arrival="2028-06-18", trip__preferred_departure="2028-06-27")
    rs = candidate_ranges(cfg)
    assert {r.arrival.year for r in rs} == {2028}


def test_release_dates_six_months_before_arrival(cfg):
    assert release_date(D(2027, 6, 18)) == D(2026, 12, 18)
    assert release_date(D(2027, 6, 20)) == D(2026, 12, 20)   # verified live on 2026-12-20
    assert release_date(D(2027, 7, 24)) == D(2027, 1, 24)
    assert release_date(D(2027, 8, 31)) == D(2027, 2, 28)    # clamped -> marked estimate
    cal = calendar_for(cfg, D(2027, 6, 20))
    assert cal[0].arrival == D(2027, 6, 11) and cal[-1].arrival == D(2027, 7, 24)
    assert [c.opened for c in cal if c.arrival <= D(2027, 6, 20)] == [True] * 10
    assert not any(c.opened for c in cal if c.arrival > D(2027, 6, 20))
    assert [c for c in cal if c.preferred][0].release_day == D(2026, 12, 18)
