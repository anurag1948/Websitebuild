"""
Collects Entra ID user data via Microsoft Graph.
Credentials used: App Registration client secret (Read.All application permissions).
"""
import asyncio
import os
import pandas as pd
from datetime import datetime, timedelta, timezone
from graph_client import get_graph_client
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
OUT = os.path.join(os.getenv("DATA_PATH", os.path.join(ROOT, "data")), "raw") + os.sep


async def collect_users():
    client = get_graph_client()
    print("Collecting users from Entra ID...")
    result = await client.users.get()
    threshold = datetime.now(timezone.utc) - timedelta(days=90)
    rows = []
    for u in result.value:
        last = u.last_sign_in_date_time
        rows.append(
            {
                "name": u.display_name,
                "upn": u.user_principal_name,
                "enabled": u.account_enabled,
                "last_signin": last,
                "stale_90d": last < threshold if last else True,
                "pwd_never_exp": "DisablePasswordExpiration" in (u.password_policies or ""),
                "licensed": bool(u.assigned_licenses),
                "department": u.department,
            }
        )
    df = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    df.to_csv(OUT + "users.csv", index=False)
    print(f"Saved {len(df)} users.")
    print(f"Stale accounts (90+ days): {df['stale_90d'].sum()}")
    print(f"Password never expires:    {df['pwd_never_exp'].sum()}")


if __name__ == "__main__":
    asyncio.run(collect_users())
