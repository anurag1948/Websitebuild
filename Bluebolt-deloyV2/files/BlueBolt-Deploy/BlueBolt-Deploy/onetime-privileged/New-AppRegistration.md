# One-time, per-client: Entra ID App Registration

**Credentials required: Global Administrator or Privileged Role Administrator + Application Administrator, on the client's Entra tenant.**

This step cannot be packaged into a silent script that a member-server admin runs, because
granting admin consent for the permissions below is, by Microsoft's design, an interactive
action that only a tenant administrator can perform (portal click or an authenticated CLI
session under that admin's own account). There is no lower-privilege way to do this step -
flagging that honestly rather than pretending otherwise.

## Option A - Azure Portal (no code)

1. portal.azure.com -> **App registrations** -> **+ New registration**
2. Name: `BlueBolt-IdentitySentinel`, Supported account types: **Single tenant**, Redirect URI: blank
3. **Certificates & secrets** -> **+ New client secret** -> note the **Value** immediately (shown once)
4. **API permissions** -> **+ Add a permission** -> **Microsoft Graph** -> **Application permissions** -> add:
   - `User.Read.All`
   - `AuditLog.Read.All`
   - `Reports.Read.All`
   - `Directory.Read.All`
   - `SecurityEvents.Read.All`
   - `UserAuthenticationMethod.Read.All`
   - `IdentityRiskyUser.Read.All`
5. Click **Grant admin consent for [tenant]** and confirm - all show green ticks.
6. Record: **Tenant ID**, **Client ID**, **Client Secret**. These go into `Deploy-BlueBolt.ps1`'s prompts, not into any file in this package.

All seven permissions are `*.Read.All` - deliberately no `ReadWrite` scope is ever requested.

## Option B - Azure CLI (still needs the same admin rights, just scripted)

Run this **as the tenant administrator**, interactively signed in - it still requires the
same Global/Privileged Role Administrator rights as Option A, it's just fewer clicks:

```bash
az login --allow-no-subscriptions

APP_ID=$(az ad app create --display-name "BlueBolt-IdentitySentinel" \
  --sign-in-audience AzureADMyOrg --query appId -o tsv)

az ad app credential reset --id $APP_ID --display-name "BlueBolt-2025" --years 2

# Application permission IDs (Microsoft Graph) - Read.All scopes only
for PERM in \
  df021288-bdef-4463-88db-98f22de89214 \
  246dd0d5-5bd0-4def-940b-0421030a5b68 \
  230c1aed-a721-4c5d-9cb4-a90514e508ef \
  7ab1d382-f21e-4acd-a863-ba3e13f7da61 \
  bf394140-e372-4bf9-a898-299cfc7564e5 \
  38d9df27-64da-44fd-b7c5-a6fbac20248f \
  dc5007c0-2d7d-4c42-879c-2dab87571379 ; do
  az ad app permission add --id $APP_ID --api 00000003-0000-0000-c000-000000000000 \
    --api-permissions "$PERM=Role"
done

az ad app permission admin-consent --id $APP_ID
```

Record `$APP_ID`, the tenant ID (`az account show --query tenantId -o tsv`), and the
client secret value returned by `credential reset` - same as Option A.

## What this account can and cannot do

- Can read: users, sign-in reports, MFA registration status, audit logs, directory objects, risk detections (if Entra ID P2 is licensed).
- Cannot: create, modify, or delete anything, reset passwords, or read mailbox/file content.
