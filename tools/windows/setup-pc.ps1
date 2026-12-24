# Finishes setting up a Windows PC to do the campsite checks.
# Run it AFTER installing GitHub's runner (docs/SETUP.md, Step 3b).
# Right-click this file -> "Run with PowerShell". It is safe to run again.
#
# It does three things:
#   1. Starts the GitHub runner hidden whenever you sign in to Windows
#      (a file called mohican-runner.vbs in your Startup folder), and starts it now.
#   2. Creates three scheduled tasks: start a check every 10 minutes, start the
#      release-morning watch at 6:45 AM Eastern, and keep the PC awake while
#      it is plugged in. (GitHub's own timer can be hours late.)
#   3. Checks that Git Bash, Python and GitHub CLI are installed.
#
# To undo: delete mohican-runner.vbs (Win+R, shell:startup) and run
#   Unregister-ScheduledTask -TaskName "Mohican monitor*" -Confirm:$false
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

# --- 2. timers: this PC starts the checks itself ----------------------------
if ($NoWake) {
    Write-Host '[--] Skipped the timers (-NoWake); only GitHub''s own (often late) timer will start checks'
} else {
    foreach ($f in 'run-hidden.vbs', 'start-check.ps1', 'keep-awake.ps1') {
        Copy-Item (Join-Path $PSScriptRoot $f) $RunnerDir -Force
    }
    $vbsRun = Join-Path $RunnerDir 'run-hidden.vbs'
    function Add-MonitorTask($name, $about, $arguments, $trigger, $limit) {
        $action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument ('//B "' + $vbsRun + '" ' + $arguments)
        $set = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit $limit
        Register-ScheduledTask -TaskName $name -Description $about -Action $action -Trigger $trigger -Settings $set -Force | Out-Null
        Write-Host "[ok] Task '$name' created"
    }
    $midnight = (Get-Date).Date
    $every10  = New-TimeSpan -Minutes 10
    Add-MonitorTask 'Mohican monitor checks' 'Starts a campsite check every 10 minutes.' 'start-check.ps1 checks' `
        (New-ScheduledTaskTrigger -Once -At $midnight -RepetitionInterval $every10) (New-TimeSpan -Minutes 5)
    # 6:45 AM Eastern, in this PC's own time zone
    $et = [TimeZoneInfo]::FindSystemTimeZoneById('Eastern Standard Time')
    $releaseAt = [TimeZoneInfo]::ConvertTime([DateTime]::SpecifyKind($midnight.AddHours(6).AddMinutes(45), 'Unspecified'), $et, [TimeZoneInfo]::Local)
    Add-MonitorTask 'Mohican monitor release watch' 'Starts the release-morning watch at 6:45 AM Eastern.' 'start-check.ps1 release' `
        (New-ScheduledTaskTrigger -Daily -At $releaseAt) (New-TimeSpan -Minutes 5)
    Add-MonitorTask 'Mohican monitor keep awake' 'Keeps the PC awake while plugged in.' 'keep-awake.ps1' `
        (New-ScheduledTaskTrigger -Once -At $midnight -RepetitionInterval $every10) ([TimeSpan]::Zero)
    # replaced by the tasks above
    Unregister-ScheduledTask -TaskName 'Mohican monitor wake' -Confirm:$false -ErrorAction SilentlyContinue
    Start-ScheduledTask -TaskName 'Mohican monitor keep awake'

    $gh = Join-Path $env:ProgramFiles 'GitHub CLI\gh.exe'
    if (-not (Test-Path $gh)) { $gh = (Get-Command gh -ErrorAction SilentlyContinue).Source }
    if (-not $gh) {
        $problems += 'GitHub CLI is not installed (the timers need it). Install it from https://cli.github.com, then run "gh auth login" in PowerShell.'
    } else {
        $ErrorActionPreference = 'Continue'
        & $gh auth status *> $null
        if ($LASTEXITCODE -ne 0) { $problems += 'GitHub CLI is not signed in. Run "gh auth login" in PowerShell.' }
        else { Write-Host '[ok] GitHub CLI is signed in' }
        $ErrorActionPreference = 'Stop'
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
