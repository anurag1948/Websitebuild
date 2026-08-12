"""
Custom on-prem AD MCP server (FastMCP) - exposes live, read-only AD queries to
MCP-aware clients like Claude Desktop.
Credentials used: the read-only svc-bluebolt service account, loaded from
config\.env - never hardcoded here or in the MCP client config.
"""
import os
import json
from fastmcp import FastMCP
from ldap3 import Server, Connection, NTLM, ALL
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
mcp = FastMCP("BlueBolt-AD-Health")


def get_conn():
    srv = Server(os.getenv("AD_SERVER"), get_info=ALL)
    return Connection(
        srv, user=os.getenv("AD_USER"), password=os.getenv("AD_PASSWORD"),
        authentication=NTLM, auto_bind=True,
    )


@mcp.tool()
def get_stale_accounts(days: int = 90) -> str:
    """Return users not logged in for more than N days"""
    conn = get_conn()
    from datetime import datetime, timedelta

    t = datetime.now() - timedelta(days=days)
    ts = int(t.timestamp() * 10_000_000) + 116_444_736_000_000_000
    conn.search(
        os.getenv("AD_BASE_DN"),
        f"(&(objectClass=user)(!(userAccountControl:1.2.840.113556.1.4.803:=2))"
        f"(lastLogonTimestamp<={ts}))",
        attributes=["sAMAccountName", "displayName"],
    )
    users = [{"account": e.sAMAccountName.value, "name": str(e.displayName)} for e in conn.entries]
    return json.dumps({"count": len(users), "sample": users[:10], "message": f"{len(users)} accounts stale > {days} days"})


@mcp.tool()
def get_privileged_group_members() -> str:
    """Return count and members of Domain Admins and other privileged groups"""
    conn = get_conn()
    base = os.getenv("AD_BASE_DN")
    result = {}
    for grp in ["Domain Admins", "Enterprise Admins", "Schema Admins"]:
        conn.search(base, f"(&(objectClass=group)(cn={grp}))", attributes=["member"])
        if conn.entries:
            members = conn.entries[0].member.values
            result[grp] = {
                "count": len(members),
                "members": [m.split(",")[0].replace("CN=", "") for m in members[:10]],
            }
    return json.dumps(result)


@mcp.tool()
def get_domain_controllers() -> str:
    """Return all Domain Controllers and their OS version"""
    conn = get_conn()
    conn.search(
        os.getenv("AD_BASE_DN"),
        "(&(objectClass=computer)(userAccountControl:1.2.840.113556.1.4.803:=8192))",
        attributes=["cn", "operatingSystem"],
    )
    dcs = [{"name": e.cn.value, "os": str(e.operatingSystem)} for e in conn.entries]
    return json.dumps({"count": len(dcs), "domain_controllers": dcs})


@mcp.tool()
def get_ad_health_summary() -> str:
    """Return a quick AD health summary with a risk score"""
    score = 100
    findings = []
    stale = json.loads(get_stale_accounts(90))
    priv = json.loads(get_privileged_group_members())
    dcs_data = json.loads(get_domain_controllers())
    if stale["count"] > 50:
        score -= 20
        findings.append(f"High stale accounts: {stale['count']}")
    da = priv.get("Domain Admins", {}).get("count", 0)
    if da > 10:
        score -= 20
        findings.append(f"Too many Domain Admins: {da}")
    return json.dumps(
        {
            "health_score": score,
            "rating": "Good" if score >= 80 else "Moderate" if score >= 60 else "Critical",
            "stale_accounts": stale["count"],
            "domain_admins": da,
            "dc_count": dcs_data["count"],
            "findings": findings,
        }
    )


if __name__ == "__main__":
    import sys

    if "--transport" in sys.argv and "streamable-http" in sys.argv:
        port = int(os.getenv("MCP_AD_PORT", "8900"))
        print(f"BlueBolt AD MCP Server starting on http://0.0.0.0:{port}/mcp ...")
        print("Reminder: put a reverse proxy with TLS + OAuth in front of this before exposing it beyond localhost.")
        mcp.run(transport="streamable-http", host="0.0.0.0", port=port)
    else:
        print("BlueBolt AD MCP Server starting (stdio, for Claude Desktop)...")
        mcp.run(transport="stdio")
