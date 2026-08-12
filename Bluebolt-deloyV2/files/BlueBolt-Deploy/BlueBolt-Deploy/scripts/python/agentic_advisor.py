"""
BlueBolt Agentic Advisor - an AI agent that autonomously investigates the collected
data (calling the same functions the MCP servers expose), prioritizes risks, and
writes a plain-English remediation roadmap - the "AgenticAI" layer of BlueBolt.

What makes this "agentic" rather than just "a report": instead of a fixed template
filling in numbers (that's what scoring_engine.py + report_generator.py already do),
this script hands an LLM a set of tools and lets it decide which ones to call, in
what order, and how many times, to build its own understanding of the environment
before it writes anything - the same way a human consultant would poke around before
writing a findings memo, rather than reading numbers off a script.

Credentials used:
  - Anthropic API key (ANTHROPIC_API_KEY in config\\.env) - this is a SEPARATE
    credential from everything else in BlueBolt; it authenticates to Anthropic's
    API, not to AD or Entra ID. No AD/Entra credential is used directly by this
    script - it reaches AD/Entra data only indirectly, by calling the read-only
    functions already defined in ad_mcp_server.py / entra_mcp_server.py, which use
    their own credentials from config\\.env exactly as they do when run standalone.

Output: reports\\Roadmap\\BlueBolt_Remediation_Roadmap_<date>.html
"""
import os
import sys
import json
from datetime import datetime
from dotenv import load_dotenv

ROOT = os.environ.get("BLUEBOLT_ROOT", r"C:\BlueBolt")
load_dotenv(os.path.join(ROOT, "config", ".env"))
sys.path.insert(0, os.path.join(ROOT, "mcp"))

DATA = os.getenv("DATA_PATH", os.path.join(ROOT, "data"))
PROC = os.path.join(DATA, "processed") + os.sep
REPORT_DIR = os.path.join(ROOT, "reports", "Roadmap")
os.makedirs(REPORT_DIR, exist_ok=True)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not ANTHROPIC_API_KEY:
    raise SystemExit(
        "Set ANTHROPIC_API_KEY in config\\.env before running the agentic advisor.\n"
        "This is a separate credential from AD/Entra ID - get one at console.anthropic.com."
    )

from anthropic import Anthropic  # noqa: E402

client = Anthropic(api_key=ANTHROPIC_API_KEY)

# ---------------------------------------------------------------------------
# Tools the agent is allowed to call - thin wrappers around the exact same
# functions the MCP servers expose, imported directly rather than over stdio
# so this script has no extra moving parts to run standalone.
# ---------------------------------------------------------------------------
TOOLS = [
    {
        "name": "get_stale_entra_users",
        "description": "Get Entra ID users who haven't signed in for more than N days",
        "input_schema": {"type": "object", "properties": {"days": {"type": "integer"}}},
    },
    {
        "name": "get_mfa_gaps",
        "description": "Get the count and sample of Entra ID users without MFA registered",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_risky_users",
        "description": "Get active Entra ID Protection risk detections",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_stale_accounts",
        "description": "Get on-prem AD users not logged in for more than N days",
        "input_schema": {"type": "object", "properties": {"days": {"type": "integer"}}},
    },
    {
        "name": "get_privileged_group_members",
        "description": "Get members of Domain Admins, Enterprise Admins, Schema Admins",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_domain_controllers",
        "description": "Get all on-prem Domain Controllers and their OS version",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_latest_score",
        "description": "Read the current score.json (already-computed weekly score and findings) for context",
        "input_schema": {"type": "object", "properties": {}},
    },
]


def call_tool(name, tool_input):
    """Dispatch a tool call to the real underlying function."""
    try:
        if name == "read_latest_score":
            with open(PROC + "score.json") as f:
                return f.read()
        if name in ("get_stale_entra_users", "get_mfa_gaps", "get_risky_users"):
            import entra_mcp_server as e
            fn = getattr(e, name)
            return fn(**tool_input) if tool_input else fn()
        if name in ("get_stale_accounts", "get_privileged_group_members", "get_domain_controllers"):
            import ad_mcp_server as a
            fn = getattr(a, name)
            return fn(**tool_input) if tool_input else fn()
        return json.dumps({"error": f"Unknown tool: {name}"})
    except Exception as ex:
        return json.dumps({"error": str(ex)})


SYSTEM_PROMPT = """You are the BlueBolt Agentic Advisor, an identity security analyst.
You have tools to query live Entra ID and on-prem Active Directory data, and to read
the already-computed weekly score. Investigate the environment using these tools -
call several of them, in whatever order makes sense, to build a real understanding
before you conclude anything. Do not just restate score.json; cross-reference it
against live tool calls to see whether anything has changed or needs more detail.

When you have enough information, write a remediation roadmap as HTML fragments
(not a full document - just the inner content) with these sections, in this order:
1. A one-paragraph plain-English summary of overall risk, written for a non-technical
   stakeholder - no jargon.
2. A prioritized action list, ranked by risk-reduction-per-effort, not just severity -
   explain briefly why each is prioritized where it is.
3. A 30/60/90-day roadmap grouping the actions into three time horizons.
Use <h3>, <p>, <ol>, <li>, <strong> tags only - no <html>, <head>, or <body> tags,
no inline styles, no markdown. Be concrete: cite the actual numbers you found via
tool calls, not generic advice."""


def run_agent():
    messages = [
        {
            "role": "user",
            "content": (
                "Investigate this environment's identity security posture and produce "
                "the remediation roadmap described in your instructions."
            ),
        }
    ]

    print("BlueBolt Agentic Advisor starting investigation...")
    for turn in range(8):  # hard cap - an agent that hasn't concluded in 8 turns should stop, not loop forever
        response = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        if response.stop_reason != "tool_use":
            final_text = "".join(b.text for b in response.content if b.type == "text")
            print(f"Investigation complete after {turn + 1} reasoning turn(s).")
            return final_text

        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  -> calling tool: {block.name}({block.input})")
                result = call_tool(block.name, block.input)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})
        messages.append({"role": "user", "content": tool_results})

    return "<p>Investigation did not conclude within the turn limit - re-run, or raise the cap in agentic_advisor.py.</p>"


HTML_WRAPPER = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>BlueBolt Remediation Roadmap</title>
<style>
body {{ font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; padding: 0 20px; color: #201f1e; line-height: 1.6; }}
.header {{ background: #000048; color: white; padding: 20px 24px; border-radius: 8px; margin-bottom: 24px; }}
h3 {{ color: #000048; margin-top: 28px; }}
.meta {{ font-size: 12px; color: #888; margin-bottom: 24px; }}
</style></head>
<body>
<div class="header"><h1 style="margin:0;font-size:20px">BlueBolt Agentic Advisor — Remediation Roadmap</h1></div>
<div class="meta">Generated {generated_at} by an autonomous investigation over live AD + Entra ID data</div>
{body}
</body></html>"""


if __name__ == "__main__":
    roadmap_body = run_agent()
    html = HTML_WRAPPER.format(generated_at=datetime.now().strftime("%a %d %b %Y, %H:%M"), body=roadmap_body)
    out_path = os.path.join(REPORT_DIR, f"BlueBolt_Remediation_Roadmap_{datetime.now().strftime('%Y-%m-%d')}.html")
    latest_path = os.path.join(REPORT_DIR, "latest.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    with open(latest_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Roadmap written: {out_path}")
