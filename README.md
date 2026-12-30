# Mohican Campsite Monitor

Watches **Mohican State Park Campground** (Ohio) on ReserveOhio for electric and full-hookup campsites that fit your summer trip. It posts to your **Discord** channel when something opens up and keeps a **dashboard web page** up to date. Your own PC starts and runs the checks (ReserveOhio blocks GitHub's servers, and GitHub's timer runs hours late), while GitHub keeps the memory and the dashboard, so that PC needs to be on and awake.

It **never books anything by itself**. When it finds something, you book it on ReserveOhio yourself.

## What it does

- **Checks every 10 minutes while your PC is on and plugged in** (you can change this). Each check is a few polite requests to ReserveOhio's public availability data; no login is needed.
- **Watches closely on release mornings.** New arrival dates open 6 months ahead, at 7:00 AM Eastern. On those mornings it watches every minute from 6:50 to 7:30 AM. The evening before, it posts a reminder.
- **Finds every trip that fits:**
  - **Single-site stays:** 7–9 nights at one site, arriving June 11 or later and leaving by July 31.
  - **Continuous stays with a campsite change:** for example, site 20 for June 18–22, then site 24 for June 22–27. These have no gaps, and every move is clearly marked.
  - **Group options:** 5 sites (or at least 4) for the same dates, as close together as possible. Partial groups of 1–3 sites are also shown, so you can build a group over time.
- **Backup watch.** A separate search for one fixed stay (now: Jun 21 → Jul 4, near your sites 112 and 117). It lists every qualifying site free for that whole stay, nearest first, so the rest of the group can join. It has its own alerts (🛟) and dashboard section, and doesn't change the main search.
- **Puts your preferred stay first.** June 18–27 is highlighted everywhere.
- **Doesn't repeat itself.** Unchanged availability is never re-announced, and the same opportunity is announced at most once per hour.
- **Warns you if it stops.** The checks run on your PC; if there's been no successful check for 3 hours (PC off, asleep or signed out), a separate routine on GitHub's servers posts "Campsite monitor is offline" to Discord, then a reminder once a day until it's back.
- **Remembers history:** when each opportunity first appeared, disappeared, and came back.

## Where things are

| You want to… | Go to |
|---|---|
| Set it up the first time | [docs/SETUP.md](docs/SETUP.md) |
| Change dates, sites, frequency | [config.yaml](config.yaml) |
| Record a reservation you made | [booked.yaml](booked.yaml) |
| Fix a problem | [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) |
| Get ready for next summer | [docs/SETUP.md#every-year](docs/SETUP.md#every-year) |
| Understand the ranking and rules | [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) |
| See the campsite map analysis | [docs/SITE-MAP-ANALYSIS.md](docs/SITE-MAP-ANALYSIS.md) and [data/sites.csv](data/sites.csv) |
| See future plans | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Read the original research | [docs/PHASE1-RESEARCH-AND-PLAN.md](docs/PHASE1-RESEARCH-AND-PLAN.md) |

## Important limits (please read)

- **Release mornings are a race.** Sites can be gone within seconds of 7:00 AM. Be logged in to ReserveOhio before then and book directly. The monitor's biggest value is catching **cancellations**, which happen at random times.
- **GitHub's timer is not exact.** On Dec 21–24, 2026 it started checks only every 4–7 hours and missed the release mornings, so the PC now starts everything itself. GitHub's timer is only a backup.
- **Distances are approximate.** They're straight lines between ReserveOhio's own map pins, accurate to about ±10–20 m. Roads and the river aren't taken into account.
- **Data can be stale by the time you look.** Always confirm on ReserveOhio.

## Credits

Reading ReserveOhio's availability data is adapted from [camply](https://github.com/juftin/camply) (MIT License, © 2021 Justin Flannery).
