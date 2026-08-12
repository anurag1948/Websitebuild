<#
.SYNOPSIS
    Registers the weekly BlueBolt collection task to run as the READ-ONLY
    service account - never as SYSTEM, never as an admin account.

.CREDENTIALS REQUIRED
    Local Administrator on THIS member server only (to register the task and
    grant "Log on as a batch job" locally). Does not touch Domain Admin rights.

.NOTES
    Called automatically by Deploy-BlueBolt.ps1. Can also be run standalone.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$InstallRoot,
    [Parameter(Mandatory)][System.Management.Automation.PSCredential]$Credential,
    [string]$TaskName = "BlueBolt-IdentitySentinel-Weekly",
    [string]$DayOfWeek = "Monday",
    [string]$Time = "07:00"
)

$ErrorActionPreference = "Stop"

# Grant "Log on as a batch job" to the service account on this server only.
# This is the minimum local right a scheduled task run-as account needs -
# far short of local Administrator.
$userName = $Credential.UserName
Write-Host "Granting 'Log on as a batch job' to $userName on this server..."

$sid = (New-Object System.Security.Principal.NTAccount($userName)).Translate(
    [System.Security.Principal.SecurityIdentifier]).Value

$tmp = New-TemporaryFile
secedit /export /cfg $tmp.FullName /areas USER_RIGHTS | Out-Null
$cfg = Get-Content $tmp.FullName

$rightLine = ($cfg | Select-String "SeBatchLogonRight")
if ($rightLine) {
    $existing = $rightLine.Line
    if ($existing -notmatch [regex]::Escape("*$sid")) {
        $newLine = "$existing,*$sid"
        $cfg = $cfg -replace [regex]::Escape($existing), $newLine
    }
} else {
    $cfg += "SeBatchLogonRight = *$sid"
}
Set-Content -Path $tmp.FullName -Value $cfg
secedit /configure /db secedit.sdb /cfg $tmp.FullName /areas USER_RIGHTS | Out-Null
Remove-Item $tmp.FullName -Force

$action = New-ScheduledTaskAction `
    -Execute          "python" `
    -Argument         "`"$InstallRoot\scripts\python\run_all.py`"" `
    -WorkingDirectory "$InstallRoot\scripts\python"

$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $DayOfWeek -At $Time

$settings = New-ScheduledTaskSettingsSet `
    -RunOnlyIfNetworkAvailable `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2)

# RunLevel Limited (not Highest) - the task runs with the service account's own
# standard-user token, no elevation.
Register-ScheduledTask `
    -TaskName $TaskName `
    -Action   $action `
    -Trigger  $trigger `
    -Settings $settings `
    -User     $Credential.UserName `
    -Password $Credential.GetNetworkCredential().Password `
    -RunLevel Limited `
    -Force | Out-Null

Write-Host "Scheduled task '$TaskName' registered, running as $($Credential.UserName) (standard user, not admin)." -ForegroundColor Green
Write-Host "Test it with: Start-ScheduledTask '$TaskName'"
