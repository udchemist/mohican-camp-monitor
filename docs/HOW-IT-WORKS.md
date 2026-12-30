# How it works

## Where availability comes from

ReserveOhio's website gets its availability from a public data service run by its vendor (UseDirect / Tyler Technologies). The monitor reads the same data, and **two or three requests return every Mohican site's night-by-night status** for your whole date range (ReserveOhio sends at most three weeks at a time).

Each regular check then asks ReserveOhio's own search how many sites are open for the newest arrival date and compares. If the two disagree three checks in a row, you get a Discord warning.

It does not:
- log in
- add anything to a cart
- solve CAPTCHAs
- make one request per site

Facts verified from live data (Dec 2026):

| Fact | Value |
|---|---|
| Mohican Campground facility | #515 (park #106) |
| Qualifying site types | "Campsite Electric" (100) and "Campsite Full Hookup" (51) |
| Phone-only sites (not offered online) | 45, 47, 56, 105, 132 — ignored |
| Booking window | Arrival dates up to 6 calendar months ahead |
| Stays past the window edge | Allowed — the window limits the **arrival** date only |
| Nights past the window edge that nobody has reserved | **Left out** of ReserveOhio's data. The monitor counts them as open (confirmed against ReserveOhio's search, Dec 28 and 30, 2026) |
| Maximum stay | 14 nights |
| Minimum stay | Usually 2 nights when the stay includes a Friday or Saturday night (read per night from the data) |

## Which trips qualify

- **Arrival** on or after `earliest_arrival` (June 11).
- **Departure** on or before `latest_departure` (July 31), so nothing checks out in August.
- **7 to 9 nights** (`min_nights` / `max_nights`).
- **Site type** must be in `allowed_types`, and the site must not be in `excluded_sites`.
- **The arrival date must already be bookable**, that is, on or before the window edge.
- **Every night must be free**, and the minimum-stay rule must be met.

Every possible arrival/departure combination is checked: 44 arrival dates × 3 lengths = **129 date ranges**.

## Ranking

**Individual stays and campsite-change stays:**
1. The preferred dates (June 18–27) come first.
2. Then other date ranges, by how many days they differ from the preferred dates. The count is the arrival difference plus the departure difference.
3. Then longer stays.
4. A single site is always preferred over a campsite change. A campsite-change plan is only shown when no single site covers those dates.

**Groups** (your ranking, used everywhere):
1. **Number of sites**, counted up to 5.
2. **Length of stay.**
3. **Closeness**, in tiers:
   1. *Adjacent*: every site links to the others through next-door neighbours.
   2. *Same area*: all in one loop or row.
   3. *Walking distance*: no two sites more than `walking_meters` apart (default 400 m).
   4. *Spread out*: farther apart than that.

   Within a tier, groups are ranked by the average distance between every pair of sites, then by the widest gap.
4. The preferred dates break any remaining ties.

Example: 5 spread-out sites for 7 nights rank above 4 adjacent sites for 9 nights, because the number of sites is compared first.

All sites in a group have **identical dates**. Groups never mix dates.

**"Adjacent"** requires both of these, judged from ReserveOhio's map pins:
- the site numbers differ by 1 or 2, in the same area
- the pins are within `adjacent_meters` (default 35 m)

Real neighbours at Mohican are typically 12–25 m apart.

**Picking the best group:**
- When 14 or fewer sites are free, every possible combination is compared.
- With more than 14, the monitor builds a group outward from each free site, adding the nearest sites each time, and keeps the best result.
- Sites you've already booked (in `booked.yaml`) are always kept in the group. The search looks for the rest near them.

## Campsite-change stays

The search picks:
1. the **fewest moves** (`max_moves`, default 1)
2. then the **shortest walk** between the sites you move between

Rules:
- Every part must be bookable on its own: its arrival must be inside the window, and it must meet the minimum stay.
- Parts must join exactly, with no gaps. A stay with a gap is never shown.

## Notifications

**What counts as the same opportunity:**

| Kind | Identified by |
|---|---|
| Single-site stay | site + arrival + departure |
| Campsite-change stay | dates + each site and its dates |
| Group | the date range |

**When something is announced:**
- **New**: never seen before.
- **Available again**: it disappeared and came back.
- **Group change**: the number of sites for a date range went up or down, or the best combination changed. Groups of 2 or more are announced as groups; a single site is already covered by the individual alert.
- **No longer available**: something you were alerted about is gone. This can be turned off with `notify_when_gone`.

**Limits:**
- The same opportunity is announced **at most once per hour** (`min_minutes_between_repeats`).
  - If it flickers back sooner, the alert is held and sent on a later check if it's still available.
  - Other sites are never held back.
- Unchanged availability is **never** re-announced.
- Each update lists up to `max_items_per_message` items (default 12). The dashboard shows everything.

## Backup watch

A second, separate search set under `backup_watch` in `config.yaml`: one fixed
stay (`arrival` → `departure`) and the sites you already hold (`near_sites`).

- It lists every qualifying site (same types and exclusions as the main search)
  that can be booked as **one reservation for the whole stay** right now.
- Sites are ranked: next to one of yours first, then by distance to the nearest
  one of yours. "Nearest to add" picks enough to reach `desired_sites`.
- Alerts (🛟 **Backup dates**) follow the same rules as everything else: new or
  back → announced, unchanged → never repeated, at most once an hour per site,
  and a "no longer available" note if one you were told about disappears.
- Its history is kept apart from the main search. Changing its dates simply
  starts a fresh list.
- It doesn't change the main search. A site free for the backup stay may also
  show up as a normal 7–9 night stay in the main alerts.
- To turn it off, set `enabled: false`.

## Offline warning

The checks run on your PC, so if the PC is off, asleep or signed out, they
simply stop. A separate routine, **Offline warning** (`watchdog.yml`), runs on
GitHub's own servers every hour. It never contacts ReserveOhio; it only reads
the monitor's saved memory.

- If there has been no successful check for `offline_alert_hours` (default 3),
  it posts **"Campsite monitor is offline"** to Discord, with the time of the
  last good check and any release morning coming up in the next two days.
- While it stays offline, you get **one reminder per day**, not one per hour.
  (Which warnings were already sent is remembered in GitHub's Actions cache.)
- The first successful check afterwards posts **"Campsite monitor is back online"**.
- Nothing is posted before the very first successful check, or if Discord isn't set up.

## History

`state.json` is saved on the `monitor-state` branch. For every opportunity it records:
- first seen
- last seen
- when it disappeared
- when it came back, and how many times
- when you were last notified

It also keeps the most recent 600 changes (shown on the dashboard), and the biggest group ever seen for each date range. Old entries are removed automatically after their dates pass, or 3 weeks after they disappear.

## Release mornings

Each arrival date opens 6 months earlier. The time is 7:00 AM Eastern (confirmed by ReserveOhio by phone, Dec 21, 2026). The monitor still **measures it**, in case it ever changes. The dashboard's "Observed window openings" table shows when the window moved.

On release days:
- GitHub starts the watch between about 5:15 and 6:35 AM Eastern.
- It waits until 6:50, then checks every 60 seconds until 7:30.
- Regular checks pause during the watch so the two don't overlap.

Because a booked arrival can extend up to 14 nights, sites for late June can be taken by people who arrive earlier, on *their* release day. The release calendar on the dashboard shows when each arrival opens.
