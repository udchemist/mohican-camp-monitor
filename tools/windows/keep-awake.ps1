# Keeps the PC awake until 7:40 AM so the campsite monitor's release-morning
# watch (6:50-7:30 AM Eastern) can run. Started by the "Mohican monitor wake"
# scheduled task at 6:00 AM. Lets the PC sleep normally again afterwards.
Add-Type -Namespace Win32 -Name Power -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
'@
$ES_CONTINUOUS = [uint32]2147483648; $ES_SYSTEM_REQUIRED = [uint32]1
[Win32.Power]::SetThreadExecutionState($ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED) | Out-Null
$until = (Get-Date).Date.AddHours(7).AddMinutes(40)
while ((Get-Date) -lt $until) { Start-Sleep -Seconds 60 }
[Win32.Power]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
