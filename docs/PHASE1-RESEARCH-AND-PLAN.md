# Mohican Campsite Monitor — Phase 1 Research & Technical Plan

*Prepared 2026-12-20. Status: **approved** — implemented in this repository.*

Labels used throughout:
- **[VERIFIED]** — I checked it directly (live data from the reservation system, or an official document).
- **[SOURCE]** — stated by a source I read, but not independently confirmed.
- **[ASSUMPTION]** — my best judgment; will be validated during build.
- **[UNRESOLVED]** — needs your input or a phone call to ReserveOhio.

---

## 1. Summary of research

### 1.1 The two GitHub projects you found — not suitable

| | bri-bri/yosemite-camping | webrender/campsite-checker |
|---|---|---|
| Target | recreation.gov (Yosemite) | recreation.gov |
| Last commit | Sep 2017 | Feb 2018 |
| Language | Python 2 (won't run on modern Python) | Python 2 + Selenium 3 (removed APIs) |
| Method | Scrapes legacy HTML search pages | Drives a Firefox browser; logs in and auto-books |
| License | **None** (code can't legally be reused) | **None** |
| Works today? | Almost certainly not | Almost certainly not |

Neither targets ReserveOhio, both are abandoned, and neither has a license, so their code can't be copied. The one useful idea, a config-driven list of targets polled on a timer, is generic.

### 1.2 A much better starting point exists: `camply`

[juftin/camply](https://github.com/juftin/camply) is an actively maintained campsite finder. Its v1.0.0 release came out 21 Nov 2026, and it is **MIT-licensed**, so its code can be reused. It has an `OhioStateParks` provider that reads ReserveOhio through the booking vendor's (UseDirect / Tyler Technologies) JSON data service.

**I tested that data service live today [VERIFIED]:**
- `https://ohiordr.usedirect.com/ohiordr/rdr/...` answers **without login, without CAPTCHA, and returns clean JSON**. The facility record even reports `IsCaptcha: false`.
- **Mohican Campground = Facility 515** (Place 106). One request returned every site's night-by-night status for June 11 – July 1, 2027, in about 0.5 MB.
- Facility 516, "Mohican Campground 2", contains only **non-electric sites B-1 … B-23**, so it's excluded entirely. Mohican-Memorial State Forest is **not** in ReserveOhio at all; it moved to a separate system.

### 1.3 Recommendation: build a small new tool, borrowing camply's approach

- **Why not use camply as-is:** camply answers "is site X free for this whole stay?" You need per-night data to stitch together split stays, rank groups by proximity, and track history. Wrapping camply would mean fighting its abstractions.
- **Why not start from scratch blind:** camply has already worked out the endpoints and request format. I'll write a ~150-line ReserveOhio client modeled on it, with MIT attribution.
- **Advantages:** small, focused, testable, and no heavy dependencies. Only one web request per check is needed.
- **Disadvantages:** if ReserveOhio's vendor changes the data service, we fix it ourselves. camply users would hit the same break, so its issue tracker is an early-warning source.

---

## 2. ReserveOhio findings

### 2.1 Site inventory at Mohican Campground (Facility 515) [VERIFIED from live data + official map]

| Type (ReserveOhio) | Count | Site numbers |
|---|---|---|
| Campsite Electric | 98 | 1–26, 65–104, 106, 108, 110–131, 146–153 |
| Campsite Full Hookup | 48 | 27–44, 46, 48–55, 57–64, 133–145 |
| Tent Only | 10 | T-1 … T-10 *(excluded)* |
| Sherman Cabin | 2 | *(excluded)* |

- The official map's legend matches this: diamonds = full-service, 27–64 and 133–145; open rectangles = electric.
- Site numbers are stable and identifiable. Each site also has a fixed internal ID (`UnitId`) that the monitor will key on.
- **Eligible after your exclusions: 119 sites** (146 electric + full hookup, minus 21 odd sites 1–41, minus 6 odd sites 49–59 that are web-bookable).

**Discrepancies flagged [UNRESOLVED, low impact]** *(corrected after a closer look during the build)*:
- Sites **45, 47, 56** (full hookup) and **105, 132** (electric) exist in ReserveOhio but are marked **not web-bookable** (phone-only or held). 45 and 47 are excluded anyway. The monitor only reports web-bookable sites.
- There are no sites **107** or **109** in ReserveOhio; the numbering skips them.

### 2.2 How availability is presented [VERIFIED]

Each site returns a per-night "slice" with `IsFree`, `IsBlocked`, `ReservationId`, and `MinStay`. This gives exactly what's needed for night-by-night split-stay logic. Notes:
- Many June nights show `MinStay: 2` (2-night minimum on those nights), while the facility-level rules say min 1 / **max 14 nights**. The monitor will respect MinStay.
- **Each site has GPS coordinates** (latitude/longitude) and map-image coordinates in the data. For example, sites 20↔22 are **18 m** apart and 22↔24 are **20 m** apart, while 1↔153 are 838 m apart. This lets us compute real distances instead of eyeballing the PDF (see §6).

### 2.3 Login, accounts, and limits

| Question | Finding |
|---|---|
| Login needed to *check* availability? | **No** [VERIFIED] |
| Login needed to *reserve*? | **Yes** [VERIFIED — ReserveOhio login page] |
| CAPTCHA / bot protection on availability data? | None observed [VERIFIED]. The website's HTML contains a hidden CAPTCHA field that may activate during checkout [VERIFIED, behavior unknown]. |
| Max stay | **14 nights in any 30-day period** [VERIFIED — Ohio Admin. Code 1501:46-9-03.1, campground rules sheet, and the live data's `MaximumStay: 14`] |
| Multiple accounts | **OAC 1501:46-9-03.1 prohibits creating multiple profiles or altering reservation info to get around the 14-night limit.** Violators can have accounts restricted or suspended. [VERIFIED] |
| Can one account book several sites? | **Apparently yes.** ReserveOhio phone agent (Dec 21, 2026): she does not see a site limit per account. [VERBAL — not in writing; the 14-nights-per-30-days rule and the no-subleasing rule still apply] |
| Subleasing / transferring a site | Prohibited (OAC 1501:46-9-08) [VERIFIED]. |
| Booking for other families | **Allowed.** ReserveOhio phone agent (Dec 21, 2026): you can book sites for other people; at checkout, change the **occupant name** on each reservation to the person actually staying there. [VERBAL] |
| Occupancy | 6 people, 2 vehicles per site [VERIFIED] |
| "You must have a pass to reserve a campsite" | A pop-up on ReserveOhio says this [VERIFIED text]. **Not needed in practice:** a campsite was booked on the website on Dec 21, 2026 without any pass. [VERIFIED by booking] |

**Recommendation:** before Phase 6 (reservation help), call ReserveOhio at **(866) 644-6727** and ask:
1. Can one account hold reservations for several campsites on the same dates?
2. Is there a per-account limit on sites or simultaneous reservations?
3. Can I book sites for other families in my group, or must each be booked by someone staying there?
4. What is the "pass" required to reserve a campsite?
5. Exactly what time do new dates open each day?

**Answers so far (phone, Dec 21, 2026):** (1)–(2) no per-account site limit that the agent could see; (5) 7:00 AM Eastern. (3) yes — set the occupant name at checkout to whoever is staying. (4) no pass was needed — a site was booked online on Dec 21, 2026 without one. All five questions are answered.

### 2.4 Policy on automated access

I found **no published terms of use** forbidding reading availability. The only enforcement language I found targets abusing reservations, not looking. The approach below is deliberately polite:
- **One request per check** (the whole stay window for all sites in one call). That's less traffic than one person clicking around the website.
- No login, no cart, no CAPTCHA interaction.

Automated *booking* is different. It would require storing your passwords, driving the checkout flow, and possibly meeting the hidden CAPTCHA. See §9.

---

## 3. Reservation release timing

| Item | Finding |
|---|---|
| Booking window | **6 months ahead, to the calendar day, based on ARRIVAL date** [VERIFIED live: today 2026-12-20, the system's last bookable arrival = 2027-06-20] |
| Time zone | Eastern [VERIFIED — the system reports "Eastern Standard Time"] |
| Release time of day | **7:00 AM ET** [SOURCE — several third-party guides; **confirmed by ReserveOhio by phone, Dec 21, 2026**]. The monitor will **measure the real time** by logging exactly when the window advances each morning. |
| All sites released simultaneously? | **[ASSUMPTION: yes]** — the window is set facility-wide (one `FutureBookingEnds` date for all units). |
| Up to 14 consecutive nights | **Yes** [VERIFIED] |

> **Correction, Dec 30, 2026.** Two statements in this plan were wrong: one request does *not* cover June 11 – July 31 (answers stop after 21 nights), and nights past the window edge that nobody has reserved are left out of the data, not marked free. The first version read those as taken and missed open sites from Dec 21 to Dec 30. See [HOW-IT-WORKS](HOW-IT-WORKS.md).

### ⚠️ Critical finding: stays extend past the window

The live data shows **existing reservations running past the window edge**: 877 booked nights after June 20, out to July 1. So the window limits the **arrival** date only; once your arrival is bookable, you can book up to 14 nights.

**What this means for you:**
1. **June 18 – 27 becomes bookable on December 18**, as one 9-night reservation, at the release time.
2. **Competition comes from earlier arrivals.** Someone arriving June 13 can book June 13–27 on **December 13**, five days before your June 18 date opens. Popular sites for late June can be gone before "your" day.
3. **For the 2027 season, the June 18 arrival date opened on Dec 18 (two days ago).** Today the data shows **zero** electric/full-hookup sites free on the night of June 18, 2027. For 2027 the monitor would therefore be:
   - **cancellation-hunting** for June dates (already released), plus
   - catching **new releases for arrivals June 21 – July 24, 2027**, which open daily from **Dec 21, 2026 through Jan 24, 2027**.
4. **For 2028**, the June 18 arrival opens **Dec 18, 2027**. Earlier arrivals in your range (June 11) open Dec 11, 2027.

**Strategic option to consider:** you could grab the preferred sites before competitors by booking an earlier arrival (e.g., June 13–27) on its release day, then trimming the start dates. That costs change/cancellation fees and has policy considerations, so the monitor won't do this. But it will show the release calendar so you can decide.

### GitHub Actions and the release moment

- GitHub's scheduled runs are **best-effort**. Delays of 5–30+ minutes are common, especially near the top of the hour, and runs are occasionally skipped. **A cron set for 7:00 will not reliably run at 7:00.** [VERIFIED — GitHub documents that scheduled runs can be delayed under load]
- **Workaround that works well:** on release mornings, schedule a "release-watch" run at about **6:15 AM ET**. Even if it starts late, it will almost certainly be running by 7:00. Once running, it **waits inside the job** and checks about every 60 seconds from 6:55 to 7:30, then posts to Discord the moment the window opens. A single GitHub job can run up to 6 hours, so this is reliable.
- **Honest limit:** on release mornings, sites sell out in seconds to minutes. The bot can tell you the window opened and what's still free, but **a human on the website at 6:59 will beat any notification**. The monitor's real value is (a) cancellations, which happen constantly and unpredictably, (b) the release calendar, and (c) tracking group progress.
- **More precise alternative:** a free external timer such as cron-job.org can trigger the GitHub workflow at an exact time. That requires a GitHub access token stored on a third-party site. **Not recommended at first.**
- Repos with no activity for 60 days have scheduled runs disabled by GitHub. Committing state each run prevents this.

---

## 4. Campground map analysis

**The official map PDF is current** [VERIFIED]. Its campground rules sheet matches today's ReserveOhio data on site types, the 14-night rule, and the reservation website and phone. Only the discrepancies in §2.1 differ.

**Areas identified from the map:**

| Area (my label) | Sites | Type | Notes |
|---|---|---|---|
| A – Entrance row | 1–26 | Electric | Along the entrance road; odd 1–23 are pull-through (your exclusions) |
| B – Full-service east | 27–44 | Full hookup | Odd 27–41 pull-through north of the road (excluded); 28–44 evens and 42, 43 south side |
| C – Full-service west | 45–64 | Full hookup | Odd 45–59 pull-through (excluded); evens 46–64 plus 61, 63 |
| D – River loop | 65–131 | Electric | Large loop along the Clear Fork river; outer riverside row 65–89, inner rows 87–131 |
| E – West cul-de-sac | 133–153 | 133–145 full hookup, 146–153 electric | Small area at the west end |

**How proximity will be computed:**
- **Primary: straight-line distance between each site's GPS pin from ReserveOhio** [VERIFIED data exists for every site]. These pins were placed by park staff on a map, so exact accuracy is **[ASSUMPTION: ±10–20 m]**.
- **Adjacent** = next site number in the same row on the map **and** pin distance ≤ ~30 m. Example: 20–22–24 are 18–20 m apart. Each pair gets a confidence level: *high* when both map and GPS agree, *medium* when only one supports it.
- **Same area** = same area A–E above.
- **Walking distance** = different areas, with the pin distance shown (e.g., "C ↔ E: ~150 m").
- Roads and the river aren't modeled. Straight-line distance can understate walking distance; this is shown as a caveat.
- The reference dataset (site, type, area, GPS, map x/y, neighbors, confidence) is stored as an editable `sites.csv` file. I'll generate it from live data and check it against the map by hand. Every site whose map location and GPS pin disagree gets flagged.

---

## 5. Recommended architecture

```
           GitHub Actions (scheduler)
                    │  every 30 min  +  release-morning watch
                    ▼
 ┌──────────────────────────────────────────────────────────┐
 │ 1. fetch      ReserveOhio JSON (1 request) ─► raw snapshot │
 │ 2. filter     types, exclusions, date rules (config.yaml)  │
 │ 3. analyze    single-site stays · split stays · groups     │
 │ 4. rank       sites ► nights ► proximity; June 18–27 first │
 │ 5. diff       vs. last run ► new / gone / back again       │
 │ 6. notify     Discord (pluggable: SMS/email later)         │
 │ 7. persist    state + history JSON committed to repo       │
 │ 8. report     static HTML dashboard ► GitHub Pages         │
 └──────────────────────────────────────────────────────────┘
```

Each step is a separate module with its own tests. A bad fetch never wipes state: the run fails loudly and the previous state is kept.

## 6. Language and libraries

- **Python 3.12**: the most readable choice, well-supported on GitHub Actions, and camply's language.
- `httpx` (web requests, with retries), `pydantic` + `PyYAML` (validated config file with friendly error messages), `jinja2` (HTML dashboard), and `pytest` (tests).
- No browser automation, no database server, no paid services.

## 7. Hosting and scheduling

- **GitHub Actions**: regular checks every 30 minutes (configurable), plus release-morning watch jobs that are generated automatically from your target dates.
- **GitHub Pages**: hosts the dashboard.
- **Cost:** free if the repository is **public**. A private repo gets 2,000 free Action minutes/month; checks every 30 minutes use about 1,500. That's tight, and private-repo Pages needs a paid plan. **[UNRESOLVED — see questions]**

## 8. How each feature works

**Availability:** one request covers June 11 – July 31 for all sites.
- Stays are evaluated per night. Every arrival/departure pair inside your bounds with 7–9 nights is checked.
- The rules are: arrival ≥ June 11, departure ≤ July 31, and no August checkouts.
- Ranking: exact June 18–27 first, then other stays by how far their dates are from that period.

**Split stays:** shortest-path search over nights, building a continuous chain of sites.
- Fewest moves is preferred, and a single site always wins when otherwise equal.
- Each segment respects MinStay. Output: "Site 20, Jun 18–22 → move → Site 24, Jun 22–27 (2 reservations, no gaps)."
- Gaps are never presented as continuous.

**Groups:** for each date range, find the sites free for *every* night, then pick the best 5, 4, 3, 2, or 1 by proximity.
- Ranking follows your order exactly: number of sites, then nights, then proximity.
- Partial groups are always reported, with "needs N more for 4 / M more for 5" and the most sites ever seen at once.

**History & state:** two small JSON files committed to a separate `state` branch, so they don't clutter your main files.
- Each opportunity has an ID: `site + arrival + departure` for individual stays, `sorted sites + arrival + departure` for groups, and the segment list for split stays.
- Each record holds first seen, last seen, disappeared at, reappeared at, and last notified.
- The same storage tracks reservations you mark as **prepared/booked**, so they aren't re-suggested.

**Discord:** one webhook, stored as a GitHub Secret.
- Messages are plain channel posts with **no @mentions** (mentions are explicitly disabled in the request).
- Throttle: at most one message per opportunity ID per hour. The message is sent again if it changes or reappears.
- Similar items are batched into one message per run to avoid spam.
- A `Notifier` interface means SMS or email can be added later without changing the rest.

**Booking links:** deep links to the Mohican campground page on ReserveOhio with dates pre-filled. **[ASSUMPTION]** The exact URL format still has to be verified; the fallback is the campground page plus clear "site #, dates" text to copy.

**Dashboard:** a single static page, regenerated each run.
- A "June 18–27" panel sits at the top, followed by tabs/sections for complete groups, partial groups, single sites, split stays, changes since the last run, and the release calendar.
- Color-coded badges distinguish these categories.

## 9. Reservation preparation — recommendation

**Recommend: "prepare and hand off", not automated checkout, at least for v1.**

The system would:
- Pick the best opportunity and show a **booking card**: site, type, dates, nights, price if available from the data, deep link, and for groups, which sites still remain to book.
- Let you mark each reservation "booked" (by editing a small file or through a GitHub button). It then tracks group progress and stops suggesting those sites.

**Why not automated checkout:**
- It needs your ReserveOhio passwords stored in GitHub.
- It may meet a CAPTCHA, which we will not bypass.
- The rules show the state actively polices account misuse, and using multiple accounts together is the specific thing OAC 1501:46-9-03.1 targets.
- An automated cart-hold that runs without you present gains little, because you must approve and pay anyway.

I'd revisit this only after you've called ReserveOhio (§2.3) and the monitor is proven.

## 10. Security, reliability, policy

- No passwords or payment data are stored anywhere in v1. The only secret is the Discord webhook URL, kept in GitHub Secrets.
- **Polite traffic:** one request per check.
  - Back-off: the next check is skipped after repeated errors, with exponential retry only for network blips.
  - On release mornings, checks are about once a minute for ~35 minutes. That's still lighter than one person refreshing.
- **Change detection:** if the data's shape changes, or the site count drops sharply (for example 146 → 20), the run is treated as **"ReserveOhio may have changed"**. You get one Discord alert, and **no false "available" alerts** are sent.
- No invented availability: every alert comes from the night data in the latest successful snapshot, with its timestamp.

## 11. Implementation phases (after approval)

| Milestone | Deliverable | Rough effort |
|---|---|---|
| M1 | Config file, ReserveOhio client, site reference data + map cross-check, saved test snapshots | 1 session |
| M2 | Stay finder, split-stay finder, group ranker — with full test suite on simulated data | 1–2 sessions |
| M3 | State/history, throttling, Discord notifier (tested with fake webhook) | 1 session |
| M4 | HTML dashboard + GitHub Actions workflows (regular + release-watch) | 1 session |
| M5 | Non-programmer setup guide, troubleshooting, annual-update guide, roadmap; dry-run with your real webhook | 1 session |
| M6 (later) | Reservation preparation cards + "booked" tracking | after M5 proves out |

What can and can't be verified:
- I *can* verify against live ReserveOhio data by reading it.
- I *can't* verify GitHub Actions or Discord end-to-end until you create the repo and webhook. The guide will walk you through a test run that confirms both.

## 12. Questions that materially affect implementation

1. **Target year.** Should the first deployment target **2027**? That means cancellation-hunting for June 2027 plus new releases daily Dec 21 – Jan 24. Or should it target **2028**? The year is a single config setting either way.
2. **Public or private GitHub repo?** Public is free with unlimited minutes and a free dashboard. The downside is that anyone with the link could see the availability data and which sites you've marked booked. No personal info would be stored. Private needs a less frequent schedule (e.g., hourly) or a paid plan for the dashboard.
3. **Reservation help.** Are you OK with v1 being "prepare and hand off" (booking cards, deep links, booked-site tracking, no stored passwords)? Automated cart/checkout would be deferred until after you've called ReserveOhio with the questions in §2.3.
4. ~~Project location~~ — **Decided:** `Desktop\mohican-camp-monitor`.

**Decisions (2026-12-20):** target year 2027; public GitHub repository; v1 reservation help = prepare-and-hand-off; project folder `Desktop\mohican-camp-monitor`. Plan approved.

---

### Sources
- [juftin/camply](https://github.com/juftin/camply) (MIT), including `camply/providers/usedirect/variations.py`
- [bri-bri/yosemite-camping](https://github.com/bri-bri/yosemite-camping), [webrender/campsite-checker](https://github.com/webrender/campsite-checker)
- ReserveOhio data service `ohiordr.usedirect.com/ohiordr/rdr/` (queried 2026-12-20)
- [Mohican campground map & rules (PDF)](https://dam.assets.ohio.gov/image/upload/ohiodnr.gov/documents/parks/parkmaps/mohicancampmap.pdf)
- [Ohio Admin. Code Chapter 1501:46-9 (Camping)](https://codes.ohio.gov/ohio-administrative-code/chapter-1501:46-9)
- [Ohio State Parks brochure](https://dam.assets.ohio.gov/image/upload/odnr/parks/Ohio-State-Parks-Brochure.pdf) (6-month window)
- [hiking-ohio.com booking guide](https://hiking-ohio.com/book-ohio-state-park-campsites/) (7 a.m. release, third-party)
- [Outdoor News](https://www.outdoornews.com/?p=362805) (state forests moved to a separate system)
- Note: both ODNR URLs you provided (reservation policy and Mohican campground page) now return **404 Not Found**. ODNR appears to have moved them.
