"""
Custom Entra ID MCP server (FastMCP) - exposes live, read-only Entra ID / Microsoft
365 queries to any MCP-aware client (Claude Desktop, ChatGPT, Copilot Studio, or the
agentic_advisor.py script in this package).

Credentials used: the App Registration client secret from config\\.env - the same
Read.All application permissions used by the weekly collection scripts. This server
makes live calls to Microsoft Graph at query time; it does not read the CSVs on disk.

Transport:
  Default (no arguments)      -> stdio      - for Claude Desktop / local, single-user use
  --transport streamable-http -> HTTP server - required for ChatGPT and Copilot Studio,
                                   which can only talk to a remote, internet-reachable
                                   MCP endpoint, not a local stdio process. See
                                   BlueBolt_AI_Assistant_Guide.html Step 7 before using
                                   this mode - it needs a reverse proxy with a real TLS
                                   certificate and OAuth in front of it; do not expose it
                                   directly to the internet as-is.
"""
import os
import sys
import json
import asyncio
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from azure.identity import ClientSecretCredential
from msgraph import GraphServiceClient
from fastmcp import FastMCP

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
mcp = FastMCP("BlueBolt-Entra-ID")


def get_client():
    credential = ClientSecretCredential(
        tenant_id=os.getenv("TENANT_ID"),
        client_id=os.getenv("CLIENT_ID"),
        client_secret=os.getenv("CLIENT_SECRET"),
    )
    return GraphServiceClient(credential)


@mcp.tool()
def get_stale_entra_users(days: int = 90) -> str:
    """Return Entra ID users who haven't signed in for more than N days"""

    async def _run():
        client = get_client()
        result = await client.users.get()
        threshold = datetime.now(timezone.utc) - timedelta(days=days)
        stale = []
        for u in result.value:
            last = u.last_sign_in_date_time
            if not last or last < threshold:
                stale.append({"name": u.display_name, "upn": u.user_principal_name, "last_signin": str(last)})
        return json.dumps({"count": len(stale), "sample": stale[:10], "threshold_days": days})

    return asyncio.run(_run())


@mcp.tool()
def get_mfa_gaps() -> str:
    """Return the count and sample of users who do not have MFA registered"""

    async def _run():
        client = get_client()
        mfa = await client.reports.authentication_methods.users_registered_by_feature.get()
        gaps = [
            {"upn": u.user_principal_name, "mfa_capable": u.is_mfa_capable}
            for u in (mfa.value or [])
            if not u.is_mfa_registered
        ]
        return json.dumps({"count": len(gaps), "sample": gaps[:10]})

    return asyncio.run(_run())


@mcp.tool()
def get_risky_users() -> str:
    """Return active Entra ID Protection risk detections (needs Entra ID P2 licence)"""

    async def _run():
        client = get_client()
        try:
            risks = await client.identity_protection.risk_detections.get()
            out = [
                {
                    "user": r.user_display_name,
                    "risk_type": str(r.risk_type),
                    "risk_level": str(r.risk_level),
                    "detected": str(r.activity_date_time),
                }
                for r in (risks.value or [])
            ]
            return json.dumps({"count": len(out), "detections": out[:10]})
        except Exception as e:
            return json.dumps({"error": f"Risk detections unavailable (needs Entra ID P2 licence): {e}"})

    return asyncio.run(_run())


@mcp.tool()
def get_licensed_user_count() -> str:
    """Return counts of licensed vs unlicensed Entra ID users"""

    async def _run():
        client = get_client()
        result = await client.users.get()
        licensed = sum(1 for u in result.value if u.assigned_licenses)
        total = len(result.value)
        return json.dumps({"total": total, "licensed": licensed, "unlicensed": total - licensed})

    return asyncio.run(_run())


@mcp.tool()
def get_entra_health_summary() -> str:
    """Return a quick Entra ID health summary combining stale accounts, MFA gaps, and risk"""
    stale = json.loads(get_stale_entra_users(90))
    mfa = json.loads(get_mfa_gaps())
    risky = json.loads(get_risky_users())
    score = 100
    findings = []
    if stale["count"] > 0:
        pct_note = f"{stale['count']} accounts stale 90+ days"
        score -= min(20, stale["count"] // 5)
        findings.append(pct_note)
    if mfa["count"] > 0:
        score -= min(20, mfa["count"] // 5)
        findings.append(f"{mfa['count']} users without MFA registered")
    if "count" in risky and risky.get("count", 0) > 0:
        score -= 15
        findings.append(f"{risky['count']} active risk detections")
    return json.dumps(
        {
            "health_score": max(score, 0),
            "rating": "Good" if score >= 80 else "Moderate" if score >= 60 else "Critical",
            "findings": findings,
        }
    )


if __name__ == "__main__":
    if "--transport" in sys.argv and "streamable-http" in sys.argv:
        port = int(os.getenv("MCP_ENTRA_PORT", "8901"))
        print(f"BlueBolt Entra ID MCP Server starting on http://0.0.0.0:{port}/mcp ...")
        print("Reminder: put a reverse proxy with TLS + OAuth in front of this before exposing it beyond localhost.")
        mcp.run(transport="streamable-http", host="0.0.0.0", port=port)
    else:
        print("BlueBolt Entra ID MCP Server starting (stdio, for Claude Desktop)...")
        mcp.run(transport="stdio")
