"""Command line entry point:  python -m camp_monitor <command>

Commands
  check            Run one check (skips if not due yet; --force to run anyway)
  release-watch    On release mornings, watch closely from ~6:50 to 7:30 AM ET
  validate         Fetch live data and print a plain summary to compare with the website
  build-sites      Refresh data/sites.csv from ReserveOhio (after site changes)
  test-discord     Send a test message to your Discord channel
Add --dry-run to print messages instead of sending them to Discord.
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import sys
import time
from pathlib import Path

from .config import ConfigError, load_config
from .notify import ConsoleNotifier, DiscordNotifier, Message, NotifyError
from .runner import Paths, expected_eligible, run_check, run_release_watch, wait_for_release_watch


def _notifier(cfg_enabled: bool, dry_run: bool):
    if dry_run:
        return ConsoleNotifier()
    if not cfg_enabled:
        logging.info("Discord is turned off in config.yaml — messages will only be printed.")
        return ConsoleNotifier()
    if not os.environ.get("DISCORD_WEBHOOK_URL"):
        logging.warning("DISCORD_WEBHOOK_URL is not set — printing messages instead of sending "
                        "(they'll be sent once Discord is set up).")
        return ConsoleNotifier(delivers=False)
    return DiscordNotifier.from_env()


def cmd_validate(paths: Paths, site: int | None) -> int:
    from .analysis import Context
    from .releases import EASTERN
    from .reserveohio import ReserveOhioClient, count_open
    from .sites import load_sites
    cfg = load_config(paths.config)
    book = load_sites(paths.sites, cfg.adjacent_meters)
    today = dt.datetime.now(EASTERN).date()
    first = max(cfg.earliest_arrival, today)
    snap = ReserveOhioClient().snapshot(cfg.facility_id, first, cfg.last_night)
    ctx = Context(cfg, snap, book)
    print(f"Facility: {snap.facility_name} (#{snap.facility_id})")
    print(f"Fetched: {snap.fetched_at:%Y-%m-%d %H:%M} UTC")
    print(f"Bookable arrivals through: {snap.last_bookable_arrival}  (max stay {snap.max_stay} nights)")
    types: dict[str, int] = {}
    for s in snap.sites.values():
        types[s.type_name] = types.get(s.type_name, 0) + 1
    print("Site types on ReserveOhio:", ", ".join(f"{k}: {v}" for k, v in sorted(types.items())))
    exp = expected_eligible(cfg, book)
    print(f"Qualifying sites (after your exclusions): {len(ctx.eligible)}  (sites.csv expects {exp})")
    missing = sorted(n for n in ctx.eligible if n not in book)
    if missing:
        print("  ! Not in sites.csv (run build-sites):", missing)
    gone = sorted(s.site for s in book.by_number.values()
                  if s.web_bookable and s.type in cfg.allowed_types and s.site not in cfg.excluded_sites
                  and s.site not in ctx.eligible)
    if gone:
        print("  ! In sites.csv but not offered online now:", gone)
    nights = sorted({d for s in ctx.eligible.values() for d in s.nights})
    print("\nFree qualifying sites per night (compare with the ReserveOhio map for a few dates):")
    for d in nights:
        free = [n for n in sorted(ctx.eligible) if ctx.free(n, d)]
        tag = "" if d <= snap.last_bookable_arrival else "  (past window edge: only reachable by an earlier arrival)"
        print(f"  {d:%a %b %d}: {len(free):3d}  {' '.join(map(str, free[:30]))}{' …' if len(free) > 30 else ''}{tag}")
    print("\nCompared with ReserveOhio's own search (all sites, before your exclusions):")
    client, bad = ReserveOhioClient(), 0
    last = min(snap.last_bookable_arrival, cfg.last_arrival)
    for back, n in ((0, cfg.min_nights), (0, cfg.max_nights), (1, cfg.min_nights), (3, cfg.min_nights), (7, cfg.min_nights)):
        arrival = last - dt.timedelta(days=back)
        if arrival < first:
            continue
        ours, theirs = count_open(snap, arrival, n), client.search_counts(cfg.park_id, cfg.facility_id, arrival, n)
        for t in sorted(set(ours) | set(theirs)):
            same = ours.get(t, 0) == theirs.get(t, 0)
            bad += not same
            print(f"  {'OK  ' if same else 'DIFF'} {arrival:%a %b %d}, {n} nights, {t}: "
                  f"monitor {ours.get(t, 0)}, ReserveOhio {theirs.get(t, 0)}")
        time.sleep(1)
    print("All match." if not bad else f"{bad} difference(s). Run again: someone may have just booked. "
          "If it repeats, see TROUBLESHOOTING.md.")
    if site is not None:
        s = next((x for x in snap.sites.values() if x.number == site), None)
        if not s:
            print(f"\nSite {site} not found.")
        else:
            print(f"\nSite {site}: {s.type_name}, web bookable: {s.web_bookable}")
            for d, n in sorted(s.nights.items()):
                print(f"  {d:%a %b %d}: {'FREE' if n.free else 'taken'}  (min stay {n.min_stay})")
    return 0


def cmd_build_sites(paths: Paths) -> int:
    from .releases import EASTERN
    from .reserveohio import ReserveOhioClient
    from .sites import build_site_rows, write_sites
    cfg = load_config(paths.config)
    today = dt.datetime.now(EASTERN).date()
    snap = ReserveOhioClient().snapshot(cfg.facility_id, today + dt.timedelta(days=1), today + dt.timedelta(days=7))
    rows = build_site_rows(snap)
    write_sites(rows, paths.sites)
    print(f"Wrote {len(rows)} sites to {paths.sites}. Review the 'notes' column for anything flagged.")
    return 0


def cmd_test_discord(paths: Paths) -> int:
    cfg = load_config(paths.config)
    try:
        n = DiscordNotifier.from_env()
        n.send([Message("👋 Test from your Mohican Campsite Monitor",
                        ["If you can read this, Discord alerts are set up correctly.",
                         f"Watching {cfg.campground_name} for {cfg.earliest_arrival:%b %d} – "
                         f"{cfg.latest_departure:%b %d, %Y}."], cfg.booking_url)])
    except NotifyError as e:
        print(f"FAILED: {e}")
        return 1
    print("Sent. Check your Discord channel.")
    return 0


def cmd_watchdog(paths: Paths, send: bool) -> int:
    """Runs on GitHub's servers: warn if the PC doing the checks has gone quiet."""
    from .state import State
    from .watchdog import offline_alert
    cfg = load_config(paths.config)
    state = State.load(paths.state)
    alert = offline_alert(cfg, state, dt.datetime.now(dt.timezone.utc))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"alert_key={alert.key if alert else ''}\n")
    if alert is None:
        print(f"OK: last successful check {state.last_success or 'never'}.")
        return 0
    print(f"OFFLINE ({alert.key}): {alert.message.title}")
    print(alert.message.text())
    if send:
        n = _notifier(cfg.discord_enabled, False)
        if not getattr(n, "delivers", True):
            print("Not sent: Discord isn't set up (DISCORD_WEBHOOK_URL missing).")
            return 1
        try:
            n.send([alert.message])
        except NotifyError as e:
            print(f"FAILED: {e}")
            return 1
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="camp_monitor", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["check", "release-watch", "validate", "build-sites", "test-discord", "watchdog"])
    p.add_argument("--force", action="store_true", help="check even if not due yet")
    p.add_argument("--timer", action="store_true", help="started by the PC's timer (never pauses for a release watch)")
    p.add_argument("--dry-run", action="store_true", help="print messages instead of sending")
    p.add_argument("--send", action="store_true", help="(watchdog) post the offline warning to Discord")
    p.add_argument("--site", type=int, help="(validate) show night-by-night detail for one site")
    p.add_argument("--wait-only", action="store_true",
                   help="(release-watch) only decide/wait; writes watch=true|false for GitHub Actions")
    p.add_argument("--no-wait", action="store_true", help="(release-watch) start polling immediately")
    p.add_argument("--root", default=".", help="project folder")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    paths = Paths(Path(a.root))
    try:
        if a.command == "check":
            cfg = load_config(paths.config)
            return run_check(paths, _notifier(cfg.discord_enabled, a.dry_run), force=a.force, timer=a.timer)
        if a.command == "release-watch":
            cfg = load_config(paths.config)
            if a.wait_only:
                watch = wait_for_release_watch(paths)
                out = os.environ.get("GITHUB_OUTPUT")
                if out:
                    with open(out, "a", encoding="utf-8") as f:
                        f.write(f"watch={'true' if watch else 'false'}\n")
                print(f"watch={'true' if watch else 'false'}")
                return 0
            return run_release_watch(paths, _notifier(cfg.discord_enabled, a.dry_run), skip_wait=a.no_wait)
        if a.command == "validate":
            return cmd_validate(paths, a.site)
        if a.command == "build-sites":
            return cmd_build_sites(paths)
        if a.command == "test-discord":
            return cmd_test_discord(paths)
        if a.command == "watchdog":
            return cmd_watchdog(paths, a.send)
    except ConfigError as e:
        logging.error("SETTINGS PROBLEM: %s", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
