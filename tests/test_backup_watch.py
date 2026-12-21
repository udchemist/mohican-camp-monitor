"""Backup watch: sites free for one fixed stay, nearest to sites you already hold."""
import datetime as dt

import pytest
from conftest import D, UTC, make_book, make_cfg, make_snapshot

from camp_monitor.analysis import analyze
from camp_monitor.config import Booking, ConfigError
from camp_monitor.messages import build_messages
from camp_monitor.state import State
from camp_monitor.tracker import update

A, DEP = D(2027, 6, 21), D(2027, 7, 4)          # the backup stay
FULL = [(A, DEP)]
NOW = dt.datetime(2027, 1, 5, 17, tzinfo=UTC)
BOOKED = [Booking(112, A, D(2027, 7, 5)), Booking(117, A, DEP)]


def run(free, cfg=None, bookings=BOOKED):
    cfg = cfg or make_cfg()
    book = make_book()
    return cfg, book, analyze(cfg, make_snapshot(free), book, bookings)


def test_lists_sites_free_for_the_whole_stay_nearest_first():
    _, _, an = run({115: FULL, 119: FULL, 150: FULL, 114: [(A, D(2027, 7, 1))]})
    sites = [c.site for c in an.backup.candidates]
    assert 114 not in sites                         # only free for part of the stay
    assert 112 not in sites and 117 not in sites    # the sites you already hold
    assert sites[:2] == [115, 119]                  # adjacent to 117 first
    assert sites[-1] == 150                         # far away last
    assert an.backup.candidates[0].adjacent and an.backup.candidates[0].nearest == 117


def test_respects_your_site_exclusions():
    _, _, an = run({21: FULL, 22: FULL})            # odd sites 1-41 are excluded
    assert [c.site for c in an.backup.candidates] == [22]


def test_best_additions_and_sites_still_needed():
    _, _, an = run({115: FULL, 119: FULL, 150: FULL})
    b = an.backup
    assert b.best_add == [115, 119, 150]            # 2 held + 3 = group of 5
    assert b.needed_for == {4: 0, 5: 0}
    _, _, an = run({115: FULL})
    assert an.backup.needed_for == {4: 1, 5: 2}


def test_does_not_change_the_main_search():
    cfg_on, _, with_backup = run({20: [(D(2027, 6, 18), D(2027, 6, 27))], 115: FULL})
    cfg_off = make_cfg(backup_watch__enabled=False)
    _, _, without = run({20: [(D(2027, 6, 18), D(2027, 6, 27))], 115: FULL}, cfg_off)
    assert without.backup is None
    assert with_backup.singles == without.singles and len(with_backup.groups) == len(without.groups)


def test_alerts_new_then_quiet_then_gone_then_back():
    cfg, book, an = run({115: FULL})
    st = State()
    p1 = update(st, cfg, an, book, NOW, lambda s: "Electric")
    assert [c.site for c in p1.backup_new] == [115]
    msgs = build_messages(cfg, book, an, p1, lambda s: "Electric", NOW)
    backup = [m for m in msgs if m.title.startswith("🛟")]
    assert backup and "Site 115" in backup[0].text() and "Jun 21" in backup[0].text()

    p2 = update(st, cfg, an, book, NOW + dt.timedelta(minutes=30), lambda s: "Electric")
    assert not p2.backup_new                        # unchanged: never repeated

    _, _, gone = run({})
    p3 = update(st, cfg, gone, book, NOW + dt.timedelta(hours=1), lambda s: "Electric")
    assert [o.key for o in p3.backup_gone] == ["backup:115:2027-06-21_2027-07-04"]
    assert not any(o.key.startswith("backup:") for o in p3.gone)   # kept apart from the main search

    p4 = update(st, cfg, an, book, NOW + dt.timedelta(hours=3), lambda s: "Electric")
    assert p4.backup_new and p4.backup_back


def test_changing_the_backup_dates_forgets_old_ones_quietly():
    cfg, book, an = run({115: FULL})
    st = State()
    update(st, cfg, an, book, NOW, lambda s: "Electric")
    cfg2 = make_cfg(backup_watch__departure="2027-07-03")
    _, _, an2 = run({}, cfg2)
    p = update(st, cfg2, an2, book, NOW + dt.timedelta(hours=1), lambda s: "Electric")
    assert not p.backup_gone and not st.backup_sites


def test_backup_state_survives_save_and_load(tmp_path):
    cfg, book, an = run({115: FULL})
    st = State()
    update(st, cfg, an, book, NOW, lambda s: "Electric")
    st.save(tmp_path / "s.json")
    assert list(State.load(tmp_path / "s.json").backup_sites) == ["backup:115:2027-06-21_2027-07-04"]


def test_settings_are_checked():
    with pytest.raises(ConfigError, match="14 nights"):
        make_cfg(backup_watch__departure="2027-07-10")
    with pytest.raises(ConfigError, match="near_sites"):
        make_cfg(backup_watch__near_sites=[])
