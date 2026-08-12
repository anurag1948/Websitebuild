"""
Collects AD sites, site links, subnets, and trust relationships via LDAP.
Credentials used: the read-only svc-bluebolt domain user (standard Domain Users
read access - no special delegation needed for this data).
"""
import os
from ldap3 import Server, Connection, NTLM, ALL, SUBTREE
import pandas as pd
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
OUT = os.path.join(os.getenv("DATA_PATH", os.path.join(ROOT, "data")), "raw") + os.sep
BASE = os.getenv("AD_BASE_DN")
CONF = f"CN=Configuration,{BASE}"
os.makedirs(OUT, exist_ok=True)

srv = Server(os.getenv("AD_SERVER"), get_info=ALL)
conn = Connection(
    srv,
    user=os.getenv("AD_USER"),
    password=os.getenv("AD_PASSWORD"),
    authentication=NTLM,
    auto_bind=True,
)


def q(base, flt, attrs):
    conn.search(base, flt, SUBTREE, attributes=attrs)
    return [e.entry_attributes_as_dict for e in conn.entries]


pd.DataFrame(q(f"CN=Sites,{CONF}", "(objectClass=site)", ["cn", "description"])).to_csv(
    OUT + "sites.csv", index=False
)

pd.DataFrame(
    q(
        f"CN=IP,CN=Inter-Site Transports,CN=Sites,{CONF}",
        "(objectClass=siteLink)",
        ["cn", "cost", "replInterval", "siteList"],
    )
).to_csv(OUT + "site_links.csv", index=False)

df_s = pd.DataFrame(q(f"CN=Subnets,CN=Sites,{CONF}", "(objectClass=subnet)", ["cn", "siteObject"]))
if not df_s.empty:
    df_s["unmapped"] = df_s["siteObject"].isnull()
df_s.to_csv(OUT + "subnets.csv", index=False)

df_t = pd.DataFrame(
    q(BASE, "(objectClass=trustedDomain)", ["cn", "trustDirection", "trustType", "trustAttributes"])
)
if not df_t.empty:
    df_t["sid_filter_off"] = ~(df_t["trustAttributes"].fillna(0).astype(int) & 64).astype(bool)
df_t.to_csv(OUT + "trusts.csv", index=False)

unmapped = df_s["unmapped"].sum() if not df_s.empty else 0
sid_risk = df_t["sid_filter_off"].sum() if not df_t.empty else 0
print(
    f"Sites: {len(pd.read_csv(OUT + 'sites.csv'))} | "
    f"Subnets: {len(df_s)} ({unmapped} unmapped) | Trusts: {len(df_t)} ({sid_risk} risky)"
)
