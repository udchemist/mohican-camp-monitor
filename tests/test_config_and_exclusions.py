import datetime as dt

import pytest
import yaml

from camp_monitor.analysis import Context, analyze
from camp_monitor.config import ConfigError, load_config, parse_bookings, parse_config
from camp_monitor.reserveohio import Night, Site
from conftest import D, ROOT, make_cfg, make_snapshot

JUNE = (D(2027, 6, 11), D(2027, 7, 31))
SPEC_EXCLUDED = {1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41,
                 45, 47, 49, 51, 53, 55, 57, 59}


def test_shipped_config_loads_and_matches_requirements():
    c = load_config(ROOT / "config.yaml")
    assert c.earliest_arrival == D(2027, 6, 11)
    assert c.latest_departure == D(2027, 7, 31)
    assert (c.preferred_arrival, c.preferred_departure) == (D(2027, 6, 18), D(2027, 6, 27))
    assert (c.min_nights, c.max_nights) == (7, 9)
    assert c.excluded_sites == SPEC_EXCLUDED
    assert c.allowed_types == ("Campsite Electric", "Campsite Full Hookup")
    assert c.desired_sites == 5 and c.minimum_full_group == 4
    assert c.reservation_mode == "prepare_only"


@pytest.mark.parametrize("path,value,msg", [
    ("trip__earliest_arrival", "June 11", "should be a date"),
    ("trip__min_nights", 10, "min_nights"),
    ("trip__preferred_arrival", "2027-05-01", "preferred dates"),
    ("monitoring__check_interval_minutes", 5, "at least 10"),
    ("reservations__mode", "auto_book", "prepare_only"),
    ("group__minimum_full_group", 6, "minimum_full_group"),
])
def test_bad_settings_give_plain_english_errors(path, value, msg):
    with pytest.raises(ConfigError, match=msg):
        make_cfg(**{path: value})


def test_yaml_formatting_mistake_is_explained(tmp_path):
    p = tmp_path / "config.yaml"
    p.write_text("trip:\n  earliest_arrival:2027-06-11\n   bad: [", encoding="utf-8")
    with pytest.raises(ConfigError, match="formatting mistake"):
        load_config(p)


def test_bookings_parse_and_validate():
    b = parse_bookings({"reservations": [
        {"site": 20, "arrival": "2027-06-18", "departure": "2027-06-27", "status": "booked"}]})
    assert b[0].site == 20 and b[0].nights == 9
    with pytest.raises(ConfigError, match="departure must be after"):
        parse_bookings({"reservations": [{"site": 1, "arrival": "2027-06-18", "departure": "2027-06-18"}]})
    with pytest.raises(ConfigError, match="status"):
        parse_bookings({"reservations": [{"site": 1, "arrival": "2027-06-18", "departure": "2027-06-20",
                                          "status": "paid"}]})
    # your real booked.yaml must always be valid (its contents change as you book)
    assert isinstance(parse_bookings(yaml.safe_load((ROOT / "booked.yaml").read_text())), list)


def test_every_excluded_site_is_ignored_even_when_free(cfg, book):
    snap = make_snapshot({n: [JUNE] for n in range(1, 154)})
    ctx = Context(cfg, snap, book)
    assert not (set(ctx.eligible) & SPEC_EXCLUDED)
    a = analyze(cfg, snap, book)
    reported = {s for sites in a.singles.values() for s in sites}
    assert not (reported & SPEC_EXCLUDED)


def test_other_pull_through_and_odd_sites_are_not_excluded(cfg, book):
    snap = make_snapshot({n: [JUNE] for n in (43, 61, 63, 65, 133, 153, 2, 26)})
    a = analyze(cfg, snap, book)
    reported = {s for sites in a.singles.values() for s in sites}
    assert {43, 61, 63, 65, 133, 153, 2, 26} <= reported


def test_non_electric_tent_cabin_and_phone_only_sites_are_ignored(cfg, book):
    nights = {D(2027, 6, 11) + dt.timedelta(days=i): Night(True) for i in range(50)}
    extra = {
        "T-1": Site(1, "T-1", None, "Campsite Tent Only", True, 40.6, -82.2, nights),
        "SC 2": Site(2, "SC 2", None, "Sherman Cabin", True, 40.6, -82.2, nights),
        "154": Site(3, "154", 154, "Campsite Non-Electric", True, 40.6, -82.2, nights),
        "132": Site(4, "132", 132, "Campsite Electric", False, 40.6, -82.2, nights),  # phone only
    }
    snap = make_snapshot({}, extra_sites=extra)
    ctx = Context(cfg, snap, book)
    assert not ({154, 132, None} & set(ctx.eligible))
    assert analyze(cfg, snap, book).singles == {}


def test_exclusions_are_editable_in_config():
    c = make_cfg(sites__excluded_sites=[2, 4])
    assert c.excluded_sites == {2, 4}
