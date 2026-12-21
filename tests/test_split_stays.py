from camp_monitor.analysis import Context, DateRange, analyze, best_itinerary
from conftest import D, make_cfg, make_snapshot

PREF = DateRange(D(2027, 6, 18), D(2027, 6, 27))


def test_example_from_requirements_site20_then_site24(cfg, book):
    snap = make_snapshot({20: [(D(2027, 6, 18), D(2027, 6, 22))], 24: [(D(2027, 6, 22), D(2027, 6, 27))]})
    a = analyze(cfg, snap, book)
    it = next(i for i in a.itineraries if i.range == PREF)
    assert [(s.site, s.start, s.end) for s in it.segments] == [
        (20, D(2027, 6, 18), D(2027, 6, 22)), (24, D(2027, 6, 22), D(2027, 6, 27))]
    assert it.moves == 1 and len(it.segments) == 2 and not it.has_gap()


def test_single_site_preferred_over_split(cfg, book):
    snap = make_snapshot({20: [(D(2027, 6, 18), D(2027, 6, 22))], 24: [(D(2027, 6, 22), D(2027, 6, 27))],
                          30: [(D(2027, 6, 18), D(2027, 6, 27))]})
    a = analyze(cfg, snap, book)
    assert a.singles[PREF] == [30]
    assert not any(i.range == PREF for i in a.itineraries)


def test_gap_is_never_presented_as_continuous(cfg, book):
    # night of Jun 22 is free nowhere
    snap = make_snapshot({20: [(D(2027, 6, 18), D(2027, 6, 22))], 24: [(D(2027, 6, 23), D(2027, 6, 27))]})
    a = analyze(cfg, snap, book)
    assert not any(i.range == PREF for i in a.itineraries)
    for it in a.itineraries:
        assert not it.has_gap()
        nights = [s.start for s in it.segments]
        covered = sum(s.nights for s in it.segments)
        assert covered == it.range.nights and nights[0] == it.range.arrival


def test_max_moves_respected(book):
    free = {20: [(D(2027, 6, 18), D(2027, 6, 21))], 22: [(D(2027, 6, 21), D(2027, 6, 24))],
            24: [(D(2027, 6, 24), D(2027, 6, 27))]}
    snap = make_snapshot(free)
    one = make_cfg(split_stays__max_moves=1)
    assert not any(i.range == PREF for i in analyze(one, snap, book).itineraries)
    two = make_cfg(split_stays__max_moves=2)
    it = next(i for i in analyze(two, snap, book).itineraries if i.range == PREF)
    assert [s.site for s in it.segments] == [20, 22, 24] and it.moves == 2


def test_fewest_moves_then_closest_sites(cfg, book):
    # Both 22 and 100 can take the second half; 22 is much closer to 20
    free = {20: [(D(2027, 6, 18), D(2027, 6, 22))], 22: [(D(2027, 6, 22), D(2027, 6, 27))],
            100: [(D(2027, 6, 22), D(2027, 6, 27))]}
    snap = make_snapshot(free)
    ctx = Context(cfg, snap, book)
    it = best_itinerary(ctx, PREF, 1)
    assert [s.site for s in it.segments] == [20, 22]


def test_split_segments_must_start_inside_booking_window(cfg, book):
    # Second segment would start Jun 22, after the window edge Jun 20 -> can't book it yet
    snap = make_snapshot({20: [(D(2027, 6, 18), D(2027, 6, 22))], 24: [(D(2027, 6, 22), D(2027, 6, 27))]},
                         edge=D(2027, 6, 20))
    a = analyze(cfg, snap, book)
    assert not any(i.range == PREF for i in a.itineraries)


def test_split_disabled(book):
    c = make_cfg(split_stays__enabled=False)
    snap = make_snapshot({20: [(D(2027, 6, 18), D(2027, 6, 22))], 24: [(D(2027, 6, 22), D(2027, 6, 27))]})
    assert analyze(c, snap, book).itineraries == []
