# claude_desktop_config.template.json - notes

- `bluebolt-onprem-ad` and `bluebolt-entra-id` both intentionally have **no** `env`
  block: both server scripts already load their credentials from `config\.env` at
  `BLUEBOLT_ROOT` (the AD service account for one, the App Registration client
  secret for the other), so no secret is ever duplicated into this file.
- Both run over **stdio** (a local process Claude Desktop starts and talks to
  directly) - this is why Claude Desktop is the simplest of the three platform
  integrations. ChatGPT and Copilot Studio cannot use a local stdio server at all;
  they need a remote, internet-reachable HTTP server instead - see
  BlueBolt_AI_Assistant_Guide.html Step 7 before attempting either of those.
- Replace `<INSTALL_ROOT>` with the actual path used in `Deploy-BlueBolt.ps1`
  (default `C:\BlueBolt`).
- Copy the finished file to `%APPDATA%\Claude\claude_desktop_config.json`.
