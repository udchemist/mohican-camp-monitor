# Troubleshooting

To find out what happened, first look at the **Actions** tab. Click the run with the red ❌, then the step with the red ❌. The messages are written in plain English.

---

## Availability checks fail

**Symptoms:**
- A Discord message says "⚠️ Monitor can't read ReserveOhio", or
- the dashboard shows "Last N check(s) failed".

**What's normal:**
- An occasional failure is fine. ReserveOhio or the network has hiccups.
- The monitor retries automatically and only alerts you after **3 failures in a row**.
- It posts "✅ Monitor is working again" when things recover.

**If failures continue for several hours:**

1. Check whether <https://www.reserveohio.com> itself is down or under maintenance. If it is, just wait.
2. Run **Actions → Check availability → Run workflow → validate**.
   - If it prints site counts, the connection works again.
   - If it shows "not in the expected format" or an HTTP 404, ReserveOhio has changed its website. See the next section.

## Checks stay "Queued" / the runner is offline

This is also what a **"Campsite monitor is offline"** message in Discord means.

The checks run on your PC (see SETUP.md Step 3b). If runs on the **Actions** tab
sit at *Queued*, or **Settings → Actions → Runners** shows your runner as
*Offline*:

1. Make sure the PC is on, awake, and you're signed in.
2. Start the runner: press Win+R, type `shell:startup`, press Enter, and
   double-click `mohican-runner.vbs`. Nothing visible appears; refresh the
   Runners page after a few seconds.
3. Still offline? Run `tools\windows\setup-pc.ps1` again (SETUP.md Step 3b, part C)
   and read what it says.
4. Queued runs start by themselves once it's back. Runs queued for more than
   24 hours are dropped by GitHub, which is harmless.

## Checks fail on the PC ("Set up Python" or "bash" errors)

- **Python not found:** install Python 3.12+ from <https://www.python.org/downloads/>
  with **Add python.exe to PATH** ticked, restart the PC, and run the check again.
- **`bash` errors, or a message mentioning WSL:** the PC has Windows Subsystem
  for Linux, and its `bash` is being used instead of Git's. Install Git for
  Windows (accept the defaults). Then open **Settings → System → About →
  Advanced system settings → Environment Variables**. Under **System
  variables**, select **Path**, click **Edit**, and use **Move Up** to put
  `C:\Program Files\Git\bin` above `C:\Windows\System32` (this needs an
  administrator account). Restart the PC.

## "ReserveOhio returned HTTP 403"

ReserveOhio refused the request. If this appears in a run that says
`ubuntu-latest`, the check ran on GitHub's servers by mistake — make sure the
workflow says `runs-on: [self-hosted, mohican-home]`. If it happens on your PC,
ReserveOhio may be blocking your home connection too: pause the monitor
(SETUP.md, "Pausing it") and check again in a day. Don't try to get around it.

## ReserveOhio changes its website

**Symptoms:**
- "ReserveOhio's data was not in the expected format", or
- "⚠️ ReserveOhio data looks different", or
- HTTP 404 errors.

**What the monitor does:**
- If the data looks wrong (for example, far fewer sites than expected), it **stops sending availability alerts**. It never sends possibly-false alerts.
- It warns you once every 6 hours.

**What you can do:**

1. Check the [camply issue tracker](https://github.com/juftin/camply/issues). That project reads ReserveOhio the same way, and its users usually report changes quickly. A fix there tells you what changed.
2. The technical details are in `src/camp_monitor/reserveohio.py`:
   - the address `ohiordr.usedirect.com/ohiordr/rdr/search/grid`
   - the field names (`Facility`, `Units`, `Slices`, `IsFree`)

   A person comfortable with Python can usually update them in under an hour. The automated tests show whether everything else still works.
3. If ReserveOhio's internal campground number changed, update `facility_id` / `park_id` in `config.yaml`.
   - Find the new number by opening the Mohican campground on reserveohio.com. The page address ends in `#!park/PARK/FACILITY`.

## "Monitor disagrees with ReserveOhio"

The monitor's count of open sites differed from ReserveOhio's own search three checks in a row, so it may be missing sites or listing taken ones.

1. Look on ReserveOhio directly until this is resolved.
2. Go to **Actions → Check availability → Run workflow** and choose **validate (compare with the website)**. The end of the log lists each comparison as OK or DIFF.
3. If DIFF lines keep appearing, ReserveOhio has probably changed how it presents its data and the program needs an update.

## GitHub Actions does not run on schedule

- **Checks are more than about 20 minutes apart.** The PC starts them, not GitHub (whose timer can be 4–7 hours late and is only a backup). Check that the PC is plugged in and signed in, then open `timer.log` in the `actions-runner` folder: it should gain a "started" line every 10 minutes. If it says "failed", run `gh auth status` in PowerShell and sign in again with `gh auth login` if needed. If there are no new lines, run `setup-pc.ps1` again.
- **No runs at all for a day or more:**
  - Go to **Actions** and check that the workflows aren't **disabled**. If one is, click it, then **Enable workflow**.
  - GitHub turns off schedules in repositories with no activity for 60 days. The monitor re-enables itself on every run, but if it was off long enough to stop completely, re-enable it by hand.
- **"Workflow permissions" errors** (`Permission denied`, `403`): redo [SETUP Step 2](SETUP.md#step-2--repository-settings).
- **Release-morning watch didn't run:**
  - It only does real work on mornings when an arrival date in your range opens. On other days it exits in seconds, which is correct.
  - On release days, look for a run that lasted about an hour.
  - If the watch didn't start, the regular checks still run every 10 minutes. Look for a "release" line at 6:45 AM in `timer.log`.

## Discord notifications stop working

1. Run **Actions → Check availability → Run workflow → send a Discord test message**.
2. If it says the webhook was rejected (HTTP 401/403/404), the webhook was deleted or the channel changed.
   - Create a new webhook ([SETUP Step 4](SETUP.md#step-4--create-the-discord-webhook-and-store-it-safely)).
   - Then go to **Settings → Secrets and variables → Actions**. Next to `DISCORD_WEBHOOK_URL`, click the **pencil (edit)** icon, paste the new address in the **Value** box, and click **Update secret**.
3. If it says the address is "missing", the secret name is misspelled. It must be exactly `DISCORD_WEBHOOK_URL`.
4. Check that `discord: enabled: true` is set in `config.yaml`.
5. If the test works but you get no alerts, there may simply be nothing new.
   - The monitor never repeats unchanged availability.
   - The dashboard shows everything currently available.

Messages that failed to send are kept and sent on the next successful check.

## Credentials expire

The monitor **does not use any ReserveOhio login, password or payment details**. Availability is public. The only secret is the Discord webhook (see above).

If GitHub ever asks you to sign in again, that's your GitHub account, not the monitor.

## The dashboard is not updating

1. Look at **Last successful check** at the top of the dashboard.
   - If it's recent, your browser may be showing an old copy. Refresh the page, or on your phone close and reopen the tab.
2. **Settings → Pages:** the source must be **GitHub Actions**.
3. **Actions → Check availability:** open the latest run that did a real check (not "Not due yet").
   - A failed **Publish dashboard** step usually means Pages isn't set up (Step 3).
   - It can also mean the `github-pages` environment only allows the `main` branch. Check **Settings → Environments → github-pages**.
4. The page only updates when a real check runs, about every 10 minutes.

## Campground map or site types change

**Symptoms:**
- The **validate** run warns "Not in sites.csv", or
- the expected site count changes.

**What to do:**

1. If you have a helper with Python, run `python -m camp_monitor build-sites`. It rebuilds `data/sites.csv` from ReserveOhio's current list, including types and map pins.
   - Without Python, ask whoever helps you with the project to do this.
   - Alternatively, edit `data/sites.csv` by hand on GitHub. Each line is one site: number, type, area, map position, and notes.
2. Compare with the newest official map:
   - Go to <https://ohiodnr.gov> and search "Mohican campground map".
   - If loops were renumbered, update the area ranges described in `docs/SITE-MAP-ANALYSIS.md` (they live in `src/camp_monitor/sites.py`, the `AREAS` list).
3. Update `excluded_sites` in `config.yaml` if the numbers of the road-side sites changed.

## "Settings problem" / red ❌ on Tests after editing config.yaml or booked.yaml

The message names the setting and explains what's wrong. Common causes:
- a missing space after `:`
- a date not written as `2027-06-18`
- a tab character instead of spaces
- deleting the `reservations:` line in `booked.yaml` (keep `reservations: []` when empty)

## Something else

Download the latest check's details:
1. Switch the branch selector to **monitor-state**.
2. Open `state.json` (history) and `latest_snapshot.json` (raw availability).

These two files show exactly what the monitor saw.
