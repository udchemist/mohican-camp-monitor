# Finishes setting up a Windows PC to do the campsite checks.
# Run it AFTER installing GitHub's runner (docs/SETUP.md, Step 3b).
# Right-click this file -> "Run with PowerShell". It is safe to run again.
#
# It does three things:
#   1. Starts the GitHub runner hidden whenever you sign in to Windows
#      (a file called mohican-runner.vbs in your Startup folder), and starts it now.
#   2. Creates the "Mohican monitor wake" task: wakes the PC at 6:00 AM daily
#      (only when plugged in) and keeps it awake until 7:40 AM.
#   3. Checks that Git Bash and Python are installed.
#
# To undo: delete mohican-runner.vbs (Win+R, shell:startup) and run
#   Unregister-ScheduledTask -TaskName "Mohican monitor wake" -Confirm:$false
param(
    [string]$RunnerDir = (Join-Path $env:USERPROFILE 'actions-runner'),
    [switch]$NoWake,
    [switch]$NoPause
)
$ErrorActionPreference = 'Stop'
$problems = @()

function Finish([int]$code) {
    if (-not $NoPause) { Read-Host 'Press Enter to close' | Out-Null }
    exit $code
}

Write-Host ''
Write-Host 'Mohican campsite monitor - PC setup' -ForegroundColor Cyan

# --- the runner must already be installed and registered -------------------
if (-not (Test-Path (Join-Path $RunnerDir 'run.cmd'))) {
    Write-Host "Couldn't find GitHub's runner in $RunnerDir." -ForegroundColor Red
    Write-Host 'Do the "Install the runner" part of SETUP.md Step 3b first.'
    Finish 1
}
if (-not (Test-Path (Join-Path $RunnerDir '.runner'))) {
    Write-Host "The runner in $RunnerDir isn't connected to GitHub yet (config.cmd wasn't finished)." -ForegroundColor Red
    Finish 1
}

# --- 1. start at sign-in, and start now ------------------------------------
$runCmd  = Join-Path $RunnerDir 'run.cmd'
$startup = [Environment]::GetFolderPath('Startup')
$vbs     = Join-Path $startup 'mohican-runner.vbs'
Set-Content -Path $vbs -Encoding ASCII -Value ('CreateObject("WScript.Shell").Run """' + $runCmd + '""", 0, False')
Write-Host "[ok] Runner will start whenever you sign in ($vbs)"
if (Get-Process Runner.Listener -ErrorAction SilentlyContinue) {
    Write-Host '[ok] Runner is already running'
} else {
    Start-Process wscript.exe -ArgumentList ('"' + $vbs + '"')
    Start-Sleep -Seconds 8
    if (Get-Process Runner.Listener -ErrorAction SilentlyContinue) { Write-Host '[ok] Runner started' }
    else { $problems += "The runner didn't start. Try double-clicking $runCmd to see its message." }
}

# --- 2. daily wake-up ------------------------------------------------------
if ($NoWake) {
    Write-Host '[--] Skipped the 6:00 AM wake-up task (-NoWake)'
} else {
    $keepAwake = Join-Path $RunnerDir 'keep-awake.ps1'
    Copy-Item (Join-Path $PSScriptRoot 'keep-awake.ps1') $keepAwake -Force
    $action  = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $keepAwake + '"')
    $trigger = New-ScheduledTaskTrigger -Daily -At 6:00AM
    $set     = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
    Register-ScheduledTask -TaskName 'Mohican monitor wake' -Description 'Wakes the PC for the Mohican campsite monitor release-morning watch.' -Action $action -Trigger $trigger -Settings $set -Force | Out-Null
    $next = (Get-ScheduledTaskInfo -TaskName 'Mohican monitor wake').NextRunTime
    Write-Host "[ok] Wake-up task created; next wake-up $next (PC clock time)"
    if ((Get-TimeZone).Id -ne 'Eastern Standard Time') {
        $problems += "This PC isn't on Eastern time, so the 6:00 AM wake-up isn't 6:00 AM Eastern. Open Task Scheduler, find 'Mohican monitor wake', and change its time to match 6:00 AM Eastern."
    }
}

# --- 3. tools the checks need ----------------------------------------------
$bash = (& where.exe bash 2>$null | Select-Object -First 1)
if (-not $bash) {
    $problems += 'Git for Windows is not installed (needed for "bash"). Install it from https://git-scm.com/download/win, then restart the PC.'
} elseif ($bash -like '*\System32\*') {
    $problems += "'bash' on this PC points to $bash (WSL), not Git Bash. Checks may fail; see TROUBLESHOOTING.md, 'Checks fail on the PC'."
} else {
    Write-Host "[ok] Git Bash found ($bash)"
}
$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }
if (-not $py -or $py.Source -like '*WindowsApps*') {
    $problems += 'Python is not installed. Install Python 3.12 or newer from https://www.python.org/downloads/ (tick "Add python.exe to PATH"), then restart the PC.'
} else {
    Write-Host "[ok] Python found ($($py.Source))"
}

Write-Host ''
if ($problems.Count) {
    Write-Host 'Please fix:' -ForegroundColor Yellow
    $problems | ForEach-Object { Write-Host " - $_" -ForegroundColor Yellow }
    Finish 1
}
Write-Host 'All set. Keep this PC plugged in and signed in.' -ForegroundColor Green
Finish 0
