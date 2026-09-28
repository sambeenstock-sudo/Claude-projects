# Creates the suggested Task Scheduler jobs for the scheduled odds refresh (run once in PowerShell).
#   powershell -ExecutionPolicy Bypass -File scripts\install_windows_tasks.ps1
# Remove them later with:  Get-ScheduledTask -TaskName "NFL odds*" | Unregister-ScheduledTask -Confirm:$false
$bat = Join-Path $PSScriptRoot "refresh_odds.bat"
$jobs = @(
    @{ Name = "NFL odds - Tuesday open";  Day = "Tuesday";  Time = "10:00"; Args = "" },
    @{ Name = "NFL odds - Friday";        Day = "Friday";   Time = "10:00"; Args = "" },
    @{ Name = "NFL odds - Thursday close";Day = "Thursday"; Time = "18:45"; Args = "--pregame 100" },
    @{ Name = "NFL odds - Sunday early";  Day = "Sunday";   Time = "11:45"; Args = "--pregame 100" },
    @{ Name = "NFL odds - Sunday late";   Day = "Sunday";   Time = "15:00"; Args = "--pregame 100" },
    @{ Name = "NFL odds - Sunday night";  Day = "Sunday";   Time = "19:00"; Args = "--pregame 100" },
    @{ Name = "NFL odds - Monday close";  Day = "Monday";   Time = "18:45"; Args = "--pregame 100" }
)
foreach ($j in $jobs) {
    $action = New-ScheduledTaskAction -Execute $bat -Argument $j.Args
    $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $j.Day -At $j.Time
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopOnIdleEnd
    Register-ScheduledTask -TaskName $j.Name -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    Write-Host "Scheduled: $($j.Name) ($($j.Day) $($j.Time) $($j.Args))"
}
Write-Host "Times are your computer's local time; adjust above if you're not on Eastern time."
