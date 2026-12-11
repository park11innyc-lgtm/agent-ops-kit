#!/usr/bin/env python3
"""SessionStart hook: tell the agent about open review findings for the current folder's project.

Maps the session's cwd to a project through settings `projects` ({id: [folders]}, longest match wins).
Prints one line, or nothing when there are no open findings. Never blocks a session start, and never looks clean
when it could not check: a failed check (unreadable settings or ledger, status call failed or timed out) prints a
one-line "status unavailable" notice with its reason instead, and exits 0.
"""
import json, os, subprocess, sys
from pathlib import Path

try:
    cwd = json.load(sys.stdin).get("cwd") or os.getcwd()
except (ValueError, RecursionError, AttributeError):  # no or malformed hook input: fall back to the process cwd
    cwd = os.getcwd()
try:
    here = Path(__file__).resolve().parent
    S = json.load(open(os.environ.get("CODEX_REVIEW_SETTINGS") or here / "settings_v1.json"))
    cwd = os.path.realpath(cwd)
    best, proj = "", None
    for pid, dirs in S.get("projects", {}).items():
        for d in dirs:
            d = os.path.realpath(os.path.expanduser(d))
            if d != "/" and (cwd == d or cwd.startswith(d + os.sep)) and len(d) > len(best):
                best, proj = d, pid
    args = [sys.executable, str(here / "codex_review_v1.py"), "status", "--brief"]
    if proj:
        args += ["--project", proj]
    r = subprocess.run(args, capture_output=True, text=True, timeout=10)
    if r.returncode:
        raise RuntimeError(f"status exited {r.returncode}")
    out = r.stdout.strip()
    if out:
        print(out)
except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, subprocess.SubprocessError) as e:
    # RuntimeError includes RecursionError (settings nested too deep) and the non-zero status raised above
    # the status text is not relayed (it can hold a traceback); the reason names the failure without its content
    why = str(e) if isinstance(e, RuntimeError) else type(e).__name__
    print(f"[codex] review status unavailable ({why}); findings may be open. Run: python3 "
          f"{Path(__file__).resolve().parent / 'codex_review_v1.py'} status")
sys.exit(0)
