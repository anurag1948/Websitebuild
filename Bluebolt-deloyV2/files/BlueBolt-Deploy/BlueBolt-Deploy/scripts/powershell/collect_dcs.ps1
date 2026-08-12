<#
Collects Domain Controller health, replication status, and FSMO roles.
Credentials used: whichever account runs this task (the read-only service
account). repadmin /showrepl requires either local admin on the target DC or
an explicit read delegation on that DC's NTDS Settings object - see the
"OPTIONAL LEAST-PRIVILEGE DELEGATION" notes in New-ServiceAccount.ps1. If that
delegation hasn't been granted yet, this script's replication check may
return empty results rather than failing outright.
#>
param(
    [string]$Root       = $(if ($env:BLUEBOLT_ROOT) { $env:BLUEBOLT_ROOT } else { "C:\BlueBolt" }),
    [string]$OutputPath = $(Join-Path $Root "data\raw"),
    [string]$Domain     = $env:USERDNSDOMAIN
)
Write-Host "Collecting DC health for: $Domain"
New-Item -ItemType Directory -Path $OutputPath -Force | Out-Null

Get-ADDomainController -Filter * -Server $Domain |
    Select-Object Name, Site, IPv4Address, OperatingSystem,
                  IsGlobalCatalog, IsReadOnly, Enabled |
    Export-Csv "$OutputPath\dcs.csv" -NoTypeInformation

$fails = @()
Get-ADDomainController -Filter * | ForEach-Object {
    $dc  = $_.Name
    $rep = repadmin /showrepl $dc 2>$null
    $bad = $rep | Select-String "failed" -SimpleMatch
    if ($bad) {
        $fails += [PSCustomObject]@{
            DC       = $dc
            Failures = ($bad | Measure-Object).Count
            Detail   = ($bad | Select-Object -First 2) -join " | "
        }
    }
}
$fails | Export-Csv "$OutputPath\replication_failures.csv" -NoTypeInformation

$f = Get-ADForest; $d = Get-ADDomain
@([PSCustomObject]@{Role="SchemaMaster";   Holder=$f.SchemaMaster},
  [PSCustomObject]@{Role="DomainNaming";   Holder=$f.DomainNamingMaster},
  [PSCustomObject]@{Role="PDCEmulator";    Holder=$d.PDCEmulator},
  [PSCustomObject]@{Role="RIDMaster";      Holder=$d.RIDMaster},
  [PSCustomObject]@{Role="Infrastructure"; Holder=$d.InfrastructureMaster}
) | Export-Csv "$OutputPath\fsmo_roles.csv" -NoTypeInformation

Write-Host "Done. Files saved to $OutputPath"
