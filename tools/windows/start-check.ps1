# Asks GitHub to start a monitor routine right now. Run by Windows Task
# Scheduler, because GitHub's own timer can be hours late.
#   start-check.ps1 checks    -> regular availability check
#   start-check.ps1 release   -> release-morning watch
# Uses your existing GitHub CLI sign-in; stores no passwords.
# What it did is written to timer.log in this folder.
param([ValidateSet('checks', 'release')][string]$What = 'checks')
$log = Join-Path $PSScriptRoot 'timer.log'
function Write-TimerLog([string]$text) {
    Add-Content -Path $log -Encoding UTF8 -Value ("{0:yyyy-MM-dd HH:mm:ss}  {1,-7}  {2}" -f (Get-Date), $What, $text)
}
if ((Test-Path $log) -and (Get-Item $log).Length -gt 500KB) {
    $keep = Get-Content $log -Tail 1000
    Set-Content -Path $log -Value $keep -Encoding UTF8
}
$gh = Join-Path $env:ProgramFiles 'GitHub CLI\gh.exe'
if (-not (Test-Path $gh)) { $gh = 'gh' }
$repo = ((Get-Content (Join-Path $PSScriptRoot '.runner') -Raw | ConvertFrom-Json).gitHubUrl -replace '^https://github\.com/', '').TrimEnd('/')
if ($What -eq 'release') { $ghArgs = @('workflow', 'run', 'release-watch.yml', '-R', $repo) }
else { $ghArgs = @('workflow', 'run', 'monitor.yml', '-R', $repo, '-f', 'mode=timer') }

# The network can take a moment to return after the PC wakes, so try a few times.
for ($try = 1; $try -le 4; $try++) {
    $out = & $gh @ghArgs 2>$null
    if ($LASTEXITCODE -eq 0) { Write-TimerLog 'started'; exit 0 }
    Write-TimerLog "try $try failed (gh exit code $LASTEXITCODE)"
    if ($try -lt 4) { Start-Sleep -Seconds 20 }
}
exit 1
