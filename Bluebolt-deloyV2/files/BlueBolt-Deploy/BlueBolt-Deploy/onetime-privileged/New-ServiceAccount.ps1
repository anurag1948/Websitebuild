<#
.SYNOPSIS
    ONE-TIME, PER-CLIENT: creates the read-only AD service account BlueBolt runs as.

.CREDENTIALS REQUIRED
    Domain Admin (or delegated "Create User objects" right on the target OU).
    Run on a Domain Controller, or any domain-joined machine with RSAT AD PowerShell.

    This is the ONLY step in the whole package that needs Domain Admin rights, and it
    is needed exactly once per client, not once per server. After this account exists,
    every other script uses it (or the App Registration's client secret) instead.

.WHAT IT GRANTS THE ACCOUNT
    Nothing beyond default "Domain Users" read access to AD - the account is a normal,
    unprivileged domain user. It is NOT added to any admin group. ADRecon, LDAP queries,
    and most read-only AD cmdlets work fine as a standard domain user.

    A few specific reports need small, explicit read delegations rather than membership
    in an admin group - see the "Optional least-privilege delegation" section below.
    Grant only the ones the client actually wants collected.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Domain,          # e.g. yourdomain.com
    [Parameter(Mandatory)][string]$ServiceAccountOU,# e.g. "OU=ServiceAccounts,DC=yourdomain,DC=com"
    [string]$AccountName = "svc-bluebolt"
)

$ErrorActionPreference = "Stop"
Import-Module ActiveDirectory

Write-Host "Creating read-only service account '$AccountName' in $ServiceAccountOU"

# Generate a strong random password instead of a hardcoded example - never echoed.
Add-Type -AssemblyName System.Web
$plainPassword = [System.Web.Security.Membership]::GeneratePassword(24, 6)
$securePassword = ConvertTo-SecureString $plainPassword -AsPlainText -Force

New-ADUser -Name $AccountName `
           -SamAccountName $AccountName `
           -UserPrincipalName "$AccountName@$Domain" `
           -Path $ServiceAccountOU `
           -AccountPassword $securePassword `
           -Enabled $true `
           -PasswordNeverExpires $true `
           -CannotChangePassword $true `
           -Description "BlueBolt Identity Sentinel - READ ONLY - do not add to any privileged group"

Write-Host "`nAccount created. Confirm:" -ForegroundColor Green
Get-ADUser -Identity $AccountName | Select-Object Name, Enabled, DistinguishedName

Write-Host "`n==============================================================="
Write-Host " RECORD THIS PASSWORD NOW - it is shown once and never logged."
Write-Host " AD_USER: $Domain\$AccountName"
Write-Host " AD_PASSWORD: $plainPassword"
Write-Host "==============================================================="
Write-Host "Enter these into Deploy-BlueBolt.ps1 when it prompts for the .env values."
Write-Host "Do not paste this password into chat, email, or a ticket system."

<#
------------------------------------------------------------------------------
OPTIONAL LEAST-PRIVILEGE DELEGATION (grant only what's needed, still no admin)
------------------------------------------------------------------------------
Default "Domain Users" read access already covers: users, groups, OUs, sites,
subnets, trusts, computer objects, most of ADRecon's output.

A few specific collectors benefit from small explicit grants instead of an
admin group membership:

  - Replication status (repadmin /showrepl):
      Grant the service account "Manage replication topology" *read-only view*
      is not exposed as a separate right; the safest option is delegating
      "Read" on the NTDS Settings object of each DC, or accept that this one
      check may need to run under an account with delegated DC read access.
      (Domain Admin is NOT required - just explicit Read ACE on the DC's
      NTDS Settings object in AD Sites and Services.)

  - GPO reports (Get-GPO, Get-GPOReport):
      Grant "Read" (not Edit) on Group Policy Objects via Group Policy
      Management Console -> right-click GPO -> Delegation -> Add -> Read.

  - DNS zones/forwarders (Get-DnsServerZone, Get-DnsServerForwarder):
      Add the service account to the built-in "DnsAdmins" group ONLY if the
      client accepts that group's scope, OR run this one collector under a
      delegated read-only DNS management permission on the DNS server.
      DnsAdmins is broader than ideal - flag this trade-off to the client.

  - DHCP servers (Get-DhcpServerInDC):
      Add to built-in "DHCP Users" group (read-only by design) rather than
      DHCP Administrators.

Document whichever of these the client approves in your engagement notes -
don't silently expand the account's rights beyond what's needed for the
reports actually being delivered.
------------------------------------------------------------------------------
#>
