<#
Collects DNS zones, forwarders, and stale records.
Credentials used: read-only service account. Get-DnsServerZone / Get-DnsServerForwarder
need read access to the DNS server role - if the account isn't already covered by
Domain Users default read, add it to the built-in "DnsAdmins" group ONLY if the client
approves that broader scope, per the delegation notes in New-ServiceAccount.ps1.
Run this on a machine with the DNS Server PowerShell module (usually a DC or DNS server).
#>
param(
    [string]$Root = $(if ($env:BLUEBOLT_ROOT) { $env:BLUEBOLT_ROOT } else { "C:\BlueBolt" }),
    [string]$Out  = $(Join-Path $Root "data\raw")
)
New-Item -ItemType Directory -Path $Out -Force | Out-Null

Get-DnsServerZone | Select-Object ZoneName,ZoneType,DynamicUpdate,
    IsReverseLookupZone,ReplicationScope | Export-Csv "$Out\dns_zones.csv" -NoTypeInformation

Get-DnsServerForwarder | Select-Object IPAddress,TimeoutInterval,UseRootHint |
    Export-Csv "$Out\dns_forwarders.csv" -NoTypeInformation

Get-DnsServerZone | Where-Object {$_.ZoneType -eq "Forwarder"} |
    Select-Object ZoneName,MasterServers,ZoneType |
    Export-Csv "$Out\dns_conditional_forwarders.csv" -NoTypeInformation

$threshold = (Get-Date).AddDays(-30)
Get-DnsServerZone | Where-Object {-not $_.IsReverseLookupZone} | ForEach-Object {
    Get-DnsServerResourceRecord -ZoneName $_.ZoneName -EA SilentlyContinue
} | Where-Object {$_.TimeStamp -and $_.TimeStamp -lt $threshold} |
    Select-Object HostName,RecordType,TimeStamp |
    Export-Csv "$Out\dns_stale_records.csv" -NoTypeInformation

Write-Host "DNS data collected."
