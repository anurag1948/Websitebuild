"""
Full user account report (enabled/disabled/locked/password status) via LDAP.
Credentials used: the read-only svc-bluebolt domain user.
"""
import os
from ldap3 import Server, Connection, NTLM, ALL, SUBTREE
import pandas as pd
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
OUT = os.path.join(os.getenv("DATA_PATH", os.path.join(ROOT, "data")), "raw") + os.sep
BASE = os.getenv("AD_BASE_DN")

srv = Server(os.getenv("AD_SERVER"), get_info=ALL)
conn = Connection(
    srv,
    user=os.getenv("AD_USER"),
    password=os.getenv("AD_PASSWORD"),
    authentication=NTLM,
    auto_bind=True,
)

conn.search(
    BASE,
    "(objectClass=user)",
    SUBTREE,
    attributes=[
        "sAMAccountName", "displayName", "mail", "department", "title", "manager",
        "lastLogonTimestamp", "pwdLastSet", "userAccountControl", "memberOf",
        "whenCreated", "distinguishedName",
    ],
)

threshold_90 = datetime.now(timezone.utc) - timedelta(days=90)
rows = []
for e in conn.entries:
    uac = int(str(e.userAccountControl or 0))
    last = e.lastLogonTimestamp.value if e.lastLogonTimestamp else None
    pwd = e.pwdLastSet.value if e.pwdLastSet else None
    rows.append(
        {
            "username": str(e.sAMAccountName),
            "display_name": str(e.displayName),
            "email": str(e.mail),
            "department": str(e.department),
            "enabled": not bool(uac & 2),
            "locked_out": bool(uac & 16),
            "pwd_never_expires": bool(uac & 65536),
            "pwd_not_required": bool(uac & 32),
            "must_change_pwd": bool(uac & 8388608),
            "last_logon": last,
            "stale_90d": last < threshold_90 if last else True,
            "password_age_days": (datetime.now(timezone.utc) - pwd).days if pwd else None,
            "created": str(e.whenCreated),
            "group_count": len(e.memberOf) if e.memberOf else 0,
        }
    )

df = pd.DataFrame(rows)
os.makedirs(OUT, exist_ok=True)
df.to_csv(OUT + "full_users.csv", index=False)
df[df.enabled == True].to_csv(OUT + "users_enabled.csv", index=False)
df[df.enabled == False].to_csv(OUT + "users_disabled.csv", index=False)
df[df.locked_out == True].to_csv(OUT + "users_locked.csv", index=False)
df[df.pwd_never_expires == True].to_csv(OUT + "users_pwd_never_expires.csv", index=False)
df[df.must_change_pwd == True].to_csv(OUT + "users_must_change_pwd.csv", index=False)
print(
    f"Users: {len(df)} total | Enabled:{df.enabled.sum()} | "
    f"Locked:{df.locked_out.sum()} | PwdNeverExp:{df.pwd_never_expires.sum()}"
)
