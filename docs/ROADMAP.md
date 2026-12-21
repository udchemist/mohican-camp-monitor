# Roadmap

## Done (version 1)

- Availability monitor for Mohican Campground, covering electric and full-hookup sites, with your exclusions.
- Every arrival/departure combination checked; the preferred June 18–27 stay is ranked first.
- Continuous stays that need a campsite change.
- Group search, ranked by number of sites, then length of stay, then closeness. Partial groups are included, and booked sites anchor the search.
- Discord alerts with throttling and memory of what was already sent; history of each opportunity.
- Dashboard on GitHub Pages.
- Release calendar, an evening-before reminder, and a close watch on release mornings that records the actual release time.
- Plain-English setup and troubleshooting guides.
- 71 automated tests, including real ReserveOhio data captured on 2026-12-20.

## Next (small, worth doing)

1. **Confirm the release time.** After the first few release mornings, read the "Observed window openings" table on the dashboard. If the window opens at a time other than ~7:00 AM, adjust `release_watch.start` / `end` in `config.yaml`.
2. **Answers from ReserveOhio.** Call (866) 644-6727 and ask these questions, then record the answers in `docs/PHASE1-RESEARCH-AND-PLAN.md` §2.3:
   - Can one account hold reservations for several sites on the same dates?
   - Is there a limit on how many sites one account can hold?
   - Can one person book sites for the other families in the group?
   - What is the "pass" that ReserveOhio's website says is required to reserve a campsite?
   - Exactly what time do new dates open each day?
3. **Price on alerts.** The availability data has no prices. Showing nightly rates would take one extra request per site type. This is low priority, since the price appears on ReserveOhio when you book.
4. **More precise booking links.** Today's link opens the Mohican Campground page; you then pick the site and dates. A link that opens a specific site with the dates pre-filled would need ReserveOhio's page format checked in more detail.

## Later (optional)

- **SMS or email alerts.** Add a new notifier class in `src/camp_monitor/notify.py`, for example using Twilio or email. Nothing else needs to change.
- **More exact release-morning timing.** A free external timer (such as cron-job.org) could start the release watch at an exact minute through GitHub's API. That would need a GitHub token stored on that service, so only do it if GitHub's built-in timer proves unreliable.
- **Booking-preparation checklist page.** One click from an alert would show a step-by-step card for each site still needed in the group: site, dates, nights, link, and which family or account is booking it. You would still book on ReserveOhio yourself.
- **Other parks.** Changing `park_id` / `facility_id` and rebuilding `data/sites.csv` would point the monitor at another Ohio state park. The area definitions (A–H) are specific to Mohican.

## Deliberately not planned

- **Automatic booking or payment.** It would need your ReserveOhio passwords stored online and might run into a CAPTCHA, which we won't bypass. Ohio's rules (OAC 1501:46-9-03.1) also allow the state to suspend accounts that use multiple profiles to get around limits. Revisit only after the ReserveOhio questions above are answered, and even then, never without your explicit approval for each reservation.
