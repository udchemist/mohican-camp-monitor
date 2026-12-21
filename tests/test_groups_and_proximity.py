from camp_monitor.analysis import DateRange, analyze, group_rank_key
from camp_monitor.config import Booking
from camp_monitor.sites import group_proximity
from conftest import D, make_snapshot

PREF = DateRange(D(2027, 6, 18), D(2027, 6, 27))


def per(range_, sites):
    return {s: [(range_.arrival, range_.departure)] for s in sites}


def test_adjacency_needs_both_numbering_and_distance(book):
    assert book.adjacency(20, 22)[0]            # 30 m apart in the fake layout
    assert not book.adjacency(20, 30)[0]        # numbers too far apart
    assert not book.adjacency(26, 28)[0]        # numbered next but different areas (150 m gap)


def test_proximity_tiers(book):
    assert group_proximity(book, [20, 22, 24]).tier == 1             # adjacent chain
    assert group_proximity(book, [2, 10, 20]).tier == 2              # same area, not adjacent
    assert group_proximity(book, [20, 28]).tier == 3                 # different areas, walkable
    assert group_proximity(book, [2, 150]).tier == 4                 # far apart
    p = group_proximity(book, [20, 21, 22])
    assert p.diameter_m > 0 and p.spread_m >= p.diameter_m


def test_group_requires_identical_dates(cfg, book):
    # 20 & 22 free for preferred dates; 24 only for the stay one day later
    free = per(PREF, [20, 22])
    free[24] = [(D(2027, 6, 19), D(2027, 6, 28))]
    a = analyze(cfg, make_snapshot(free), book)
    g = next(g for g in a.groups if g.range == PREF)
    assert sorted(g.available) == [20, 22]
    assert g.best.sites == (20, 22)


def test_ranking_count_beats_nights_beats_proximity(cfg, book):
    seven = DateRange(D(2027, 7, 1), D(2027, 7, 8))
    nine_a = DateRange(D(2027, 7, 10), D(2027, 7, 19))
    nine_b = DateRange(D(2027, 7, 20), D(2027, 7, 29))
    free = {}
    # 5 spread-out sites for 7 nights
    for s in (2, 30, 70, 110, 150):
        free.setdefault(s, []).append((seven.arrival, seven.departure))
    # 4 adjacent sites for 9 nights
    for s in (90, 92, 94, 96):
        free.setdefault(s, []).append((nine_a.arrival, nine_a.departure))
    # 3 adjacent sites for 9 nights (later dates)
    for s in (120, 122, 124):
        free.setdefault(s, []).append((nine_b.arrival, nine_b.departure))
    a = analyze(cfg, make_snapshot(free), book)
    order = [g.range for g in a.groups if g.range in (seven, nine_a, nine_b)]
    assert order == [seven, nine_a, nine_b]   # 5x7 > 4x9 adjacent > 3x9 adjacent


def test_equal_count_and_nights_prefers_closest(cfg, book):
    r1 = DateRange(D(2027, 7, 1), D(2027, 7, 10))
    r2 = DateRange(D(2027, 7, 12), D(2027, 7, 21))
    free = {}
    for s in (2, 60, 110, 150):       # spread out
        free.setdefault(s, []).append((r1.arrival, r1.departure))
    for s in (66, 67, 68, 69):        # adjacent
        free.setdefault(s, []).append((r2.arrival, r2.departure))
    a = analyze(cfg, make_snapshot(free), book)
    order = [g.range for g in a.groups if g.range in (r1, r2)]
    assert order == [r2, r1]


def test_best_combination_picks_closest_five_out_of_many(cfg, book):
    sites = [2, 4, 6, 8, 10, 70, 71, 72, 73, 74, 120, 150, 152]
    a = analyze(cfg, make_snapshot(per(PREF, sites)), book)
    g = next(g for g in a.groups if g.range == PREF)
    assert g.total == 13 and g.status == "complete"
    assert g.options[5][0].sites == (70, 71, 72, 73, 74)
    assert g.options[5][0].proximity.tier == 1
    assert 4 in g.options and len(g.options[4][0].sites) == 4


def test_greedy_search_for_large_pools(cfg, book):
    sites = [s for s in range(65, 132) if s % 3 == 0] + [100, 101, 102, 103, 104]
    a = analyze(cfg, make_snapshot(per(PREF, sites)), book)
    g = next(g for g in a.groups if g.range == PREF)
    assert g.best.proximity.tier == 1
    assert set(g.best.sites) <= set(range(98, 107))


def test_partial_group_reports_needed_counts(cfg, book):
    a = analyze(cfg, make_snapshot(per(PREF, [20, 22])), book)
    g = next(g for g in a.groups if g.range == PREF)
    assert g.status == "partial" and g.total == 2
    assert g.needed_for(4) == 2 and g.needed_for(5) == 3
    assert g.best.sites == (20, 22)


def test_single_site_still_reported_as_group_of_one(cfg, book):
    a = analyze(cfg, make_snapshot(per(PREF, [20])), book)
    g = next(g for g in a.groups if g.range == PREF)
    assert g.total == 1 and g.needed_for(5) == 4


def test_booked_sites_count_toward_group_and_anchor_search(cfg, book):
    bookings = [Booking(70, PREF.arrival, PREF.departure), Booking(72, PREF.arrival, PREF.departure)]
    # 70/72 are booked (so no longer free); candidates near and far
    free = per(PREF, [74, 76, 2, 4, 6])
    a = analyze(cfg, make_snapshot(free), book, bookings)
    g = next(g for g in a.groups if g.range == PREF)
    assert g.booked == [70, 72] and g.total == 7
    best5 = g.options[5][0]
    assert set(best5.booked) == {70, 72}
    assert set(best5.new_sites) <= {74, 76, 2, 4, 6} and {74, 76} <= set(best5.new_sites)


def test_booked_site_is_never_suggested_again(cfg, book):
    bookings = [Booking(20, PREF.arrival, PREF.departure)]
    a = analyze(cfg, make_snapshot(per(PREF, [20, 22])), book, bookings)
    assert 20 not in a.singles.get(PREF, [])


def test_rank_key_orders_by_count_first(cfg, book):
    a = analyze(cfg, make_snapshot(per(PREF, [20, 22, 24])), book)
    keys = [group_rank_key(cfg, g) for g in a.groups]
    assert keys == sorted(keys)
