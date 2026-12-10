#!/usr/bin/env python3
"""Stop the 201st look-up helper dispatch in one session.

Runs before Agent (and Task, its older name). It counts dispatches of the look-up helpers
(org-lookup, evidence-finder, org-classifier) per session and blocks the call once the
session has already sent LOOKUP_CAP of them (default 200; it was 20, then 100, both raised on 2026-12-09 at Ramsey's request
because the code route needs an API key the workspace does not have). A larger run goes
through code:
`analysis.one_pass run` or `python -m lookup` (decision 2026-12-07). Each helper's reply
lands in the chat, so a long helper run fills the context and forces compactions; the code
route costs the same per case and keeps the chat small.

The count lives in the system temp folder, one file per session id, so a new session starts
at zero. Set LOOKUP_CAP in the environment to change the limit. It does not see agents
started from a Workflow script, and it counts a dispatch the person then declines. A dispatch
whose prompt points at the invented eval cases (`.claude/skills/run-evals/cases/`) is not a
look-up and is neither counted nor blocked.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HELPERS = {"org-lookup", "evidence-finder", "org-classifier"}
DEFAULT_CAP = 200
EVAL_CASES = ".claude/skills/run-evals/cases/"

try:
    payload = json.load(sys.stdin)
except ValueError:
    sys.exit(0)

if payload.get("tool_name") not in ("Agent", "Task"):
    sys.exit(0)
tool_input = payload.get("tool_input") or {}
kind = tool_input.get("subagent_type") or ""
if kind not in HELPERS:
    sys.exit(0)
# The invented eval cases are not look-ups: /run-evals sends 9 helper cases a run, 27 in three.
if EVAL_CASES in str(tool_input.get("prompt") or ""):
    sys.exit(0)

cap = int(os.environ.get("LOOKUP_CAP") or DEFAULT_CAP)
session = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or "none"))[:80]
state = Path(os.environ.get("LOOKUP_CAP_DIR") or Path(tempfile.gettempdir()) / "ti-lookup-cap")
state.mkdir(parents=True, exist_ok=True)
counter = state / f"{session}.json"
try:
    sent = int(json.loads(counter.read_text()).get("sent", 0))
except (OSError, ValueError):
    sent = 0

if sent >= cap:
    print(
        f"Blocked: this session has already dispatched {sent} look-up helpers (the cap is "
        f"{cap}). Run the rest through code: from the study folder, "
        "`PYTHONPATH=src:../src uv run python -I -m analysis.one_pass run <keys.json>` "
        "(or `python -m lookup` for the three-step route). It checks quotes, skips held "
        "keys, resumes, and logs cost. Ask the researcher before a paid run over 20 cases.",
        file=sys.stderr,
    )
    sys.exit(2)
counter.write_text(json.dumps({"sent": sent + 1}))
sys.exit(0)
