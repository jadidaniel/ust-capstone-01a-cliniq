"""Tests use a scripted stand-in for the AI so they are repeatable. It is never used by the app."""
import json
import os
import re
import tempfile

os.environ["CLINIQ_VAR"] = tempfile.mkdtemp()
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["LOCAL_ONLY"] = ""
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"

import pytest  # noqa: E402

from app import llm_router, store  # noqa: E402
from app.guardrails import gateway  # noqa: E402


def scripted(system, user):
    agent = re.match(r"You are (\w+)", system).group(1)
    cites = re.findall(r'cite="([^"]+)"', user)
    if agent == "Orchestrator":
        first = re.search(r"may choose now: (\w+)", user).group(1)
        return json.dumps({"next": first, "message": "Please do your review step for this claim."})
    if agent == "IntakeAgent":
        return json.dumps({"message": "Claim received for review.", "urgency": "standard", "search_query": "required documents for this procedure"})
    if agent == "PolicyRAGAgent":
        return json.dumps({"message": "Policy rules found " + " ".join(cites), "citations": cites})
    return json.dumps({"summary": "Draft for clinician review of the claim.", "missing": [], "confidence": 0.8,
                       "criteria": [{"criterion": "Required documents", "status": "met", "evidence": "claim documents", "citation": cites[0]}],
                       "question_for_policy_agent": "", "message": "Brief is ready for the clinician."})


@pytest.fixture(autouse=True)
def ai(monkeypatch):
    seen = []

    def fake(system, user):
        seen.append(system + user)
        return scripted(system, user)
    monkeypatch.setattr(llm_router, "_claude", fake)
    llm_router._breaker.update(fails=0, open_until=0.0)
    gateway._hits.clear()
    gateway._fails.clear()
    store.seed()
    return seen


@pytest.fixture
def gold():
    return {"name": "reviewer_gold", **gateway.USERS["reviewer_gold"]}


@pytest.fixture
def silver():
    return {"name": "reviewer_silver", **gateway.USERS["reviewer_silver"]}


@pytest.fixture
def lead():
    return {"name": "lead", **gateway.USERS["lead"]}
