# BlueBolt Identity Sentinel — Deployment Package

A single package that turns the 34-step build guide into: two one-time,
per-client privileged setup steps, then a repeatable, minimum-rights deploy
onto any domain-joined member server.

**Start here → `DEPLOYMENT-STEPS.md`** for the exact sequence and the
credentials each step uses.

## Folder structure

```
BlueBolt-Deploy/
├── Deploy-BlueBolt.ps1              ← run this on each member server
├── DEPLOYMENT-STEPS.md              ← step-by-step + credentials per step
├── requirements.txt
├── config/
│   └── .env.template                ← shape reference only; Deploy-BlueBolt.ps1 builds the real one
├── scripts/
│   ├── python/                      ← Entra ID (Graph) + on-prem AD (LDAP) collectors, scoring engine
│   └── powershell/                  ← DC health, DNS, GPO, services collectors, ADRecon wrapper
├── mcp/
│   ├── ad_mcp_server.py             ← custom on-prem AD MCP server
│   └── claude_desktop_config.template.json
└── onetime-privileged/
    ├── New-AppRegistration.md       ← Global Admin, once per client
    ├── New-ServiceAccount.ps1       ← Domain Admin, once per client
    └── Register-ScheduledTask.ps1   ← called by Deploy-BlueBolt.ps1
```

## Least-privilege model at a glance

| Credential | Rights level | Used for | How often |
|---|---|---|---|
| Global/Privileged Role Admin | Tenant-wide (admin) | Grant Graph API consent | Once per client |
| Domain Admin | Domain-wide (admin) | Create the `svc-bluebolt` account | Once per client |
| Local Administrator (member server) | Single server (admin) | Install Python, register scheduled task | Once per server |
| App Registration client secret | Read.All Graph scopes only | All Entra ID collection | Every run, no admin |
| `svc-bluebolt` domain account | Standard Domain User (+ a few optional narrow read delegations) | All on-prem AD collection | Every run, no admin |

Everything that runs on a weekly schedule runs as a standard, unprivileged
domain user or an app-only Graph credential scoped to read-only. The only
admin-level rights used anywhere are the two one-time setup actions and the
one-time-per-server install.

## What's intentionally not bundled

Purple Knight, SharpHound/BloodHound CE, and Forest Druid installers are not
included — they're downloaded fresh from their vendors at deploy/run time
(scripted where possible) rather than redistributed, to stay clear of their
own licensing. Power BI publishing needs one interactive sign-in per client
the first time; after that, scheduled refresh is unattended. See
`DEPLOYMENT-STEPS.md` for exactly where each of these fits in.
