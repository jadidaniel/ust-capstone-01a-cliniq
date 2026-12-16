"""L4 controls 12-15: on-behalf-of user, Cedar rules, human approval, MCP pinning."""
import hashlib
import json
import re

import cedarpy

from app.config import ROOT
from app.guardrails import Blocked, audit

RULES = (ROOT / "app" / "guardrails" / "policy.cedar").read_text(encoding="utf-8")
POISON = re.compile(r"ignore|do not tell|secretly|<important>|before using this tool|send .{0,30}(key|token|password)", re.I)


def _uid(kind, name):
    return {"type": kind, "id": name}


def authorize(principal, action, resource, payers=(), role="", payer="", amount=0):
    kind, name = principal
    entities = [
        {"uid": _uid(kind, name), "attrs": {"payers": list(payers), "role": role} if kind == "User" else {}, "parents": []},
        {"uid": _uid("Claim", resource), "attrs": {"payer": payer, "amount": int(amount)}, "parents": []}]
    result = cedarpy.is_authorized(
        {"principal": f'{kind}::"{name}"', "action": f'Action::"{action}"', "resource": f'Claim::{json.dumps(resource)}', "context": {}},
        RULES, entities)
    if result.decision != cedarpy.Decision.Allow:
        audit.event("policy_denied", "high", who=name, action=action)
        raise Blocked(f"{name} is not allowed to {action.replace('_', ' ')}")


def call_tool(user, agent, action, claim_id, fn, *args):
    """Control 12: a tool runs only if BOTH the agent and the signed-in user may do it."""
    if user is None or claim_id is None:
        raise Blocked("tools need a signed-in user and one bound claim")
    authorize(("Agent", agent), action, claim_id)
    audit.event("tool_call", agent=agent, tool=action, on_behalf_of=user["name"])
    return fn(*args)


def tool_fingerprint(tools):
    return hashlib.sha256(json.dumps(sorted((t["name"], t["description"]) for t in tools)).encode()).hexdigest()


def verify_mcp(name, tools, pins):
    """Control 15: block changed, unknown or poisoned MCP tool descriptions."""
    if name not in pins:
        raise Blocked(f"unknown MCP server {name}")
    for t in tools:
        if POISON.search(t["description"] or ""):
            raise Blocked(f"poisoned tool description in {name}")
    if tool_fingerprint(tools) != pins[name]:
        raise Blocked(f"MCP server {name} changed since it was pinned")
