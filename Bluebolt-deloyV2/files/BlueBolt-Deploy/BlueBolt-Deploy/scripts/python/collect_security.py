"""
Collects MFA registration status and risk detections via Microsoft Graph.
Credentials used: App Registration client secret (Read.All application permissions).
Risk detections need an Entra ID P2 licence - a 403 here is expected without one.
"""
import asyncio
import os
import pandas as pd
from graph_client import get_graph_client
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
OUT = os.path.join(os.getenv("DATA_PATH", os.path.join(ROOT, "data")), "raw") + os.sep


async def collect_security():
    client = get_graph_client()
    os.makedirs(OUT, exist_ok=True)

    print("Collecting MFA status...")
    mfa = await client.reports.authentication_methods.users_registered_by_feature.get()
    df_mfa = pd.DataFrame(
        [
            {
                "upn": u.user_principal_name,
                "mfa_registered": u.is_mfa_registered,
                "mfa_capable": u.is_mfa_capable,
            }
            for u in (mfa.value or [])
        ]
    )
    df_mfa.to_csv(OUT + "mfa_status.csv", index=False)
    print(f"Users without MFA: {(df_mfa['mfa_registered'] == False).sum()}")

    print("Collecting risk detections...")
    try:
        risks = await client.identity_protection.risk_detections.get()
        df_r = pd.DataFrame(
            [
                {
                    "user": r.user_display_name,
                    "risk_type": str(r.risk_type),
                    "risk_level": str(r.risk_level),
                    "detected": r.activity_date_time,
                }
                for r in (risks.value or [])
            ]
        )
        df_r.to_csv(OUT + "risk_detections.csv", index=False)
        print(f"Risk detections found: {len(df_r)}")
    except Exception as e:
        print(f"Risk detections skipped (may need P2 licence): {e}")


if __name__ == "__main__":
    asyncio.run(collect_security())
