<#
Collects OU structure, GPO mapping, and AdminSDHolder-protected accounts.
Credentials used: read-only service account. Get-GPO / Get-GPOReport need explicit
"Read" delegation on GPOs (Group Policy Management -> right-click GPO -> Delegation
-> Add -> Read) - default Domain Users read access does not cover this. See
New-ServiceAccount.ps1 for the exact delegation to grant.
#>
param(
    [string]$Root = $(if ($env:BLUEBOLT_ROOT) { $env:BLUEBOLT_ROOT } else { "C:\BlueBolt" }),
    [string]$Out  = $(Join-Path $Root "data\raw")
)
New-Item -ItemType Directory -Path $Out -Force | Out-Null
Import-Module ActiveDirectory, GroupPolicy

Get-ADOrganizationalUnit -Filter * -Properties Description |
    Select-Object Name,DistinguishedName,Description |
    Export-Csv "$Out\ous.csv" -NoTypeInformation

Get-GPO -All | Select-Object DisplayName,Id,GpoStatus,CreationTime,ModificationTime |
    Export-Csv "$Out\gpos.csv" -NoTypeInformation

Get-GPO -All | ForEach-Object {
    $gpo = $_
    [xml]$r = Get-GPOReport -Guid $gpo.Id -ReportType XML
    $r.SelectNodes("//LinksTo") | ForEach-Object {
        [PSCustomObject]@{GPOName=$gpo.DisplayName;LinkedOU=$_.SOMPath;Enabled=$_.Enabled}
    }
} | Export-Csv "$Out\gpo_ou_mapping.csv" -NoTypeInformation

Get-ADUser -Filter {adminCount -eq 1} -Properties adminCount,MemberOf |
    Select-Object SamAccountName,DistinguishedName,
        @{N="Groups";E={($_.MemberOf -join ";")}} |
    Export-Csv "$Out\adminsdholder_accounts.csv" -NoTypeInformation

Write-Host "OU, GPO, AdminSDHolder collected."
