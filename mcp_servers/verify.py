"""Compare each server's tool descriptions with the pinned fingerprint. --pin records new ones."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.guardrails import tool_policy  # noqa: E402

PINS = Path(__file__).with_name("pins.json")


def descriptions():
    from mcp_servers import claims_mcp, policy_mcp
    out = {}
    for name, mod in (("claims_db", claims_mcp), ("policy_docs", policy_mcp)):
        out[name] = [{"name": t.name, "description": t.description} for t in asyncio.run(mod.server.list_tools())]
    return out


def verify():
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    for name, tools in descriptions().items():
        tool_policy.verify_mcp(name, tools, pins)


if __name__ == "__main__":
    if "--pin" in sys.argv:
        PINS.write_text(json.dumps({n: tool_policy.tool_fingerprint(t) for n, t in descriptions().items()}, indent=2), encoding="utf-8")
    verify()
    print("MCP servers match their pins")
