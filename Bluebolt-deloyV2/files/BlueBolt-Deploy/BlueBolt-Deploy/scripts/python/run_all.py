"""
BlueBolt Identity Sentinel - Master Weekly Collection Script.
Windows Task Scheduler calls this every Monday at 07:00, running as the
read-only service account (see onetime-privileged\Register-ScheduledTask.ps1).

Credentials used: none directly - it shells out to the individual collectors,
each of which uses only the credentials it specifically needs (Graph app
secret, or the read-only AD service account). This script itself never
touches a credential.

Purple Knight, SharpHound/BloodHound CE, and Forest Druid are GUI tools run
manually, monthly, per PREREQUISITES.md - they are intentionally not called
from here. Their output files, once present, are picked up automatically by
report_generator.py on the next run.
"""
import subprocess
import sys
import os
import logging
from datetime import datetime
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))

LOG_DIR = os.path.join(ROOT, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    filename=os.path.join(LOG_DIR, f"run_{datetime.now().strftime('%Y%m%d')}.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

PY = os.path.join(ROOT, "scripts", "python")
PS = os.path.join(ROOT, "scripts", "powershell")


def run_py(script):
    print(f"  {script}...", end=" ", flush=True)
    r = subprocess.run([sys.executable, os.path.join(PY, script)], capture_output=True, text=True)
    ok = r.returncode == 0
    logging.log(logging.INFO if ok else logging.ERROR, ("OK: " if ok else "FAIL: ") + script + (f" | {r.stderr[:300]}" if not ok else ""))
    print("OK" if ok else "FAILED")


def run_ps(script):
    print(f"  {script}...", end=" ", flush=True)
    r = subprocess.run(
        ["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(PS, script)],
        capture_output=True, text=True,
    )
    ok = r.returncode == 0
    logging.log(logging.INFO if ok else logging.ERROR, ("OK: " if ok else "FAIL: ") + script + (f" | {r.stderr[:300]}" if not ok else ""))
    print("OK" if ok else "FAILED")


if __name__ == "__main__":
    print(f"\nBlueBolt collection started: {datetime.now()}")
    logging.info("Collection started")

    print("[1/5] Entra ID via Graph API (App Registration client secret)...")
    run_py("collect_users.py")
    run_py("collect_security.py")

    print("[2/5] On-prem AD basics via LDAP (read-only service account)...")
    run_py("collect_topology.py")
    run_py("collect_full_users.py")
    run_ps("collect_dcs.ps1")

    print("[3/5] Full AD reports coverage (read-only service account + RSAT)...")
    run_ps("collect_forest_domain.ps1")
    run_ps("collect_dns.ps1")
    run_ps("collect_ou_gpo.ps1")
    run_ps("collect_services.ps1")

    print("[4/6] ADRecon full inventory (read-only service account)...")
    run_ps("run_adrecon.ps1")

    print("[5/6] Scoring everything (no credentials - local files only)...")
    run_py("scoring_engine.py")

    print("[6/6] Generating the HTML report (no credentials - local files only)...")
    run_py("report_generator.py")

    print(f"\nComplete: {datetime.now()}")
    print("NOTE: Purple Knight, SharpHound/BloodHound CE, and Forest Druid are run manually, monthly.")
    print(r"Report: %BLUEBOLT_ROOT%\reports\HTML\latest.html")
    logging.info("Collection complete")
