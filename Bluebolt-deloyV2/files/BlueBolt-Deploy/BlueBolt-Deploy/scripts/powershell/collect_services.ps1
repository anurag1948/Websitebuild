<#
Collects privileged group membership, DFS, DHCP, NPS, printers, AD recycle bin,
tombstone lifetime, and UPN suffixes.
Credentials used: read-only service account. Get-DhcpServerInDC needs membership in
the built-in "DHCP Users" group (read-only by design) rather than DHCP Administrators
- see New-ServiceAccount.ps1 for the delegation note. Everything else here works with
default Domain Users read access.
#>
param(
    [string]$Root = $(if ($env:BLUEBOLT_ROOT) { $env:BLUEBOLT_ROOT } else { "C:\BlueBolt" }),
    [string]$Out  = $(Join-Path $Root "data\raw")
)
New-Item -ItemType Directory -Path $Out -Force | Out-Null
Import-Module ActiveDirectory

$PRIV = @("Domain Admins","Enterprise Admins","Schema Admins",
           "Account Operators","Backup Operators","Print Operators","Server Operators")
$privRows = $PRIV | ForEach-Object {
    $grp = $_
    (Get-ADGroupMember $grp -Recursive -EA SilentlyContinue) | ForEach-Object {
        [PSCustomObject]@{Group=$grp;Member=$_.SamAccountName;Name=$_.Name;Type=$_.objectClass}
    }
}
$privRows | Export-Csv "$Out\privileged_group_members.csv" -NoTypeInformation

try { Get-DfsnRoot -EA Stop | Select-Object Path,Type,State | Export-Csv "$Out\dfs_namespaces.csv" -NoTypeInformation }
catch { Write-Warning "DFS unavailable" }

try { Get-DhcpServerInDC | Select-Object DnsName,IPAddress | Export-Csv "$Out\dhcp_servers.csv" -NoTypeInformation }
catch { Write-Warning "DHCP unavailable or insufficient rights" }

try { Get-NpsRadiusClient -EA Stop | Select-Object Name,Address | Export-Csv "$Out\nps_servers.csv" -NoTypeInformation }
catch { Write-Warning "NPS unavailable" }

Get-ADObject -Filter {objectClass -eq "printQueue"} -Properties printerName,serverName,portName |
    Select-Object printerName,serverName,portName | Export-Csv "$Out\printers.csv" -NoTypeInformation

$rb = Get-ADOptionalFeature -Filter {Name -eq "Recycle Bin Feature"}
[PSCustomObject]@{Feature="AD Recycle Bin";Enabled=$rb.EnabledScopes.Count -gt 0} |
    Export-Csv "$Out\recycle_bin_status.csv" -NoTypeInformation

$ts = (Get-ADObject "CN=Directory Service,CN=Windows NT,CN=Services,CN=Configuration,$((Get-ADDomain).DistinguishedName)" `
       -Properties tombstoneLifetime).tombstoneLifetime
[PSCustomObject]@{TombstoneLifetimeDays=$ts} | Export-Csv "$Out\tombstone_lifetime.csv" -NoTypeInformation

$forest = Get-ADForest
(@([PSCustomObject]@{UPNSuffix=$forest.Name;Type="Default"}) +
 ($forest.UPNSuffixes | ForEach-Object { [PSCustomObject]@{UPNSuffix=$_;Type="Additional"}})) |
    Export-Csv "$Out\upn_suffixes.csv" -NoTypeInformation

Write-Host "Groups, DFS, DHCP, NPS, Printers, Recycle Bin, Tombstone, UPN collected."
