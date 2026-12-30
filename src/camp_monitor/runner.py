"""The monitoring workflow: fetch → analyze → compare → notify → save → report."""
from __future__ import annotations

import datetime as dt
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

from . import messages as M
from .analysis import Context, analyze
from .config import Config, load_bookings, load_config
from .notify import Notifier, NotifyError
from .releases import EASTERN, releases_on
from .report import build_context, render
from .reserveohio import ReserveOhioClient, ReserveOhioError, ReserveOhioFormatError, Snapshot, count_open
from .sites import SiteBook, load_sites
from .state import State, iso, parse_time
from .tracker import Plan, update
from .watchdog import back_online_message

log = logging.getLogger(__name__)
ALERT_REPEAT = dt.timedelta(hours=6)
FAILURES_BEFORE_ALERT = 3
MISMATCHES_BEFORE_ALERT = 3


@dataclass
class Paths:
    root: Path = Path(".")

    @property
    def config(self): return self.root / "config.yaml"
    @property
    def booked(self): return self.root / "booked.yaml"
    @property
    def sites(self): return self.root / "data" / "sites.csv"
    @property
    def state_dir(self): return self.root / "state"
    @property
    def state(self): return self.state_dir / "state.json"
    @property
    def snapshot(self): return self.state_dir / "latest_snapshot.json"
    @property
    def site_dir(self): return self.root / "site"


def expected_eligible(cfg: Config, book: SiteBook) -> int:
    return sum(1 for s in book.by_number.values()
               if s.web_bookable and s.type in cfg.allowed_types and s.site not in cfg.excluded_sites)


def _type_of_factory(book: SiteBook, snap: Snapshot | None):
    def type_of(site: int) -> str:
        info = book.get(site)
        if info:
            return info.type_short
        if snap:
            for s in snap.sites.values():
                if s.number == site:
                    return s.type_name.replace("Campsite ", "")
        return "?"
    return type_of


def _alert_due(last: str | None, now: dt.datetime) -> bool:
    t = parse_time(last)
    return t is None or now - t >= ALERT_REPEAT


def _revert(state: State, plan: Plan, before: dict) -> None:
    """Discord failed: make sure these items are sent again next time."""
    for obj in list(plan.singles) + list(plan.splits):
        o = state.opportunities.get(obj.key)
        if o:
            o.needs_notify = True
            o.last_notified = before.get(obj.key)
    for g, change, prev, _ in plan.groups:
        key = g.key if g is not None else change.split(":", 1)[1]
        gs = state.group_ranges.get(key)
        if gs:
            gs.last_notified_total = prev
            gs.last_notified = before.get(key)
    for o in plan.gone:
        o.gone_notified = False
    for c in plan.backup_new:
        o = state.backup_sites.get(c.key)
        if o:
            o.needs_notify = True
            o.last_notified = before.get(c.key)
    for o in plan.backup_gone:
        o.gone_notified = False


def cross_check(cfg: Config, state: State, snap: Snapshot, client: ReserveOhioClient,
                now: dt.datetime) -> M.Message | None:
    """Compare our reading of the data with ReserveOhio's own search.

    Uses the newest bookable arrival date, because stays that run past the
    window edge are the easiest to misread. Someone booking between the two
    requests can cause a one-off difference, so only a difference that lasts
    MISMATCHES_BEFORE_ALERT checks in a row is reported."""
    arrival = min(snap.last_bookable_arrival, cfg.last_arrival)
    if arrival < max(cfg.earliest_arrival, now.astimezone(EASTERN).date()):
        return None
    try:
        theirs = client.search_counts(cfg.park_id, cfg.facility_id, arrival, cfg.min_nights)
    except ReserveOhioError as e:
        log.warning("Could not double-check against ReserveOhio's search: %s", e)
        return None
    ours = count_open(snap, arrival, cfg.min_nights)
    diff = [f"{t}: monitor sees {ours.get(t, 0)}, ReserveOhio's search says {theirs.get(t, 0)}"
            for t in cfg.allowed_types if ours.get(t, 0) != theirs.get(t, 0)]
    if not diff:
        log.info("Double-check OK: matches ReserveOhio's search for %s, %d nights.", arrival, cfg.min_nights)
        state.mismatches = 0
        if state.mismatch_alert_sent:
            state.mismatch_alert_sent = None
            return M.status_message("✅ Monitor matches ReserveOhio again",
                                    ["Its results agree with ReserveOhio's own search."], ok=True)
        return None
    state.mismatches += 1
    log.warning("Differs from ReserveOhio's search for %s, %d nights: %s", arrival, cfg.min_nights, "; ".join(diff))
    if state.mismatches < MISMATCHES_BEFORE_ALERT or not _alert_due(state.mismatch_alert_sent, now):
        return None
    state.mismatch_alert_sent = iso(now)
    return M.status_message(
        "⚠️ Monitor disagrees with ReserveOhio",
        [f"For arrival {arrival:%a %b} {arrival.day}, {cfg.min_nights} nights:", *diff, "",
         "The monitor may be missing sites or listing ones that are taken. "
         "Check ReserveOhio directly until this is fixed."], ok=False)


def run_check(paths: Paths, notifier: Notifier | None, client: ReserveOhioClient | None = None,
              now: dt.datetime | None = None, force: bool = False, during_watch: bool = False,
              snapshot: Snapshot | None = None, timer: bool = False) -> int:
    """One monitoring pass. Returns a process exit code (0 = fine).

    timer: started by the PC's own timer. The PC runs one job at a time, so if
    this is running then no release watch is; never pause for one."""
    now = now or dt.datetime.now(dt.timezone.utc)
    cfg = load_config(paths.config)
    state = State.load(paths.state)
    if not force and not state.due(now, cfg.check_interval_minutes):
        log.info("Not due yet (every %d min; last check %s). Skipping.", cfg.check_interval_minutes, state.last_attempt)
        return 0
    if not (force or during_watch or timer) and release_watch_active(cfg, state, now):
        log.info("A release-morning watch is running now and handles checks; skipping this scheduled check.")
        return 0
    book = load_sites(paths.sites, cfg.adjacent_meters)
    bookings = load_bookings(paths.booked)
    today = now.astimezone(EASTERN).date()
    first = max(cfg.earliest_arrival, today)
    analysis = None
    to_send = []

    if first > cfg.last_night:
        log.info("The configured season is over — nothing to check. Update the dates in config.yaml.")
        state.record_success(now)
        _finish(paths, cfg, book, None, state, bookings, None, now)
        return 0

    try:
        if snapshot is None and client is None:
            client = ReserveOhioClient()
        snap = snapshot or client.snapshot(cfg.facility_id, first, cfg.last_night)
    except ReserveOhioError as e:
        log.error("%s", e)
        state.record_failure(now, str(e))
        code = 0
        if isinstance(e, ReserveOhioFormatError) or state.consecutive_failures >= FAILURES_BEFORE_ALERT:
            code = 1
            if _alert_due(state.failure_alert_sent, now):
                to_send.append(M.status_message(
                    "⚠️ Monitor can't read ReserveOhio",
                    [str(e), f"Failed {state.consecutive_failures} check(s) in a row. "
                     "If this continues, see TROUBLESHOOTING.md → 'Availability checks fail'."], ok=False))
                state.failure_alert_sent = iso(now)
        _send(notifier, to_send)
        _finish(paths, cfg, book, None, state, bookings, None, now)
        return code

    ctx = Context(cfg, snap, book, bookings)
    expected = expected_eligible(cfg, book)
    unknown = sorted(n for n in ctx.eligible if n not in book)
    if unknown:
        log.warning("ReserveOhio lists site(s) not in data/sites.csv: %s — run 'build-sites'.", unknown)
    if expected and len(ctx.eligible) < 0.8 * expected:
        msg = (f"ReserveOhio returned only {len(ctx.eligible)} qualifying sites (expected about {expected}). "
               "The website may have changed or sites were reclassified. No availability alerts were sent.")
        log.error(msg)
        state.record_failure(now, msg)
        if _alert_due(state.website_alert_sent, now):
            _send(notifier, [M.status_message("⚠️ ReserveOhio data looks different", [msg], ok=False)])
            state.website_alert_sent = iso(now)
        _finish(paths, cfg, book, None, state, bookings, snap, now)
        return 1

    header = None
    if state.note_window_edge(now, snap.last_bookable_arrival, during_watch):
        stamp = now.astimezone(EASTERN).strftime("%I:%M:%S %p ET").lstrip("0")
        header = (f"📅 **Booking window moved** — arrivals through {snap.last_bookable_arrival:%a %b} "
                  f"{snap.last_bookable_arrival.day} are now bookable (first seen {stamp}).")

    analysis = analyze(cfg, snap, book, bookings)
    type_of = _type_of_factory(book, snap)
    before = {k: o.last_notified for k, o in state.opportunities.items()}
    before.update({k: g.last_notified for k, g in state.group_ranges.items()})
    before.update({k: o.last_notified for k, o in state.backup_sites.items()})
    plan = update(state, cfg, analysis, book, now, type_of)
    to_send = M.build_messages(cfg, book, analysis, plan, type_of, now, header)
    if header and not to_send:
        to_send = [M.Message("📅 Booking window moved", [header, "", "No new qualifying availability for your dates."],
                             cfg.booking_url, M.GREY)]

    # Evening reminder before a release morning
    now_et = now.astimezone(EASTERN)
    tomorrow = today + dt.timedelta(days=1)
    rem_key = tomorrow.isoformat()
    if cfg.release_reminders and now_et.hour >= 17 and rem_key not in state.reminders_sent:
        rel = [r for r in releases_on(cfg, tomorrow, snap.last_bookable_arrival) if not r.opened]
        if rel:
            to_send.append(M.reminder_message(cfg, rel, tomorrow))
            state.reminders_sent = (state.reminders_sent + [rem_key])[-60:]

    back = back_online_message(cfg, state, now)
    if back:
        to_send.append(back)

    # The release watch checks every minute, so it skips this extra request.
    if snapshot is None and not during_watch:
        note = cross_check(cfg, state, snap, client, now)
        if note:
            to_send.append(note)

    if state.failure_alert_sent or state.website_alert_sent:
        to_send.append(M.status_message("✅ Monitor is working again",
                                        ["ReserveOhio checks are succeeding again."], ok=True))
        state.failure_alert_sent = state.website_alert_sent = None

    try:
        _send(notifier, to_send, raise_errors=True)
    except NotifyError as e:
        log.error("Notification failed: %s", e)
        _revert(state, plan, before)
        state.record_success(now)
        state.last_error = f"Discord: {e}"
        _finish(paths, cfg, book, analysis, state, bookings, snap, now)
        return 1

    if not getattr(notifier, "delivers", True):
        _revert(state, plan, before)        # nobody saw them: keep them pending
    state.record_success(now)
    _finish(paths, cfg, book, analysis, state, bookings, snap, now)
    log.info("Check complete: %d qualifying sites, %d single stays, %d split stays, %d group ranges, %d message(s).",
             analysis.eligible_count, sum(len(v) for v in analysis.singles.values()),
             len(analysis.itineraries), len(analysis.groups), len(to_send))
    return 0


def _send(notifier: Notifier | None, msgs, raise_errors: bool = False) -> None:
    if not msgs or notifier is None:
        return
    try:
        notifier.send(msgs)
    except NotifyError:
        if raise_errors:
            raise
        log.exception("Could not send alert")


def _finish(paths, cfg, book, analysis, state, bookings, snap, now) -> None:
    state.save(paths.state)
    if snap is not None:
        paths.snapshot.write_text(json.dumps(snap.to_json(), separators=(",", ":")), encoding="utf-8")
    type_of = _type_of_factory(book, snap)
    render(build_context(cfg, book, analysis, state, bookings, type_of, now), paths.site_dir)


def _todays_releases(cfg: Config, state: State, now: dt.datetime, include_opened: bool = False):
    today = now.astimezone(EASTERN).date()
    edge = dt.date.fromisoformat(state.window_edge) if state.window_edge else None
    return [r for r in releases_on(cfg, today, edge) if include_opened or not r.opened]


def release_watch_active(cfg: Config, state: State, now: dt.datetime) -> bool:
    """True from 5 minutes before the watch window until it ends, on release days."""
    rw = cfg.release_watch
    if not rw.enabled or not _todays_releases(cfg, state, now, include_opened=True):
        return False
    now_et = now.astimezone(EASTERN)
    start = dt.datetime.combine(now_et.date(), rw.start, EASTERN) - dt.timedelta(minutes=5)
    end = dt.datetime.combine(now_et.date(), rw.end, EASTERN)
    return start <= now_et < end


def wait_for_release_watch(paths: Paths, clock=lambda: dt.datetime.now(dt.timezone.utc),
                           sleep=time.sleep) -> bool:
    """Decide whether to watch this morning; if so, sleep until the watch window.
    Returns True if the watch should run now."""
    cfg = load_config(paths.config)
    rw = cfg.release_watch
    if not rw.enabled:
        log.info("Release watch is turned off in config.yaml.")
        return False
    now = clock()
    now_et = now.astimezone(EASTERN)
    state = State.load(paths.state)
    todays = _todays_releases(cfg, state, now)
    if not todays:
        log.info("No arrival dates in your range open today (%s). Nothing to watch.", now_et.date())
        return False
    start = dt.datetime.combine(now_et.date(), rw.start, EASTERN)
    end = dt.datetime.combine(now_et.date(), rw.end, EASTERN)
    if now_et >= end:
        log.info("Release watch window (%s–%s ET) already over.", rw.start, rw.end)
        return False
    if now_et < start - dt.timedelta(minutes=75):
        log.info("Too early (%s ET); a later scheduled run will handle the watch.", now_et.strftime("%H:%M"))
        return False
    log.info("Release day: arrival(s) %s open today. Watching %s–%s ET.",
             ", ".join(str(r.arrival) for r in todays), rw.start, rw.end)
    wait = (start - now_et).total_seconds()
    if wait > 0:
        log.info("Waiting %.0f minutes until the watch starts.", wait / 60)
        sleep(wait)
    return True


def run_release_watch(paths: Paths, notifier: Notifier | None, client: ReserveOhioClient | None = None,
                      clock=lambda: dt.datetime.now(dt.timezone.utc), sleep=time.sleep,
                      skip_wait: bool = False) -> int:
    """Poll every `poll_seconds` through the watch window, running a full check each time.
    (On GitHub, the waiting is done first by wait_for_release_watch so the latest
    saved state can be re-downloaded just before watching.)"""
    if not skip_wait and not wait_for_release_watch(paths, clock, sleep):
        return 0
    cfg = load_config(paths.config)
    rw = cfg.release_watch
    end = dt.datetime.combine(clock().astimezone(EASTERN).date(), rw.end, EASTERN)
    code = 0
    client = client or ReserveOhioClient(retries=2, backoff=5)
    while clock().astimezone(EASTERN) < end:
        code = max(code, run_check(paths, notifier, client, now=clock(), force=True, during_watch=True))
        sleep(rw.poll_seconds)
    log.info("Release watch finished.")
    return code
