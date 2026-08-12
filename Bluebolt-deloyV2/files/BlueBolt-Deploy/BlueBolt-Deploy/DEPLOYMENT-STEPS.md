# BlueBolt Identity Sentinel — Deployment Steps

Two categories of step:

- **Steps A1–A2: one-time, per client.** Need real privilege. Done once, ever, per client — not once per server.
- **Steps B1–B4: per-server, minimum rights.** This is what you run every time you deploy to a new member server. Everything here uses local Administrator on that one box at most — nothing touches Domain Admin or Global Admin.

---

## A1 — Create the Entra ID App Registration *(once per client)*

**Credentials used:** Global Administrator / Privileged Role Administrator on the client's Entra tenant.
**Why this level:** granting admin consent for API permissions is, by Microsoft's design, restricted to tenant administrators. No workaround exists.
**Where:** `onetime-privileged\New-AppRegistration.md`
**Output you keep:** Tenant ID, Client ID, Client Secret — write these down, you'll type them into Step B3.

## A2 — Create the read-only AD service account `svc-bluebolt` *(once per client)*

**Credentials used:** Domain Admin (or delegated "Create User objects" on the target OU).
**Why this level:** creating any AD object needs that specific right; there's no way around it for object creation itself. The account this creates is a standard, non-privileged domain user — it is not added to any admin group.
**Where:** `onetime-privileged\New-ServiceAccount.ps1`

```powershell
.\New-ServiceAccount.ps1 -Domain "yourdomain.com" -ServiceAccountOU "OU=ServiceAccounts,DC=yourdomain,DC=com"
```

**Output you keep:** the username and the generated password shown once on screen — write these down, you'll type them into Step B3.

*Optional, same step:* review the "OPTIONAL LEAST-PRIVILEGE DELEGATION" block at the bottom of that script and grant only the specific read delegations (GPO read, DNS/DHCP read groups) the client has approved. Skipping this just means the GPO/DNS/DHCP collectors return partial data — everything else still works.

---

## B1 — Copy the package to the target member server

**Credentials used:** none yet — just file copy.
Copy the whole `BlueBolt-Deploy` folder to the server (USB, network share, or however you move files into this environment).

## B2 — Open an elevated PowerShell session on the member server

**Credentials used:** local Administrator on this one server.
**Why this level:** the next step installs Python (if missing) and registers a scheduled task — both need local admin on the box they run on. This is not a domain-wide right.

## B3 — Run the deployment script

```powershell
cd C:\path\to\BlueBolt-Deploy
.\Deploy-BlueBolt.ps1
```

You'll be prompted for (nothing is echoed to screen for secrets, nothing is logged):
- Tenant ID, Client ID, Client Secret — from Step A1
- AD server, service account username, service account password, base DN — from Step A2

**Credentials used by the script itself:**
- Local Administrator (you, running it) — to install Python if needed and register the scheduled task.
- The service account credential — only to register the scheduled task under it, and only held in memory for that one operation.

**What it does, in order:** creates the folder structure → copies scripts → writes `config\.env` (access-restricted to SYSTEM, local Admins, and the service account only) → installs Python + packages → registers the weekly scheduled task **running as the read-only service account, not SYSTEM, not an admin** → runs one test collection under your own session.

## B4 — Confirm it worked

**Credentials used:** none — just checking output.
- `C:\BlueBolt\logs\run_<date>.log` — should show `OK` for every collector.
- `C:\BlueBolt\data\processed\score.json` — should contain a score and findings list.
- Task Scheduler → confirm `BlueBolt-IdentitySentinel-Weekly` exists and is set to run as the service account.

**Repeat B1–B4 for every additional member server** — none of it touches Step A1/A2 again.

---

## Monthly manual steps (not part of the automated package — GUI tools, per vendor licensing)

These stay manual regardless of packaging, because they're third-party GUI installers with their own licence terms:

| Tool | Credentials used | Notes |
|---|---|---|
| Purple Knight | Domain user (read-only) to run the scan | Download fresh from Semperis each time — not redistributed in this package |
| SharpHound → BloodHound CE | Domain user (read-only) for SharpHound; local BloodHound CE login for the API query | BloodHound CE needs Docker — confirm the target server can run it, or run it on a separate collection box |
| Forest Druid | Domain user (read-only) | Same as Purple Knight — download fresh each time |
| Power BI Desktop / publish | Your own Power BI account (Pro if sharing) | First publish per client needs an interactive sign-in — can't be scripted |

If you'd like, I can also script the *silent install* of Purple Knight/Forest Druid installers and the Docker Compose bring-up for BloodHound CE — that part is scriptable, it's just the licence-driven download step and the first interactive login that can't be.
