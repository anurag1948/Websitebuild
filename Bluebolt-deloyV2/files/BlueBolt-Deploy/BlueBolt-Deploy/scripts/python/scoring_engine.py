"""
Calculates the 0-100 health score and findings list from collected CSVs.
Credentials used: none - reads local files only.
"""
import os
import json
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
DATA = os.getenv("DATA_PATH", os.path.join(ROOT, "data"))
RAW = os.path.join(DATA, "raw") + os.sep
PROC = os.path.join(DATA, "processed") + os.sep
os.makedirs(PROC, exist_ok=True)


def load(f):
    try:
        return pd.read_csv(RAW + f)
    except Exception:
        return pd.DataFrame()


def load_purpleknight_score():
    """Optional: folds in Purple Knight findings if that monthly report exists."""
    pk_path = RAW + "purpleknight_latest.json"
    if not os.path.exists(pk_path):
        return 0, []
    with open(pk_path) as f:
        data = json.load(f)
    findings = []
    penalty = 0
    for indicator in data.get("Indicators", []):
        if indicator.get("Status") == "Fail":
            sev = indicator.get("Severity", "Medium")
            add = 20 if sev == "Critical" else 10 if sev == "High" else 5
            penalty += add
            findings.append(
                {
                    "severity": sev,
                    "title": indicator.get("Name", ""),
                    "fix": indicator.get("Remediation", "See Purple Knight report"),
                }
            )
    return min(penalty, 40), findings


def calculate_score():
    score = 0
    findings = []
    users = load("users.csv")
    mfa = load("mfa_status.csv")
    repl = load("replication_failures.csv")
    trusts = load("trusts.csv")

    if not users.empty and "stale_90d" in users.columns:
        stale_pct = users["stale_90d"].mean() * 100
        if stale_pct > 15:
            score += 20
            findings.append({"severity": "Critical", "title": f"Excessive stale accounts: {stale_pct:.1f}%",
                              "fix": "Disable accounts inactive for 90+ days."})
        elif stale_pct > 5:
            score += 10
            findings.append({"severity": "High", "title": f"Stale accounts: {stale_pct:.1f}%",
                              "fix": "Review and disable inactive accounts."})

    if not users.empty and "pwd_never_exp" in users.columns:
        pwd_pct = users["pwd_never_exp"].mean() * 100
        if pwd_pct > 10:
            score += 10
            findings.append({"severity": "High", "title": f"Password Never Expires on {pwd_pct:.1f}% of accounts",
                              "fix": "Remove DisablePasswordExpiration flag from affected accounts."})

    if not mfa.empty and "mfa_registered" in mfa.columns:
        no_mfa = (mfa["mfa_registered"] == False).mean() * 100
        if no_mfa > 20:
            score += 15
            findings.append({"severity": "Critical", "title": f"{no_mfa:.1f}% of users have no MFA registered",
                              "fix": "Enforce MFA via Conditional Access policy immediately."})
        elif no_mfa > 5:
            score += 8
            findings.append({"severity": "High", "title": f"{no_mfa:.1f}% of users lack MFA",
                              "fix": "Create MFA enforcement Conditional Access policy."})

    if not repl.empty and len(repl) > 0:
        score += 15
        findings.append({"severity": "Critical", "title": f"{len(repl)} DC replication failure(s) detected",
                          "fix": "Run: repadmin /syncall /AdeP on affected DCs."})

    if not trusts.empty and "sid_filter_off" in trusts.columns:
        risky = trusts["sid_filter_off"].sum()
        if risky > 0:
            score += 20
            findings.append({"severity": "Critical", "title": f"{risky} trust(s) with SID filtering disabled",
                              "fix": "Enable SID filtering on all forest trusts immediately."})

    pk_score, pk_findings = load_purpleknight_score()
    score += pk_score
    findings.extend(pk_findings)

    rating = "Good" if score < 30 else "Moderate" if score < 60 else "Critical"
    output = {
        "score": score,
        "rating": rating,
        "scan_date": datetime.now().isoformat(),
        "total_findings": len(findings),
        "findings": findings,
    }
    with open(PROC + "score.json", "w") as f:
        json.dump(output, f, indent=2)
    pd.DataFrame(findings).to_csv(PROC + "findings.csv", index=False)
    print(f"Health Score: {score}/100  -  {rating}")
    print(f"Total findings: {len(findings)}")


if __name__ == "__main__":
    calculate_score()
