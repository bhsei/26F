$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonPath = Join-Path $projectRoot ".venv\Scripts\python.exe"
$reminderScript = Join-Path $projectRoot "rental_reminders.py"
$taskName = "CampusShare Daily Rental Return Reminders"
$taskUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

if (-not (Test-Path $pythonPath)) {
    throw "Project Python environment not found: $pythonPath"
}

$now = Get-Date
$startTime = $now.Date.AddHours($now.Hour + 1)

$startBoundary = $startTime.ToString("s")
$escapedPythonPath = [System.Security.SecurityElement]::Escape($pythonPath)
$escapedReminderScript = [System.Security.SecurityElement]::Escape($reminderScript)
$escapedProjectRoot = [System.Security.SecurityElement]::Escape($projectRoot)
$escapedTaskUser = [System.Security.SecurityElement]::Escape($taskUser)
$taskXml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Checks hourly for CampusShare return reminders and unpaid request expiry.</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <Repetition>
        <Interval>PT1H</Interval>
        <Duration>P1D</Duration>
      </Repetition>
      <StartBoundary>$startBoundary</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>$escapedTaskUser</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <StartWhenAvailable>true</StartWhenAvailable>
    <Enabled>true</Enabled>
    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>$escapedPythonPath</Command>
      <Arguments>"$escapedReminderScript"</Arguments>
      <WorkingDirectory>$escapedProjectRoot</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"@

$xmlPath = Join-Path $env:TEMP "campusshare-reminder-task.xml"
try {
    [System.IO.File]::WriteAllText(
        $xmlPath,
        $taskXml,
        [System.Text.Encoding]::Unicode
    )
    $taskOutput = & schtasks.exe /Create /TN $taskName /XML $xmlPath /F 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install the scheduled reminder task: $taskOutput"
    }
}
finally {
    if (Test-Path $xmlPath) {
        Remove-Item -LiteralPath $xmlPath -Force
    }
}

Write-Output "CampusShare rental reminder task installed to run hourly."
Write-Output $taskOutput
