"""Regression tests for the Dec 28, 2026 bug: open sites were reported as taken.

ReserveOhio leaves out nights past the window edge that nobody has reserved, and
cuts every answer off at 21 nights. The expected numbers here come from
ReserveOhio's own search, not from our reading of the data."""
import copy
import datetime as dt
import json

import pytest

from camp_monitor.analysis import DateRange, analyze
from camp_monitor.reserveohio import (ReserveOhioClient, ReserveOhioError, ReserveOhioFormatError, check_complete,
                                      count_open, parse_grid)
from camp_monitor.runner import run_check
from camp_monitor.state import State
from conftest import D, FIXTURES, UTC, make_cfg, make_book
from test_runner_and_client import project, silent  # noqa: F401  (project is a fixture)

REAL = json.loads((FIXTURES / "grid_and_search_2026-12-30.json").read_text())
EDGE = D(2027, 6, 30)
NOW = dt.datetime(2026, 12, 30, 18, tzinfo=UTC)


class ReplayClient(ReserveOhioClient):
    """The real client, answering from saved ReserveOhio data (cut off at 21 nights, like the real one)."""
    def __init__(self, blocks=None, counts=None):
        super().__init__(sleep=lambda *_: None)
        self.blocks, self.counts, self.asked = blocks or REAL["blocks"], counts, []

    def fetch_grid(self, fid, first, last):
        self.asked.append((first, last))
        last = min(last, first + dt.timedelta(days=20))
        out = copy.deepcopy(self.blocks[0])
        for uid, u in out["Facility"]["Units"].items():
            every = {}
            for b in self.blocks:
                every.update(b["Facility"]["Units"][uid]["Slices"])
            u["Slices"] = {k: v for k, v in every.items() if first <= D.fromisoformat(v["Date"][:10]) <= last}
        return out

    def search_counts(self, park, fid, arrival, nights):
        if isinstance(self.counts, Exception):
            raise self.counts
        if self.counts is not None:
            return self.counts
        return next(c["counts"] for c in REAL["search"] if c["arrival"] == arrival.isoformat() and c["nights"] == nights)


def real(first=D(2027, 6, 11), last=D(2027, 7, 30)):
    return ReplayClient().snapshot(515, first, last)


@pytest.mark.parametrize("c", REAL["search"], ids=lambda c: f"{c['arrival']}+{c['nights']}")
def test_counts_match_reserveohios_own_search(c):
    ours = count_open(real(), D.fromisoformat(c["arrival"]), c["nights"])
    assert {k: v for k, v in ours.items()} == c["counts"]


def test_the_saved_data_really_contains_open_stays_past_the_edge():
    at_edge = REAL["search"][0]
    assert at_edge["arrival"] == EDGE.isoformat() and at_edge["counts"]["Campsite Electric"] > 0


def test_open_stay_past_the_edge_is_found_and_reported():
    a = analyze(make_cfg(), real(), make_book())
    assert a.singles.get(DateRange(EDGE, EDGE + dt.timedelta(days=7)))


def test_all_dates_are_fetched_in_blocks_reserveohio_answers_in_full():
    c = ReplayClient()
    snap = c.snapshot(515, D(2027, 6, 11), D(2027, 7, 30))
    assert c.asked == [(D(2027, 6, 11), D(2027, 6, 30)), (D(2027, 7, 1), D(2027, 7, 13))]   # edge + 14 nights
    assert max(d for s in snap.sites.values() for d in s.nights) == D(2027, 7, 13)


def test_missing_nights_inside_the_window_are_never_treated_as_open():
    blocks = copy.deepcopy(REAL["blocks"])
    unit = next(u for u in blocks[0]["Facility"]["Units"].values() if u["ShortName"] == "020")
    unit["Slices"] = {k: v for k, v in unit["Slices"].items() if not v["Date"].startswith("2027-06-22")}
    snap = ReplayClient(blocks).snapshot(515, D(2027, 6, 11), D(2027, 7, 30))
    assert not snap.sites["020"].is_free(D(2027, 6, 22))


def test_reserved_nights_past_the_edge_stay_taken():
    raw = {}
    for b in REAL["blocks"]:
        for u in b["Facility"]["Units"].values():
            for v in u["Slices"].values():
                if D.fromisoformat(v["Date"][:10]) > EDGE:
                    raw[(u["ShortName"], D.fromisoformat(v["Date"][:10]))] = v["IsFree"]
    snap = real()
    assert raw and all(snap.sites[k].is_free(d) == free for (k, d), free in raw.items() if d <= D(2027, 7, 13))


def test_an_answer_that_is_cut_short_is_an_error_not_taken_nights():
    with pytest.raises(ReserveOhioFormatError, match="left out"):
        check_complete(parse_grid(REAL["blocks"][0]), D(2027, 6, 1), D(2027, 6, 30))


def test_disagreement_with_search_alerts_after_three_checks_then_recovers(project):
    wrong = {"Campsite Electric": 99, "Campsite Full Hookup": 0}
    seen = []
    for i in range(4):
        n = silent()
        assert run_check(project, n, ReplayClient(counts=wrong), now=NOW + dt.timedelta(minutes=10 * i)) == 0
        seen.append(sum("disagrees" in m.title for m in n.sent))
    assert seen == [0, 0, 1, 0]
    n = silent()
    run_check(project, n, ReplayClient(), now=NOW + dt.timedelta(minutes=40))
    assert any("matches ReserveOhio again" in m.title for m in n.sent)
    assert State.load(project.state).mismatches == 0


def test_failed_double_check_does_not_stop_the_check(project):
    n = silent()
    assert run_check(project, n, ReplayClient(counts=ReserveOhioError("down")), now=NOW) == 0
    assert State.load(project.state).last_success and any("newly available" in m.title for m in n.sent)
