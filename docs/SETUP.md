# Setup guide (no programming needed)

Set aside about 30–45 minutes. You'll need:

- a **GitHub account** (free): <https://github.com/signup>
- a computer with a web browser
- your **Discord** server, which you already have

You'll do everything in the browser. Words in **bold** are buttons or menu items you click.

---

## Step 1 — Put the project on GitHub

1. Sign in at <https://github.com>.
2. Click the **+** in the top-right corner, then **New repository**.
3. Fill it in:
   - **Repository name:** `mohican-camp-monitor`
   - Choose **Public**. This keeps it free, with unlimited checks and a free dashboard. Nothing private is stored.
   - Leave everything else as it is, then click **Create repository**.
4. On the next page, click the link **uploading an existing file**.
5. Open the `mohican-camp-monitor` folder on your Desktop.
   - Select **everything inside it** (Ctrl+A) **except** the `.venv`, `state` and `site` folders. Those are only for running it on your own computer.
   - Drag your selection onto the GitHub page.
   - Make sure the `.github` folder is included. It contains the automatic schedule.
6. Scroll down and click **Commit changes**.

> If the upload doesn't include the `.github` folder, create the files by hand.
> Click **Add file → Create new file**, type `.github/workflows/monitor.yml` as the name, and paste in the contents.
> Repeat for `release-watch.yml`, `tests.yml`, and `.github/scripts/state.sh`.

## Step 2 — Let the monitor save its memory

The monitor needs permission to save its history between checks.

1. In your repository, click **Settings** (top menu, gear icon).
2. In the left menu, click **Actions → General**.
3. Scroll to **Workflow permissions**, select **Read and write permissions**, and click **Save**.

## Step 3 — Turn on the dashboard web page

1. Still in **Settings**, click **Pages** in the left menu.
2. Under **Build and deployment → Source**, choose **GitHub Actions**.

Nothing else is needed here. The page appears after the first check (Step 6).

## Step 3b — Let your PC do the checking

ReserveOhio refuses requests from GitHub's own servers (error 403), so the actual
checking runs on **your PC**, using GitHub's official "self-hosted runner"
program. GitHub still keeps the schedule, the memory and the dashboard.
(This was already set up on the home PC in December 2026.)

- The runner lives in `C:\Users\<you>\actions-runner` and is registered to the
  repository as **home-pc** with the label **mohican-home**.
- It starts hidden whenever you sign in to Windows, from the file
  `mohican-runner.vbs` in your Startup folder (Win+R, type `shell:startup`).
- **Your PC must be on, signed in and awake** for checks to happen — especially
  from about 6:15 to 7:30 AM Eastern on release mornings.
- **Wake-up task:** a Windows scheduled task called **Mohican monitor wake**
  wakes the PC at 6:00 AM every day and keeps it awake until 7:40 AM. It only
  works while the PC is **plugged in** (Windows doesn't allow wake-ups on
  battery here), and it can't help if the PC is shut down or nobody is signed
  in. To remove it, open Task Scheduler and delete that task.
- To check it's connected: repository **Settings → Actions → Runners** should
  show **home-pc** as *Idle* or *Active*.
- To set it up on a different PC: in **Settings → Actions → Runners → New
  self-hosted runner**, pick Windows, follow GitHub's commands, and when asked
  for labels type `mohican-home`. Then put the Startup file on that PC.
- To stop using this PC: delete `mohican-runner.vbs` from the Startup folder,
  then remove **home-pc** under **Settings → Actions → Runners**.

**Safety:** because the repository is public, the repository is set so that
pull requests from other people can't run anything until you approve them.
Never click **Approve and run** on a pull request from someone you don't know —
it would run their code on your PC.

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
  - Most finish in seconds with a message like "Not due yet". That's normal: a real check happens every 30 minutes.
- On the dashboard, **Last successful check** should never be more than about an hour old.
- On release mornings, **Actions → Release-morning watch** shows a run lasting about an hour. On other days it finishes in seconds.

## Step 8 — Open the dashboard

Go to **Settings → Pages**. The address looks like `https://YOUR-GITHUB-NAME.github.io/mohican-camp-monitor/`. Bookmark it, including on your phone. The page refreshes itself every 10 minutes.

---

## Using it

### When an alert arrives

1. Open the ReserveOhio link in the alert. Log in, find the site number, choose the dates shown, and book.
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

In `config.yaml`, change `check_interval_minutes`. The smallest allowed value is 10. No other file needs changing.

### Pausing it

Go to **Actions → Check availability**, click **···**, then **Disable workflow**. Do the same for **Release-morning watch**. Use **Enable workflow** to turn them back on.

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
