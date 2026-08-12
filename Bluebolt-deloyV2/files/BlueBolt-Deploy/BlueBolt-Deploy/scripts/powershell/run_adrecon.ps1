<#
Runs ADRecon (GPL, from GitHub) and produces the full Excel/CSV inventory.
Credentials used: read-only service account - ADRecon needs no admin rights, it runs
as a standard domain user.

ADRecon.ps1 itself is NOT bundled in this package (it's a third-party GPL project -
downloaded fresh from its source rather than redistributed, so you always get the
current version and stay clear of redistribution questions). This script downloads
it once if missing.
#>
param(
    [string]$Root         = $(if ($env:BLUEBOLT_ROOT) { $env:BLUEBOLT_ROOT } else { "C:\BlueBolt" }),
    [string]$OutputDir    = $(Join-Path $Root "reports\ADRecon"),
    [string]$ADReconDir   = $(Join-Path $Root "tools\ADRecon"),
    [string]$DCName       = $env:USERDNSDOMAIN
)

if (-not (Test-Path (Join-Path $ADReconDir "ADRecon.ps1"))) {
    Write-Host "ADRecon not found locally - downloading from GitHub (adrecon/ADRecon, GPL)..."
    New-Item -ItemType Directory -Path $ADReconDir -Force | Out-Null
    $zipPath = Join-Path $env:TEMP "ADRecon.zip"
    Invoke-WebRequest -Uri "https://github.com/adrecon/ADRecon/archive/refs/heads/master.zip" -OutFile $zipPath
    Expand-Archive -Path $zipPath -DestinationPath $env:TEMP -Force
    Copy-Item "$env:TEMP\ADRecon-master\*" $ADReconDir -Recurse -Force
    Remove-Item $zipPath -Force
    Unblock-File (Join-Path $ADReconDir "ADRecon.ps1")
}

$date = Get-Date -Format "yyyy-MM-dd"
$dir  = Join-Path $OutputDir $date
New-Item -ItemType Directory -Path $dir -Force | Out-Null

Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process -Force
& (Join-Path $ADReconDir "ADRecon.ps1") -DomainController $DCName -OutputDir $dir `
    -OutputType Excel,CSV -DormantTimeSpan 90 -PassMaxAge 365 -Log

Write-Host "ADRecon complete. Report at: $dir"
