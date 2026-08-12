"""
Generates the single self-contained HTML report that replaces the Power BI
dashboard - no Power BI licence, no cloud publish step, no client-side
software required to view it beyond a web browser.

Credentials used: none - reads local files only, same as scoring_engine.py.

Output: reports/HTML/BlueBolt_Report_<YYYY-MM-DD>.html AND reports/HTML/latest.html
(latest.html is overwritten every run so there's always one stable link to send).
"""
import os
import json
from datetime import datetime
import pandas as pd
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
DATA = os.getenv("DATA_PATH", os.path.join(ROOT, "data"))
RAW = os.path.join(DATA, "raw") + os.sep
PROC = os.path.join(DATA, "processed") + os.sep
REPORT_DIR = os.path.join(ROOT, "reports", "HTML")
os.makedirs(REPORT_DIR, exist_ok=True)


def load_csv(name):
    try:
        return pd.read_csv(RAW + name)
    except Exception:
        return pd.DataFrame()


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default if default is not None else {}


def rows_html(df, cols, limit=None, flag_col=None, flag_true_class="flag-red"):
    """Render a DataFrame as <tr> rows, optionally showing only `limit` rows
    and colour-flagging a boolean column."""
    if df.empty:
        return '<tr><td colspan="99" style="color:#999">No data collected for this category.</td></tr>'
    view = df.head(limit) if limit else df
    out = []
    for _, r in view.iterrows():
        cells = []
        for c in cols:
            val = r.get(c, "")
            cls = ""
            if flag_col and c == flag_col:
                cls = f' class="{flag_true_class}"' if bool(val) else ' class="flag-green"'
            cells.append(f"<td{cls}>{val}</td>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(out)


def sev_pill(sev):
    sev = str(sev)
    cls = {"Critical": "pill-critical", "High": "pill-high", "Medium": "pill-medium"}.get(sev, "pill-medium")
    return f'<span class="pill {cls}">{sev}</span>'


def build_report():
    score_data = load_json(PROC + "score.json", {"score": 0, "rating": "Unknown", "findings": [], "total_findings": 0})
    findings = score_data.get("findings", [])

    users = load_csv("users.csv")
    mfa = load_csv("mfa_status.csv")
    full_users = load_csv("full_users.csv")
    dcs = load_csv("dcs.csv")
    repl = load_csv("replication_failures.csv")
    trusts = load_csv("trusts.csv")
    fsmo = load_csv("fsmo_roles.csv")
    forest = load_csv("forest_details.csv")
    domain = load_csv("domain_details.csv")
    dns_zones = load_csv("dns_zones.csv")
    dns_stale = load_csv("dns_stale_records.csv")
    gpos = load_csv("gpos.csv")
    ous = load_csv("ous.csv")
    priv = load_csv("privileged_group_members.csv")
    pk = load_json(RAW + "purpleknight_latest.json", None)
    bh = load_json(RAW + "bloodhound_summary.json", None)

    total_users = len(users) if not users.empty else len(full_users)
    stale_pct = round(users["stale_90d"].mean() * 100, 1) if "stale_90d" in users.columns and not users.empty else 0
    pwd_pct = round(users["pwd_never_exp"].mean() * 100, 1) if "pwd_never_exp" in users.columns and not users.empty else 0
    no_mfa_pct = round((mfa["mfa_registered"] == False).mean() * 100, 1) if "mfa_registered" in mfa.columns and not mfa.empty else 0

    findings_rows = "\n".join(
        f'<tr data-sev="{f.get("severity","")}"><td>{sev_pill(f.get("severity",""))}</td>'
        f'<td>{f.get("title","")}</td><td>{f.get("fix","")}</td></tr>'
        for f in findings
    ) or '<tr><td colspan="3" style="color:#2e7d32">No findings this run.</td></tr>'

    exec_findings_rows = "\n".join(
        f'<tr><td>{sev_pill(f.get("severity",""))}</td><td>{f.get("title","")}</td><td>{f.get("fix","")}</td></tr>'
        for f in findings[:6]
    ) or '<tr><td colspan="3" style="color:#2e7d32">No findings this run.</td></tr>'

    n_critical = sum(1 for f in findings if f.get("severity") == "Critical")

    pk_html = ""
    if pk:
        pk_rows = "\n".join(
            f'<tr><td>{sev_pill(i.get("Severity",""))}</td><td>{i.get("Name","")}</td>'
            f'<td>{i.get("MitreId","")}</td><td>{i.get("Remediation","")}</td></tr>'
            for i in pk.get("Indicators", []) if i.get("Status") == "Fail"
        )
        pk_html = f"""
        <div class="kpi-row">
          <div class="card kpi"><div class="v high">{pk.get("OverallScore","-")}</div><div class="l">Purple Knight Score /100</div></div>
          <div class="card kpi"><div class="v crit">{len([i for i in pk.get("Indicators",[]) if i.get("Status")=="Fail"])}</div><div class="l">Failed Indicators</div></div>
        </div>
        <div class="panel"><div class="panel-title">Failed indicators</div>
        <table class="datagrid"><tr><th>Severity</th><th>Indicator</th><th>MITRE</th><th>Remediation</th></tr>{pk_rows}</table></div>
        """
    else:
        pk_html = '<div class="panel"><div class="panel-title">Purple Knight</div><div style="padding:16px;color:#999;font-size:12px">No Purple Knight scan found yet. Run it per the monthly checklist, export JSON to data\\raw\\purpleknight_latest.json, and re-run this report - it will appear automatically next time.</div></div>'

    bh_html = ""
    if bh:
        bh_html = f"""
        <div class="kpi-row">
          <div class="card kpi"><div class="v high">{bh.get("kerberoastable","-")}</div><div class="l">Kerberoastable Accounts</div></div>
          <div class="card kpi"><div class="v high">{bh.get("asrep_roastable","-")}</div><div class="l">AS-REP Roastable Accounts</div></div>
        </div>
        """
    else:
        bh_html = '<div class="panel"><div class="panel-title">Attack Paths</div><div style="padding:16px;color:#999;font-size:12px">No BloodHound CE data found yet. Run SharpHound + BloodHound CE per the monthly checklist, then bloodhound_query.py, and re-run this report.</div></div>'

    domain_name = domain.iloc[0]["DomainName"] if not domain.empty and "DomainName" in domain.columns else os.getenv("AD_BASE_DN", "your-domain")

    html = HTML_TEMPLATE.format(
        domain_name=domain_name,
        scan_date=score_data.get("scan_date", datetime.now().isoformat())[:19].replace("T", " "),
        score=score_data.get("score", 0),
        rating=score_data.get("rating", "Unknown"),
        rating_class="crit" if score_data.get("rating") == "Critical" else ("high" if score_data.get("rating") == "Moderate" else "ok"),
        total_findings=score_data.get("total_findings", len(findings)),
        n_critical=n_critical,
        total_users=total_users,
        n_dcs=len(dcs),
        exec_findings_rows=exec_findings_rows,
        findings_rows=findings_rows,
        stale_pct=stale_pct,
        pwd_pct=pwd_pct,
        no_mfa_pct=no_mfa_pct,
        user_rows=rows_html(full_users if not full_users.empty else users,
                             ["username" if "username" in full_users.columns else "name",
                              "email" if "email" in full_users.columns else "upn",
                              "enabled", "stale_90d" if "stale_90d" in (full_users.columns if not full_users.empty else users.columns) else "enabled"],
                             limit=25),
        dc_rows=rows_html(dcs, ["Name", "Site", "IPv4Address", "OperatingSystem", "IsGlobalCatalog", "Enabled"]),
        repl_rows=rows_html(repl, ["DC", "Failures", "Detail"]),
        fsmo_rows=rows_html(fsmo, ["Role", "Holder"]),
        trust_rows=rows_html(trusts, list(trusts.columns) if not trusts.empty else ["cn", "trustDirection", "trustType"]),
        dns_rows=rows_html(dns_zones, ["ZoneName", "ZoneType", "DynamicUpdate", "IsReverseLookupZone"]),
        n_dns_stale=len(dns_stale),
        gpo_rows=rows_html(gpos, ["DisplayName", "GpoStatus", "CreationTime"], limit=20),
        n_ous=len(ous),
        priv_rows=rows_html(priv, ["Group", "Member", "Name", "Type"], limit=30),
        purpleknight_section=pk_html,
        attackpaths_section=bh_html,
        generated_at=datetime.now().strftime("%a %d %b %Y, %H:%M"),
    )

    dated_path = os.path.join(REPORT_DIR, f"BlueBolt_Report_{datetime.now().strftime('%Y-%m-%d')}.html")
    latest_path = os.path.join(REPORT_DIR, "latest.html")
    with open(dated_path, "w", encoding="utf-8") as f:
        f.write(html)
    with open(latest_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"HTML report written: {dated_path}")
    print(f"Stable link (overwritten each run): {latest_path}")


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{domain_name} — Identity Health Report</title>
<style>
* {{ box-sizing: border-box; }}
body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #eef0f3; color: #201f1e; }}
.topbar {{ background: #000048; color: white; height: 52px; display: flex; align-items: center; justify-content: space-between; padding: 0 20px; }}
.topbar .brand {{ font-size: 14px; font-weight: 600; }}
.topbar .meta {{ font-size: 12px; opacity: 0.8; }}
.shell {{ display: flex; min-height: calc(100vh - 52px); }}
.nav {{ width: 210px; background: #fff; border-right: 1px solid #dfe1e6; padding: 12px 0; flex-shrink: 0; }}
.nav button {{ display: block; width: 100%; text-align: left; background: none; border: none; padding: 10px 18px; font-size: 13px; color: #323130; cursor: pointer; border-left: 3px solid transparent; }}
.nav button:hover {{ background: #f3f2f1; }}
.nav button.active {{ background: #eef2ff; border-left-color: #000048; color: #000048; font-weight: 600; }}
.canvas {{ flex: 1; padding: 22px 26px; }}
.page {{ display: none; }}
.page.active {{ display: block; }}
.page-title {{ font-size: 18px; font-weight: 700; color: #000048; margin: 0 0 2px; }}
.page-sub {{ font-size: 12px; color: #6b6a68; margin: 0 0 18px; }}
.kpi-row {{ display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 18px; }}
.card {{ background: white; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); padding: 16px 18px; }}
.kpi {{ flex: 1; min-width: 140px; text-align: center; }}
.kpi .v {{ font-size: 32px; font-weight: 800; line-height: 1; }}
.kpi .v.crit {{ color: #c62828; }} .kpi .v.high {{ color: #e65100; }} .kpi .v.ok {{ color: #2e7d32; }} .kpi .v.neutral {{ color: #000048; }}
.kpi .l {{ font-size: 11px; color: #6b6a68; text-transform: uppercase; margin-top: 6px; }}
.panel {{ background: white; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); padding: 4px 0 8px; margin-bottom: 16px; }}
.panel-title {{ font-size: 12px; font-weight: 700; padding: 12px 18px 8px; border-bottom: 1px solid #f1f0ef; }}
table.datagrid {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
table.datagrid th {{ text-align: left; padding: 8px 18px; font-size: 10.5px; color: #6b6a68; text-transform: uppercase; border-bottom: 1px solid #f1f0ef; background: #fafafa; }}
table.datagrid td {{ padding: 8px 18px; border-bottom: 1px solid #f6f5f4; }}
.flag-red {{ color: #c62828; font-weight: 600; }} .flag-green {{ color: #2e7d32; font-weight: 600; }}
.pill {{ padding: 2px 10px; border-radius: 10px; font-size: 10.5px; font-weight: 700; }}
.pill-critical {{ background: #fdeaea; color: #c62828; }} .pill-high {{ background: #fff2e0; color: #e65100; }} .pill-medium {{ background: #f3e8fb; color: #8e24aa; }}
.footer-note {{ font-size: 11px; color: #9a9a9a; text-align: center; padding: 14px 0 4px; }}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">BlueBolt Identity Sentinel — {domain_name}</div>
  <div class="meta">Generated: {generated_at} | Scan: {scan_date}</div>
</div>
<div class="shell">
  <div class="nav" id="nav">
    <button class="active" data-page="p1">1. Executive Summary</button>
    <button data-page="p2">2. User Audit</button>
    <button data-page="p3">3. Findings</button>
    <button data-page="p4">4. DC Health</button>
    <button data-page="p5">5. Forest &amp; Domain</button>
    <button data-page="p6">6. DNS Health</button>
    <button data-page="p7">7. GPO &amp; OU Audit</button>
    <button data-page="p8">8. Privileged Access</button>
    <button data-page="p9">9. Purple Knight</button>
    <button data-page="p10">10. Attack Paths</button>
  </div>
  <div class="canvas">
    <div class="page active" id="p1">
      <div class="page-title">Executive Summary</div>
      <div class="page-sub">Overall identity health for {domain_name}</div>
      <div class="kpi-row">
        <div class="card kpi"><div class="v {rating_class}">{score}</div><div class="l">Health Score</div></div>
        <div class="card kpi"><div class="v {rating_class}">{rating}</div><div class="l">Rating</div></div>
        <div class="card kpi"><div class="v high">{total_findings}</div><div class="l">Total Findings</div></div>
        <div class="card kpi"><div class="v crit">{n_critical}</div><div class="l">Critical</div></div>
        <div class="card kpi"><div class="v neutral">{total_users}</div><div class="l">Users</div></div>
        <div class="card kpi"><div class="v neutral">{n_dcs}</div><div class="l">Domain Controllers</div></div>
      </div>
      <div class="panel"><div class="panel-title">Top findings</div>
      <table class="datagrid"><tr><th>Severity</th><th>Finding</th><th>Fix</th></tr>{exec_findings_rows}</table></div>
    </div>
    <div class="page" id="p2">
      <div class="page-title">User Audit</div>
      <div class="page-sub">Stale: {stale_pct}% | Pwd Never Expires: {pwd_pct}% | No MFA: {no_mfa_pct}%</div>
      <div class="panel"><div class="panel-title">Users (sample, up to 25 rows)</div>
      <table class="datagrid"><tr><th>Username</th><th>Email</th><th>Enabled</th><th>Stale</th></tr>{user_rows}</table></div>
    </div>
    <div class="page" id="p3">
      <div class="page-title">Findings</div>
      <div class="page-sub">All findings behind this week's score</div>
      <div class="panel"><table class="datagrid" id="findingsTable"><tr><th>Severity</th><th>Finding</th><th>Fix</th></tr>{findings_rows}</table></div>
    </div>
    <div class="page" id="p4">
      <div class="page-title">DC Health</div>
      <div class="panel"><div class="panel-title">Domain Controllers</div>
      <table class="datagrid"><tr><th>Name</th><th>Site</th><th>IPv4</th><th>OS</th><th>GC</th><th>Enabled</th></tr>{dc_rows}</table></div>
      <div class="panel"><div class="panel-title">Replication Failures</div>
      <table class="datagrid"><tr><th>DC</th><th>Failures</th><th>Detail</th></tr>{repl_rows}</table></div>
    </div>
    <div class="page" id="p5">
      <div class="page-title">Forest &amp; Domain</div>
      <div class="panel"><div class="panel-title">FSMO Role Holders</div>
      <table class="datagrid"><tr><th>Role</th><th>Holder</th></tr>{fsmo_rows}</table></div>
      <div class="panel"><div class="panel-title">Trusts</div>
      <table class="datagrid">{trust_rows}</table></div>
    </div>
    <div class="page" id="p6">
      <div class="page-title">DNS Health</div>
      <div class="page-sub">Stale records: {n_dns_stale}</div>
      <div class="panel"><table class="datagrid"><tr><th>Zone</th><th>Type</th><th>Dynamic Update</th><th>Reverse</th></tr>{dns_rows}</table></div>
    </div>
    <div class="page" id="p7">
      <div class="page-title">GPO &amp; OU Audit</div>
      <div class="page-sub">OUs: {n_ous}</div>
      <div class="panel"><table class="datagrid"><tr><th>Display Name</th><th>Status</th><th>Created</th></tr>{gpo_rows}</table></div>
    </div>
    <div class="page" id="p8">
      <div class="page-title">Privileged Access</div>
      <div class="panel"><table class="datagrid"><tr><th>Group</th><th>Member</th><th>Name</th><th>Type</th></tr>{priv_rows}</table></div>
    </div>
    <div class="page" id="p9">
      <div class="page-title">Purple Knight</div>
      {purpleknight_section}
    </div>
    <div class="page" id="p10">
      <div class="page-title">Attack Paths</div>
      {attackpaths_section}
    </div>
    <div class="footer-note">Generated locally by BlueBolt Identity Sentinel — no cloud service, no licence required to view this file.</div>
  </div>
</div>
<script>
document.querySelectorAll('#nav button').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('#nav button').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.page).classList.add('active');
  }});
}});
</script>
</body>
</html>"""


if __name__ == "__main__":
    build_report()
