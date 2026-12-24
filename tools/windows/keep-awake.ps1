# Keeps the PC awake while it is PLUGGED IN, so the campsite monitor can run.
# On battery it does nothing, so the PC sleeps normally. The screen still turns off.
# Runs in the background from the "Mohican monitor keep awake" scheduled task.
Add-Type -Namespace Win32 -Name Power -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
'@
Add-Type -AssemblyName System.Windows.Forms
$CONTINUOUS = [uint32]2147483648; $SYSTEM_REQUIRED = [uint32]1
while ($true) {
    $pluggedIn = [System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus -eq 'Online'
    $flags = if ($pluggedIn) { [uint32]($CONTINUOUS -bor $SYSTEM_REQUIRED) } else { $CONTINUOUS }
    [Win32.Power]::SetThreadExecutionState($flags) | Out-Null
    Start-Sleep -Seconds 60
}
