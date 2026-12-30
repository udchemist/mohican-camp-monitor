# Roadmap

## Done

**Version 1 (Dec 20, 2026)**

- Availability monitor for Mohican Campground, covering electric and full-hookup sites, with your exclusions.
- Every arrival/departure combination checked; the preferred June 18–27 stay is ranked first.
- Continuous stays that need a campsite change.
- Group search, ranked by number of sites, then length of stay, then closeness. Partial groups are included, and booked sites anchor the search.
- Discord alerts with throttling and memory of what was already sent; history of each opportunity.
- Dashboard on GitHub Pages.
- Release calendar, an evening-before reminder, and a close watch on release mornings that records the actual release time.
- Plain-English setup and troubleshooting guides.

**Since going live (Dec 21, 2026)**

- **Checks run on a home PC.** ReserveOhio blocks GitHub's servers (HTTP 403), so the checks run on a PC through GitHub's self-hosted runner; GitHub keeps the memory and dashboard. `tools/windows/setup-pc.ps1` makes the runner start at sign-in.
- **Offline warning.** A routine on GitHub's servers posts to Discord if there's been no successful check for 3 hours, then once a day; the next good check posts "back online".
- **Alerts wait for Discord.** Alerts found before Discord was set up are kept and sent once it works, instead of being counted as sent.
- **Manual "check now" always runs**, even during a release-morning watch.
- Setup guide rewritten so anyone can follow it (fork, PC setup, Discord).
- **Booking help in alerts:** every alert says how to book and names each site the way ReserveOhio lists it.
- **Backup watch:** a separate search for the backup stay (Jun 21 → Jul 4) near the sites already booked (112, 117), with its own 🛟 alerts and dashboard section.
- **The PC starts the checks (Dec 24).** GitHub's timer ran only every 4–7 hours and missed the Dec 22 and 23 release mornings. Windows Task Scheduler now starts a check every 10 minutes and the release watch at 6:45 AM Eastern, and keeps the PC awake while plugged in.
- **Missed-sites fix (Dec 30).** The monitor had been reading open nights past the booking cutoff as taken, and never saw dates after about July 1. Both are fixed, and every regular check is now compared with ReserveOhio's own search.
- 106 automated tests, including real ReserveOhio data captured on 2026-12-20.

## Next (small, worth doing)

1. ~~**Confirm the release time.**~~ **Done:** 7:00 AM Eastern, confirmed by ReserveOhio by phone, Dec 21, 2026. The dashboard's "Observed window openings" table keeps measuring it in case it changes.
2. ~~**Answers from ReserveOhio.**~~ **Done (Dec 21, 2026).** Call (866) 644-6727 and ask these questions, then record the answers in `docs/PHASE1-RESEARCH-AND-PLAN.md` §2.3:
   - ~~Can one account hold reservations for several sites on the same dates? Is there a limit?~~ The agent saw no per-account site limit (phone, Dec 21, 2026; verbal only).
   - ~~Can one person book sites for the other families in the group?~~ Yes — at checkout, change the occupant name to the person staying at that site (phone, Dec 21, 2026).
   - ~~What is the "pass" that ReserveOhio's website says is required to reserve a campsite?~~ Not needed: a site was booked online on Dec 21, 2026 without one.
   - ~~Exactly what time do new dates open each day?~~ 7:00 AM Eastern (confirmed Dec 21, 2026).
3. **Price on alerts.** The availability data has no prices. Showing nightly rates would take one extra request per site type. This is low priority, since the price appears on ReserveOhio when you book.
4. ~~**More precise booking links.**~~ **Checked Dec 21, 2026: not possible.** ReserveOhio's links only name the park and campground (`#!park/106/515`); it ignores and removes any dates or site in the link, and keeps your chosen dates in the browser instead. So alerts now spell out the booking steps and give each site's name exactly as ReserveOhio's Site List shows it (e.g. *Campsite Electric #020*).

## Later (optional)

- **SMS or email alerts.** Add a new notifier class in `src/camp_monitor/notify.py`, for example using Twilio or email. Nothing else needs to change.
- **A backup PC.** A second PC with the same runner label (`mohican-home`) would take over whenever the first is off. Both can be connected at once.
- **Booking-preparation checklist page.** One click from an alert would show a step-by-step card for each site still needed in the group: site, dates, nights, link, and which family or account is booking it. You would still book on ReserveOhio yourself.
- **Other parks.** Changing `park_id` / `facility_id` and rebuilding `data/sites.csv` would point the monitor at another Ohio state park. The area definitions (A–H) are specific to Mohican.

## Deliberately not planned

- **Automatic booking or payment.** It would need your ReserveOhio passwords stored online and might run into a CAPTCHA, which we won't bypass. Ohio's rules (OAC 1501:46-9-03.1) also allow the state to suspend accounts that use multiple profiles to get around limits. Revisit only after the ReserveOhio questions above are answered, and even then, never without your explicit approval for each reservation.
