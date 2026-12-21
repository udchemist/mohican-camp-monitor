import datetime as dt
from pathlib import Path

import pytest

from camp_monitor.analysis import DateRange, analyze
from camp_monitor.messages import build_messages
from camp_monitor.notify import DiscordNotifier, Message, NotifyError
from camp_monitor.state import State
from camp_monitor.tracker import update
from conftest import D, UTC, make_snapshot

PREF = DateRange(D(2027, 6, 18), D(2027, 6, 27))


class FakeResp:
    def __init__(self, code, body=None):
        self.status_code, self._body, self.text = code, body or {}, str(body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, codes):
        self.codes, self.posts = list(codes), []

    def post(self, url, json=None, timeout=None):
        self.posts.append(json)
        code = self.codes.pop(0) if self.codes else 204
        return FakeResp(code, {"retry_after": 0.1} if code == 429 else {})


def discord(codes=()):
    s = FakeSession(codes)
    return DiscordNotifier("https://discord.com/api/webhooks/x/y", session=s, sleep=lambda *_: None), s


def test_discord_never_mentions_anyone():
    n, s = discord()
    n.send([Message("t", ["@everyone hi", "<@123>"])])
    assert s.posts[0]["allowed_mentions"] == {"parse": []}
    assert "content" not in s.posts[0]


def test_discord_splits_large_updates():
    n, s = discord()
    n.send([Message(f"m{i}", ["x" * 3000]) for i in range(12)])
    assert len(s.posts) >= 2
    for p in s.posts:
        assert len(p["embeds"]) <= 10
        assert sum(len(e["description"]) for e in p["embeds"]) <= 6000


def test_discord_retries_rate_limit_then_succeeds():
    n, s = discord([429, 204])
    n.send([Message("t", ["hi"])])
    assert len(s.posts) == 2


def test_discord_deleted_webhook_gives_clear_error():
    n, _ = discord([404])
    with pytest.raises(NotifyError, match="DISCORD_WEBHOOK_URL"):
        n.send([Message("t", ["hi"])])


def test_missing_webhook_is_explained():
    with pytest.raises(NotifyError, match="secret"):
        DiscordNotifier("")


def test_message_contents_meet_requirements(cfg, book):
    free = {20: [(PREF.arrival, PREF.departure)], 22: [(PREF.arrival, PREF.departure)],
            30: [(D(2027, 6, 18), D(2027, 6, 22))], 34: [(D(2027, 6, 22), D(2027, 6, 27))]}
    a = analyze(cfg, make_snapshot(free), book)
    now = dt.datetime(2027, 1, 5, 12, tzinfo=UTC)
    plan = update(State(), cfg, a, book, now, lambda s: "Electric")
    msgs = build_messages(cfg, book, a, plan, lambda s: "Electric", now)
    text = "\n".join(m.title + "\n" + m.text() for m in msgs)
    # individual: site, type, dates, nights, whole stay, preferred flag, proximity, link
    assert "**Site 20** · Electric" in text
    assert "Fri Jun 18 → Sun Jun 27 (9 nights)" in text
    assert "Whole stay, one site" in text
    assert "PREFERRED DATES" in text
    assert "nearest 22 (30 m, adjacent)" in text
    assert all(m.url and "reserveohio.com" in m.url for m in msgs if "No longer" not in m.title)
    # group: count out of 5, needed, best combination, proximity
    assert "2 of 5 sites available" in text and "Needs 2 more for 4, 3 more for 5" in text
    assert "Best 2: sites 20, 22 — Adjacent" in text
    assert "🆕 new" in text
    # no @ mentions anywhere
    assert "@" not in text


def test_split_message_explains_moves(cfg, book):
    free = {20: [(D(2027, 6, 18), D(2027, 6, 22))], 24: [(D(2027, 6, 22), D(2027, 6, 27))]}
    a = analyze(cfg, make_snapshot(free), book)
    now = dt.datetime(2027, 1, 5, 12, tzinfo=UTC)
    plan = update(State(), cfg, a, book, now, lambda s: "Electric")
    msgs = build_messages(cfg, book, a, plan, lambda s: "Electric", now)
    split = next(m for m in msgs if "campsite change" in m.title)
    t = split.text()
    assert "1 move(s), 2 separate reservations, no gaps" in t
    assert "Site 20 (Electric): Fri Jun 18 → Tue Jun 22 (4 nights)" in t
    assert "Site 24 (Electric): Tue Jun 22 → Sun Jun 27 (5 nights)" in t
    assert "move on Tue Jun 22" in t


def test_group_alert_collapses_overlapping_dates_with_same_sites(cfg, book):
    free = {s: [(D(2027, 6, 16), D(2027, 6, 29))] for s in (20, 22, 24)}
    a = analyze(cfg, make_snapshot(free), book)
    now = dt.datetime(2027, 1, 5, 12, tzinfo=UTC)
    plan = update(State(), cfg, a, book, now, lambda s: "Electric")
    msgs = build_messages(cfg, book, a, plan, lambda s: "Electric", now)
    g = next(m for m in msgs if "Group" in m.title).text()
    assert g.count("Best 3: sites 20, 22, 24") == 1          # one entry, not one per date range
    assert "Same sites also work for:" in g
    assert "PREFERRED" in g


def test_alerts_name_sites_the_way_reserveohio_lists_them():
    """ReserveOhio links can't pre-fill site/dates, so alerts give the Site List name."""
    from camp_monitor.messages import how_to_book, ro_name
    from camp_monitor.sites import load_sites
    book = load_sites(Path(__file__).resolve().parents[1] / "data" / "sites.csv", 35)
    assert ro_name(book, 20) == "Campsite Electric #020"
    assert ro_name(book, 33) == "Campsite Full Hookup #033"
    line = how_to_book(book, [20, 33], "Fri Jun 18 → Sun Jun 27 (9 nights)")
    assert "*Campsite Electric #020*" in line and "Jun 18" in line and "Site List" in line
