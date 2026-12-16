"""Runs the agent graph for one claim and applies the human decision."""
import json
import secrets
import threading

from langgraph.types import Command

from app import rules, store
from app.agents import graph
from app.guardrails import Blocked, audit, gateway, input_rails, output_rails, rag_rails, tool_policy
from app.llm_router import LLMUnavailable

GRAPH = graph.build()
RUNS = {}
MEMORY = rag_rails.Memory()
_lock = threading.Lock()


def _config(run_id, user):
    return {"configurable": {"thread_id": run_id, "user": user}, "recursion_limit": 40}


def initial_state(user, claim_id):
    claim, history = store.get_claim(user, claim_id)
    ref = store.reference()
    lane, findings, flags = rules.check(claim, ref, history)
    safe, vault, security = input_rails.prepare(claim, [m["name"] for m in ref["members"].values()])
    if security:
        audit.event("input_rail", "high", claim=claim_id, findings=security)
        findings = findings + security
        lane = "YELLOW" if lane == "GREEN" else lane
    numbers = {k: claim[k] for k in ("cpt", "amount", "prior_claims_30d", "days_enrolled") if k in claim}
    state = {"claim_id": claim_id, "payer": claim["payer"], "safe": safe, "findings": findings, "security": security,
             "flags": flags, "lane": lane, "features_claim": numbers, "messages": []}
    return state, vault


def _execute(run_id, user, payload):
    run = RUNS[run_id]
    try:
        with audit.tracer.start_as_current_span("claim_run"):
            GRAPH.invoke(payload, _config(run_id, user))
        snapshot = GRAPH.get_state(_config(run_id, user))
        run["status"] = "waiting_for_human" if snapshot.next else "decided"
        if snapshot.values.get("brief"):
            MEMORY.write(run_id, snapshot.values["brief"], validated=True)
    except (LLMUnavailable, graph.AgentFailed, Blocked) as exc:
        run["status"], run["error"] = "manual_review", str(exc)
        audit.event("manual_review", "medium", claim=run["claim_id"], reason=type(exc).__name__)
    except Exception as exc:  # never leave a run stuck
        run["status"], run["error"] = "manual_review", f"internal error: {type(exc).__name__}"
        audit.event("run_error", "high", error=type(exc).__name__)


def start(user, claim_id, wait=False):
    gateway.rate_limit(user["name"] + ":run")
    state, vault = initial_state(user, claim_id)
    with _lock:
        if any(r["claim_id"] == claim_id and r["status"] == "running" for r in RUNS.values()):
            raise Blocked("this claim is already being processed")
        run_id = secrets.token_urlsafe(12)
        RUNS[run_id] = {"claim_id": claim_id, "payer": state["payer"], "status": "running", "error": "",
                        "vault": vault, "initial": state}
    if wait:
        _execute(run_id, user, state)
    else:
        threading.Thread(target=_execute, args=(run_id, user, state), daemon=True).start()
    return run_id


def _owned(user, run_id):
    run = RUNS.get(run_id)
    if not run or run["payer"] not in user["payers"]:
        raise store.NotFound("run not found")
    return run


def view(user, run_id):
    run = _owned(user, run_id)
    values = GRAPH.get_state(_config(run_id, user)).values or run["initial"]
    restore = run["vault"].restore  # real values go back only to an authorised reviewer

    def shown(v):
        if isinstance(v, str):
            return restore(v)
        if isinstance(v, list):
            return [shown(x) for x in v]
        if isinstance(v, dict):
            return {k: shown(x) for k, x in v.items()}
        return v

    return {"run_id": run_id, "claim_id": run["claim_id"], "status": run["status"], "error": run["error"],
            "lane": values.get("lane"), "findings": values.get("findings", []), "risk": values.get("risk"),
            "messages": shown(values.get("messages", [])), "brief": shown(values.get("brief")),
            "sources": [c["cite"] for c in values.get("clauses", [])], "sent_to_ai": values.get("safe"),
            "label": output_rails.LABEL}


def decide(user, run_id, decision, reason):
    run = _owned(user, run_id)
    action = {"APPROVE": "approve", "DENY": "deny", "REQUEST INFO": "request_info"}.get(decision)
    if not action:
        raise ValueError("unknown decision")
    claim, _ = store.get_claim(user, run["claim_id"])
    amount = claim.get("amount", 0)
    tool_policy.authorize(("User", user["name"]), action, run["claim_id"], user["payers"], user["role"],
                          run["payer"], amount if isinstance(amount, (int, float)) else 0)
    with _lock:
        if run["status"] not in ("waiting_for_human", "manual_review"):
            raise Blocked("this run is not waiting for a decision")
        lane = view(user, run_id)["lane"]
        if (decision != "APPROVE" or lane != "GREEN" or run["status"] == "manual_review") and not reason.strip():
            raise ValueError("a reason is required")
        paused = run["status"] == "waiting_for_human"
        run["status"] = "deciding"
    record = {"decision": decision, "reason": reason.strip(), "by": user["name"]}
    if paused:
        GRAPH.invoke(Command(resume=record), _config(run_id, user))
    run["status"] = "decided"
    audit.event("human_decision", claim=run["claim_id"], decision=decision, by=user["name"], lane=lane)


def erase(user, run_id):
    _owned(user, run_id)
    MEMORY.erase(run_id)
    GRAPH.checkpointer.delete_thread(run_id)
    RUNS.pop(run_id, None)
    audit.event("erasure", run=run_id, by=user["name"])
