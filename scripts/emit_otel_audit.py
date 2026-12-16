"""PostToolUse hook: record which tool ran (never its content)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from app.guardrails import audit

    audit.event("claude_code_tool", tool=json.load(sys.stdin.buffer).get("tool_name", ""))
except Exception as exc:  # auditing must not break the session, but say so
    print(f"audit hook failed: {type(exc).__name__}", file=sys.stderr)
