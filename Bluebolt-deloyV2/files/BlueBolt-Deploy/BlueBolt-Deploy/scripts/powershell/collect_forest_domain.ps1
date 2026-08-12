<#
Collects forest/domain/FSMO details.
Credentials used: read-only service account - standard Domain Users read access is
sufficient for all of Get-ADForest, Get-ADDomain, Get-ADDomainController here.
#>
param(
    [string]$Root = $(if ($env:BLUEBOLT_ROOT) { $env:BLUEBOLT_ROOT } else { "C:\BlueBolt" }),
    [string]$Out  = $(Join-Path $Root "data\raw")
)
New-Item -ItemType Directory -Path $Out -Force | Out-Null
Import-Module ActiveDirectory

$forest = Get-ADForest
[PSCustomObject]@{
    ForestName=         $forest.Name; ForestMode=$forest.ForestMode
    SchemaMaster=       $forest.SchemaMaster; DomainNamingMaster=$forest.DomainNamingMaster
    DomainsCount=       ($forest.Domains).Count; SitesCount=($forest.Sites).Count
    GlobalCatalogs=     ($forest.GlobalCatalogs -join ";")
} | Export-Csv "$Out\forest_details.csv" -NoTypeInformation

$domain = Get-ADDomain
[PSCustomObject]@{
    DomainName=          $domain.Name; DomainMode=$domain.DomainMode
    PDCEmulator=         $domain.PDCEmulator; RIDMaster=$domain.RIDMaster
    InfrastructureMaster=$domain.InfrastructureMaster; NetBIOSName=$domain.NetBIOSName
    DCCount=             (Get-ADDomainController -Filter *).Count
} | Export-Csv "$Out\domain_details.csv" -NoTypeInformation

Get-ADDomainController -Filter * | Select-Object Name,Site,IPv4Address,
    OperatingSystem,OperatingSystemVersion,IsGlobalCatalog,IsReadOnly,Enabled |
    Export-Csv "$Out\domain_controllers.csv" -NoTypeInformation

@([PSCustomObject]@{Role="SchemaMaster";        Holder=$forest.SchemaMaster},
  [PSCustomObject]@{Role="DomainNaming";         Holder=$forest.DomainNamingMaster},
  [PSCustomObject]@{Role="PDCEmulator";          Holder=$domain.PDCEmulator},
  [PSCustomObject]@{Role="RIDMaster";            Holder=$domain.RIDMaster},
  [PSCustomObject]@{Role="InfrastructureMaster"; Holder=$domain.InfrastructureMaster}
) | Export-Csv "$Out\fsmo_roles.csv" -NoTypeInformation

Write-Host "Forest/Domain/FSMO collected."
