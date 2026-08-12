"""
Queries BloodHound CE's local API for Kerberoastable / AS-REP roastable counts.
Credentials used: the BloodHound CE local admin login (BLOODHOUND_PASS in .env) -
this is a credential for the BloodHound CE web app itself, unrelated to AD rights.
Run this after SharpHound data has been uploaded into BloodHound CE for the month.
"""
import os
import json
import requests
import pandas as pd
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
OUT = os.path.join(os.getenv("DATA_PATH", os.path.join(ROOT, "data")), "raw") + os.sep
BH_URL = os.getenv("BLOODHOUND_URL", "http://localhost:8080")
BH_USER = os.getenv("BLOODHOUND_USER", "admin")
BH_PASS = os.getenv("BLOODHOUND_PASS", "")

if not BH_PASS:
    raise SystemExit("Set BLOODHOUND_PASS in config\\.env before running this script.")


def get_token():
    r = requests.post(
        f"{BH_URL}/api/v2/login",
        json={"login_method": "secret", "username": BH_USER, "secret": BH_PASS},
    )
    r.raise_for_status()
    return r.json()["data"]["session_token"]


def cypher(token, q):
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    return requests.post(f"{BH_URL}/api/v2/graphs/cypher", headers=h, json={"query": q}).json()


if __name__ == "__main__":
    token = get_token()
    kerb = cypher(token, "MATCH (u:User {hasspn:true,enabled:true}) RETURN u.name as user, u.admincount as is_admin")
    asrep = cypher(token, "MATCH (u:User {dontreqpreauth:true,enabled:true}) RETURN u.name as user")

    findings = {
        "kerberoastable": len(kerb.get("data", {}).get("nodes", [])),
        "asrep_roastable": len(asrep.get("data", {}).get("nodes", [])),
    }
    os.makedirs(OUT, exist_ok=True)
    with open(OUT + "bloodhound_summary.json", "w") as f:
        json.dump(findings, f, indent=2)
    pd.DataFrame(kerb.get("data", {}).get("nodes", [])).to_csv(OUT + "bloodhound_kerberoastable.csv", index=False)
    print(f"BloodHound: Kerberoastable={findings['kerberoastable']}, AS-REP={findings['asrep_roastable']}")
