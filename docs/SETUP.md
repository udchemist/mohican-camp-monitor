# Setup guide (no programming needed)

> **Where this copy is up to** (udchemist/mohican-camp-monitor, Dec 21, 2026)
>
> - ✅ Steps 1, 2, 3 and 3b are done: the repository exists, the home PC starts and runs the checks.
> - ➡️ **Next: Step 4** (Discord webhook), then **Step 6** (send the test message).
>
> Setting up your own copy? Ignore this box and start at Step 1.

Set aside about an hour. You'll need:

- a **GitHub account** (free): <https://github.com/signup>
- a **Discord** server where you can add webhooks
- a **Windows PC** that can stay on, plugged in and signed in. It does the actual checking, because ReserveOhio blocks GitHub's own servers (see Step 3b).

Most steps happen in the browser. Words in **bold** are buttons or menu items you click.

---

## Step 1 — Get your own copy on GitHub

1. Sign in at <https://github.com>.
2. Open the project's page: <https://github.com/udchemist/mohican-camp-monitor>.
3. Click **Fork** (top right), then **Create fork**. Keep the name `mohican-camp-monitor`.
   - Your copy is public. That keeps it free, with a free dashboard. Nothing private is stored in it.
4. In your new copy, click the **Actions** tab, then **I understand my workflows, go ahead and enable them**.
   - GitHub turns off the automatic routines in new copies until you do this.

> No access to that page? Make an empty repository instead (**+** → **New repository**, name `mohican-camp-monitor`, **Public**), click **uploading an existing file**, and drag in everything from the project folder **except** `.venv`, `state` and `site`. Make sure the hidden `.github` folder is included — it holds the schedule.

## Step 2 — Repository settings

1. In your repository, click **Settings** (top menu; if you don't see it, it's under the **⋯** menu).
2. In the left menu, click **Actions → General**.
3. Find the setting about **fork pull request workflows from outside contributors** and choose **Require approval for all external contributors**. Click **Save**.
   - This matters: in Step 3b your own PC does the work, and this stops strangers' code from running on it.
4. Scroll to **Workflow permissions**, select **Read and write permissions**, and click **Save**.
   - This lets the monitor save its memory between checks.

## Step 3 — Turn on the dashboard web page

1. Still in **Settings**, click **Pages** in the left menu.
2. Under **Build and deployment → Source**, choose **GitHub Actions**.

Nothing else is needed here. The page appears after the first check (Step 6).

## Step 3b — Set up the PC that does the checking

ReserveOhio refuses requests from GitHub's servers (error 403). So GitHub keeps
the schedule, the memory and the dashboard, but the check itself runs on your
PC through GitHub's official **self-hosted runner** program. Your home internet
connection is what ReserveOhio sees.

**A. Install two free programs** (skip any you already have):

1. **Git for Windows**: <https://git-scm.com/download/win>. Accept all the default choices.
2. **Python** 3.12 or newer: <https://www.python.org/downloads/>. On the first screen, tick **Add python.exe to PATH**.
3. Restart the PC.

**B. Install GitHub's runner:**

1. In your repository, go to **Settings → Actions → Runners**, click **New self-hosted runner**, and choose **Windows** and **x64**.
2. Open **PowerShell**: click Start, type `PowerShell`, and open it (not as administrator). Don't change folders.
3. GitHub's page shows commands under **Download** and **Configure**. Copy and paste them into PowerShell **one at a time**, pressing Enter after each.
4. The last command asks some questions. Answer them like this:
   - **runner group:** press Enter
   - **name of runner:** type a name such as `home-pc`
   - **additional labels:** type `mohican-home` (exactly — the routines look for this label)
   - **work folder:** press Enter
   - **run as service:** type `N` (Step C starts it instead)
5. You don't need to run the `./run.cmd` command GitHub shows at the end.

**C. Make it run by itself:**

First install **GitHub CLI** from <https://cli.github.com>, then open PowerShell, type `gh auth login`, and follow the prompts to sign in with your browser. The PC uses this to start each check.

1. On your repository's main page, click **Code → Download ZIP**, and unzip it.
2. Open the unzipped folder, then `tools`, then `windows`.
3. Right-click **setup-pc.ps1** and choose **Run with PowerShell**.
   - If Windows asks whether to run it, choose **Open**, or type `R` (Run once) and press Enter.
4. It finishes with **All set**, or with a list of things to fix. It:
   - starts the runner hidden whenever you sign in to Windows (a file called `mohican-runner.vbs` in your Startup folder),
   - creates three tasks in Windows Task Scheduler: **Mohican monitor checks** (every 10 minutes), **Mohican monitor release watch** (6:45 AM Eastern), and **Mohican monitor keep awake** (only while plugged in; the screen still turns off),
   - checks that Git, Python and GitHub CLI are ready.

**D. Check it worked:** in **Settings → Actions → Runners**, your runner should show as **Idle**.

**Keeping it running:**

- The PC must be **on, plugged in and signed in** (locking the screen is fine). This matters most from about 6:15 to 7:30 AM Eastern on release mornings.
- On battery the PC sleeps normally and checks stop. Nothing can start a PC that is shut down.
- `timer.log` in the `actions-runner` folder lists every check the PC started.
- If the PC was off, checks simply wait until it's back on.

**To stop using a PC:** delete `mohican-runner.vbs` from its Startup folder (Win+R, type `shell:startup`, Enter), delete the three **Mohican monitor** tasks in Task Scheduler, and remove the runner under **Settings → Actions → Runners**.

**Safety:** never click **Approve and run** on a pull request from someone you don't know. It would run their code on your PC.

## Step 4 — Create the Discord webhook and store it safely

A *webhook* is a private web address that lets the monitor post into one Discord channel.

**In Discord** (desktop app or discord.com in a browser — not the phone app):

You need to own the server, or have the **Manage Webhooks** permission in it.
If you don't have a server yet, click the **+** at the bottom of the server list
on the left to make a private one just for alerts.

1. Hover over the channel you want alerts in, then click the **⚙️ gear** next to its name (**Edit Channel**).
2. In the left menu, click **Integrations**.
3. Next to **Webhooks**, click **Create Webhook**.
   - If the channel already has webhooks, the button says **View Webhooks** instead. Click it, then click **New Webhook**.
4. Click the new webhook to open it (Discord gives it a random name such as "Spidey Bot" or "Captain Hook").
   - Rename it to `Mohican Monitor` if you like.
   - Check that the **Channel** box shows the right channel.
5. Click **Copy Webhook URL**. It starts with `https://discord.com/api/webhooks/`.
   - Paste it exactly as copied. Don't add anything to the end (some guides say to add `/github` — that's for a different use and would break the alerts).
6. If Discord shows **Save Changes** at the bottom, click it.

> Treat this address like a password. Anyone who has it can post in your channel. Don't put it in any file, email or chat message.
> If it ever leaks, go back to the webhook, click **Delete Webhook**, make a new one, and update the GitHub secret (see "Discord notifications stop working" in TROUBLESHOOTING.md).

**In GitHub:**

1. In your repository, click **Settings** (top menu; if you don't see it, it's under the **⋯** menu).
2. In the left menu, click **Secrets and variables**, then **Actions**.
3. Make sure the **Secrets** tab is selected, then click **New repository secret**.
4. Fill it in:
   - **Name:** `DISCORD_WEBHOOK_URL` (exactly like this, all capitals, underscores)
   - **Secret:** paste the webhook address you copied
5. Click **Add secret**.

Afterwards GitHub only shows the secret's name, never the address itself. That's normal.

The monitor never @mentions anyone. It simply posts messages in that channel.

## Step 5 — Check your settings (target year and dates)

1. In your repository, click **config.yaml**, then the **✏️ pencil** icon to edit.
2. Check the `trip:` section. It's already set for 2027:

   ```yaml
   earliest_arrival: 2027-06-11
   latest_departure: 2027-07-31
   preferred_arrival: 2027-06-18
   preferred_departure: 2027-06-27
   min_nights: 7
   max_nights: 9
   ```

3. If you change anything, click **Commit changes**.

Tips for editing:
- Keep the spaces at the start of each line exactly as they are.
- Always put a space after a colon.
- Write dates as YEAR-MONTH-DAY.

If you make a mistake, the **Tests** workflow shows a red ❌ with a plain-English message saying what's wrong.

## Step 6 — Run the first check by hand

1. Click the **Actions** tab.
2. On the left, click **Check availability**.
3. Click **Run workflow**. In the **What to run** box, choose **send a Discord test message**, then click the green **Run workflow** button.
4. After about a minute, a green ✅ should appear, along with a test message in your Discord channel.
   - The run happens on your PC (Step 3b), so the PC must be on. If the run sits at *Queued*, see TROUBLESHOOTING.md.
   - A red ❌ saying the webhook address is "missing or invalid" means the secret name is misspelled or the address wasn't pasted fully.
5. Run it again, this time choosing **check now**. This does a real check and builds the dashboard.

If anything shows a red ❌, click it to read the message, then see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Step 7 — Confirm the automatic schedule works

- Go back to **Actions → Check availability** about an hour later. You should see runs roughly every 10 minutes.
  - Most finish in seconds with a message like "Not due yet". That's normal: a real check happens every 10 minutes (`check_interval_minutes`), and GitHub's backup timer adds a few extra runs.
- On the dashboard, **Last successful check** should never be more than about an hour old.
- On release mornings, **Actions → Release-morning watch** shows a run lasting about an hour. On other days it finishes in seconds.

## Step 8 — Open the dashboard

Go to **Settings → Pages**. The address looks like `https://YOUR-GITHUB-NAME.github.io/mohican-camp-monitor/`. Bookmark it, including on your phone. The page refreshes itself every 10 minutes.

---

## Using it

### When an alert arrives

1. Open the ReserveOhio link in the alert. Log in, find the site number, choose the dates shown, and book.
   - Booking a site for another family is allowed (ReserveOhio, Dec 2026): at checkout, change the **occupant name** to the person who will actually stay there.
2. Afterwards, record it: open **booked.yaml** on GitHub, click ✏️, and add for example:

   ```yaml
   reservations:
     - site: 20
       arrival: 2027-06-18
       departure: 2027-06-27
       status: booked
       account: "Mom's account"
   ```

   Then click **Commit changes**.

The monitor then counts that site toward your group of 5. It also looks for the remaining sites close to the ones you have, and never suggests that site and those dates again.

Use `status: preparing` while you're in the middle of a booking. The dashboard shows a reminder until you change it to `booked` or remove it.

### Changing how often it checks

In `config.yaml`, change `check_interval_minutes`. The smallest allowed value is 10. No other file needs changing. (The PC asks every 10 minutes; the program skips until a check is due.)

### Pausing it

On the PC, open **Task Scheduler** and disable **Mohican monitor checks** and **Mohican monitor release watch**. Then go to **Actions → Check availability**, click **···**, then **Disable workflow**. Do the same for **Release-morning watch** and **Offline warning** (otherwise it will report the monitor as offline). Use **Enable workflow** to turn them back on.

### Backup watch (🛟 alerts)

`backup_watch` in `config.yaml` watches one fixed stay near sites you already
hold (now Jun 21 → Jul 4, near 112 and 117). To change the dates or sites, edit
`arrival`, `departure` and `near_sites`; to stop it, set `enabled: false`.

### If you get "Campsite monitor is offline"

The PC that does the checks has gone quiet for 3 hours or more. Turn it on, plug it in and sign in; the next check posts "back online". See TROUBLESHOOTING.md, "Checks stay Queued / the runner is offline". To change the 3 hours, edit `offline_alert_hours` in `config.yaml`.

---

## Every year

Do this in the fall, before the release mornings start (around December):

1. In `config.yaml`, change the year in the four `trip:` dates (for example, 2027 → 2028).
2. Review `excluded_sites` and the other settings.
3. In `booked.yaml`, delete last year's entries. Leave `reservations: []` if there are none.
4. Run **Actions → Check availability → Run workflow → validate (compare with the website)**.
   - It lists the number of qualifying sites and the free sites for each night.
   - Open ReserveOhio's Mohican map for one or two dates and confirm they match.
   - If it warns about sites "not in sites.csv", see TROUBLESHOOTING → *Campground map or site types change*.
5. Release mornings for June arrivals start in **mid-December**. The evening-before reminders tell you which dates open.

---

## Running it on your own computer (optional)

You don't need this. It's useful only for troubleshooting with a helper. Open PowerShell in the project folder and run these one at a time.

Create a Python environment:

```powershell
python -m venv .venv
```

Install the required packages:

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

Run a check that prints messages instead of sending them to Discord:

```powershell
$env:PYTHONPATH="src"; .venv\Scripts\python -m camp_monitor check --force --dry-run
```

Run the automated tests:

```powershell
$env:PYTHONPATH="src"; .venv\Scripts\python -m pytest -q
```
