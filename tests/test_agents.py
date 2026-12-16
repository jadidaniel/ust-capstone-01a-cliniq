import csv
import json

import pytest
from fastapi.testclient import TestClient

from app import llm_router, rules, service, store
from app.api import app
from app.config import ROOT
from app.guardrails import Blocked, gateway


def test_agents_talk_then_wait_for_human(gold, ai):
    run = service.start(gold, "CLM-001", wait=True)
    v = service.view(gold, run)
    assert v["status"] == "waiting_for_human" and v["lane"] == "GREEN"
    senders = {m["from"] for m in v["messages"]}
    assert {"Orchestrator", "IntakeAgent", "PolicyRAGAgent", "RiskModel", "ClinicianBriefAgent"} <= senders
    assert not any("Asha" in s or "MEM-001" in s or "1956-02-11" in s for s in ai)


def test_brief_agent_can_ask_policy_agent(gold, monkeypatch):
    from conftest import scripted
    asked = []

    def curious(system, user):
        out = json.loads(scripted(system, user))
        if system.startswith("You are ClinicianBriefAgent") and not asked:
            asked.append(1)
            out["question_for_policy_agent"] = "Is an X-ray required for this procedure?"
        return json.dumps(out)
    monkeypatch.setattr(llm_router, "_claude", curious)
    v = service.view(gold, service.start(gold, "CLM-005", wait=True))
    assert any(m["from"] == "ClinicianBriefAgent" and m["to"] == "PolicyRAGAgent" for m in v["messages"])
    assert v["status"] == "waiting_for_human"


def test_no_ai_means_no_invented_answer(gold, monkeypatch):
    def down(*_):
        raise RuntimeError("down")
    monkeypatch.setattr(llm_router, "_claude", down)
    monkeypatch.setattr(llm_router, "_ollama", down)
    v = service.view(gold, service.start(gold, "CLM-005", wait=True))
    assert v["status"] == "manual_review" and v["brief"] is None


def test_human_decision_resumes_graph(gold, lead):
    run = service.start(gold, "CLM-001", wait=True)
    with pytest.raises(Blocked):  # amount over the reviewer's limit
        service.decide(gold, run, "APPROVE", "ok")
    service.decide(lead, run, "APPROVE", "")
    v = service.view(lead, run)
    assert v["status"] == "decided" and v["messages"][-1]["from"] == "Clinician"
    with pytest.raises(Blocked):
        service.decide(lead, run, "DENY", "again")


def test_api_isolation():
    with TestClient(app) as client:
        def token(u):
            return {"Authorization": "Bearer " + client.post("/login", json={"user": u, "password": gateway.logins()[u]}).json()["token"]}
        gold, silver = token("reviewer_gold"), token("reviewer_silver")
        assert client.get("/claims/CLM-001").status_code == 403           # a bare link gives nothing
        assert client.get("/claims/CLM-001?token=x").status_code == 403
        assert client.get("/claims/CLM-001", headers=gold).status_code == 200
        assert client.get("/claims/CLM-001", headers=silver).status_code == 404
        assert client.post("/claims/CLM-001/run", headers=silver).status_code == 404
        assert all(c["payer"] == "payer_b" for c in client.get("/claims", headers=silver).json())
        run = client.post("/claims/CLM-002/run", headers=gold).json()["run_id"]
        for method, path in (("get", f"/runs/{run}"), ("delete", f"/runs/{run}")):
            assert getattr(client, method)(path, headers=silver).status_code == 404
        assert client.post(f"/runs/{run}/decision", headers=silver, json={"decision": "APPROVE"}).status_code == 404
