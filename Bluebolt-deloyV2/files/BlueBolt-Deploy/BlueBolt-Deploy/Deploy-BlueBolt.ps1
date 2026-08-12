<#
.SYNOPSIS
    BlueBolt Identity Sentinel - one-shot deployment onto a domain-joined member server.

.DESCRIPTION
    Copies all collection scripts into place, builds config\.env from prompts (no secrets
    are ever hardcoded in this package), installs Python dependencies, registers the
    weekly scheduled task under the LOW-PRIVILEGE service account (never SYSTEM, never
    an admin account), and runs a first test collection.

    This script does NOT create the AD service account or the Azure App Registration.
    Those are one-time, higher-privilege actions performed once per client by someone
    holding Domain Admin / Global Admin rights - see onetime-privileged\ and
    PREREQUISITES.md. Once those exist, this script is all a regular admin on the
    member server needs to run.

.NOTES
    Run as: local Administrator on the target member server.
    Why admin is needed here (and only here):
      - Installing Python via winget if missing
      - Registering the Scheduled Task
      - Granting the service account "Log on as a batch job" right on this one server
    Nothing in this script touches Domain Admin, Enterprise Admin, or Global Admin rights.
#>

[CmdletBinding()]
param(
    [string]$InstallRoot = "C:\BlueBolt",
    [switch]$SkipPythonInstall,
    [switch]$SkipScheduledTask
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Write-Step($msg) { Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Assert-Admin {
    $current = [Security.Principal.WindowsIdentity]::GetCurrent()
    $isAdmin = (New-Object Security.Principal.WindowsPrincipal($current)).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        throw "Run this script from an elevated (Run as Administrator) PowerShell session."
    }
}

Assert-Admin

# ---------------------------------------------------------------------------
Write-Step "1. Creating folder structure at $InstallRoot"
# ---------------------------------------------------------------------------
$folders = @(
    "scripts\python", "scripts\powershell",
    "data\raw", "data\processed",
    "reports\ADRecon", "reports\HTML", "reports\Roadmap",
    "config", "logs", "mcp", "tools"
)
foreach ($f in $folders) {
    New-Item -ItemType Directory -Path (Join-Path $InstallRoot $f) -Force | Out-Null
}

# ---------------------------------------------------------------------------
Write-Step "2. Copying scripts into place"
# ---------------------------------------------------------------------------
Copy-Item "$here\scripts\python\*.py"        (Join-Path $InstallRoot "scripts\python")      -Force
Copy-Item "$here\scripts\powershell\*.ps1"   (Join-Path $InstallRoot "scripts\powershell")  -Force
Copy-Item "$here\mcp\*.py"                   (Join-Path $InstallRoot "mcp")                  -Force
Copy-Item "$here\mcp\*.md"                   (Join-Path $InstallRoot "mcp")                  -Force

# ---------------------------------------------------------------------------
Write-Step "3. Setting BLUEBOLT_ROOT (per-machine, no admin secrets stored here)"
# ---------------------------------------------------------------------------
# All scripts read this instead of a hardcoded C:\BlueBolt path, so the package
# is reusable at any install location on any server.
[Environment]::SetEnvironmentVariable("BLUEBOLT_ROOT", $InstallRoot, "Machine")
$env:BLUEBOLT_ROOT = $InstallRoot

# ---------------------------------------------------------------------------
Write-Step "4. Building config\.env"
# ---------------------------------------------------------------------------
$envPath = Join-Path $InstallRoot "config\.env"
if (Test-Path $envPath) {
    Write-Host "config\.env already exists - leaving it as-is. Delete it first to re-run this prompt."
} else {
    Write-Host "Enter the values captured during the one-time PREREQUISITES steps."
    Write-Host "(Nothing typed here is displayed on screen for secrets, and nothing is logged.)`n"

    $tenantId     = Read-Host "Entra Tenant ID"
    $clientId     = Read-Host "App Registration Client ID"
    $clientSecret = Read-Host "App Registration Client Secret" -AsSecureString
    $adServer     = Read-Host "AD server (e.g. ldaps://dc01.yourdomain.com:636)"
    $adUser       = Read-Host "Read-only AD service account (DOMAIN\svc-bluebolt)"
    $adPassword   = Read-Host "Service account password" -AsSecureString
    $adBaseDn     = Read-Host "AD base DN (e.g. DC=yourdomain,DC=com)"
    $anthropicKey = Read-Host "Anthropic API key (optional - only needed for the Agentic AI roadmap generator, press Enter to skip)" -AsSecureString

    function ConvertFrom-Secure($sec) {
        [Runtime.InteropServices.Marshal]::PtrToStringAuto(
            [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    }

    $lines = @(
        "TENANT_ID=$tenantId"
        "CLIENT_ID=$clientId"
        "CLIENT_SECRET=$(ConvertFrom-Secure $clientSecret)"
        "AD_SERVER=$adServer"
        "AD_USER=$adUser"
        "AD_PASSWORD=$(ConvertFrom-Secure $adPassword)"
        "AD_BASE_DN=$adBaseDn"
        "DATA_PATH=$InstallRoot\data"
        "BLOODHOUND_PASS="
        "ANTHROPIC_API_KEY=$(ConvertFrom-Secure $anthropicKey)"
    )
    Set-Content -Path $envPath -Value $lines -Encoding UTF8

    # Lock the file down: only SYSTEM, local Administrators, and the service
    # account itself can read it.
    icacls $envPath /inheritance:r | Out-Null
    icacls $envPath /grant:r "SYSTEM:(R)" "BUILTIN\Administrators:(R)" "$adUser:(R)" | Out-Null

    Write-Host "config\.env created and access-restricted." -ForegroundColor Green
}

# ---------------------------------------------------------------------------
Write-Step "5. Python runtime and packages"
# ---------------------------------------------------------------------------
$pythonOk = $null -ne (Get-Command python -ErrorAction SilentlyContinue)
if (-not $pythonOk -and -not $SkipPythonInstall) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "Python not found - installing via winget..."
        winget install -e --id Python.Python.3.11 --accept-source-agreements --accept-package-agreements
    } else {
        throw "Python not found and winget is unavailable. Install Python 3.11 manually from python.org, tick 'Add to PATH', then re-run this script."
    }
}
Write-Host "Installing required Python packages..."
python -m pip install --quiet --upgrade pip
python -m pip install --quiet ldap3 msgraph-sdk azure-identity pandas requests python-dotenv fastmcp anthropic

# ---------------------------------------------------------------------------
Write-Step "6. Registering the weekly scheduled task (runs as the read-only service account)"
# ---------------------------------------------------------------------------
if (-not $SkipScheduledTask) {
    $envLines = Get-Content $envPath
    $adUserLine = ($envLines | Where-Object { $_ -like "AD_USER=*" }) -replace "AD_USER=", ""
    $taskCred = Get-Credential -UserName $adUserLine -Message "Re-enter the service account password to register the scheduled task (needed once, not stored by this step)"

    & "$here\onetime-privileged\Register-ScheduledTask.ps1" -InstallRoot $InstallRoot -Credential $taskCred
} else {
    Write-Host "Skipped scheduled task registration (-SkipScheduledTask)."
}

# ---------------------------------------------------------------------------
Write-Step "7. Running a first test collection"
# ---------------------------------------------------------------------------
Write-Host "This runs under YOUR current session for the test only. Scheduled runs use the service account."
python "$InstallRoot\scripts\python\run_all.py"

Write-Host "`nDeployment complete." -ForegroundColor Green
Write-Host "Report generated at: $InstallRoot\reports\HTML\latest.html"
Write-Host "Opening it now..."
Start-Process (Join-Path $InstallRoot "reports\HTML\latest.html")
Write-Host "Remaining manual/monthly items (Purple Knight, BloodHound CE, Forest Druid) are documented in DEPLOYMENT-STEPS.md."
