"""FastAPI gateway. Claims are reachable only with a signed-in token, never through a link."""
import json
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import service, store
from app.config import VAR
from app.guardrails import Blocked, audit, gateway
from app.rag import store as rag
from mcp_servers.verify import verify
from ml import model


@asynccontextmanager
async def lifespan(_app):
    import asyncio
    await asyncio.to_thread(verify)  # refuses to start if an MCP tool description changed
    store.seed()
    rag.collection()
    if not model.METRICS.exists():
        model.train()
    gateway.logins()
    yield


app = FastAPI(title="ClinIQ", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(Blocked)
async def blocked(_r: Request, exc: Blocked):
    audit.event("request_blocked", "medium", reason=str(exc))
    return JSONResponse({"error": str(exc)}, status_code=403)


@app.exception_handler(store.NotFound)
async def missing(_r: Request, exc: store.NotFound):
    audit.event("not_found_or_not_permitted", "medium")
    return JSONResponse({"error": str(exc)}, status_code=404)


@app.exception_handler(ValueError)
async def invalid(_r: Request, exc: ValueError):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})
    return response


def current_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise Blocked("sign in first")
    user = gateway.verify(authorization[7:])
    gateway.rate_limit(user["name"])
    return user


class Login(BaseModel):
    user: str = Field(max_length=40)
    password: str = Field(max_length=100)


class Decision(BaseModel):
    decision: str
    reason: str = Field(default="", max_length=1000)


@app.get("/healthz")
def health():
    return {"ok": True}


@app.post("/login")
def login(body: Login):
    return {"token": gateway.login(body.user, body.password)}


@app.get("/claims")
def claims(user=Depends(current_user)):
    return [{k: c.get(k) for k in ("claim_id", "payer", "cpt", "icd10", "amount")} for c in store.list_claims(user)]


@app.get("/claims/{claim_id}")
def claim(claim_id: str, user=Depends(current_user)):
    return store.get_claim(user, claim_id)[0]


@app.post("/claims")
def submit(body: dict, user=Depends(current_user)):
    if len(json.dumps(body)) > 20000:
        raise ValueError("claim is too large")
    return {"claim_id": store.add_claim(user, body)}


@app.post("/claims/{claim_id}/run")
def run(claim_id: str, user=Depends(current_user)):
    return {"run_id": service.start(user, claim_id)}


@app.get("/runs/{run_id}")
def get_run(run_id: str, user=Depends(current_user)):
    return service.view(user, run_id)


@app.post("/runs/{run_id}/decision")
def decide(run_id: str, body: Decision, user=Depends(current_user)):
    service.decide(user, run_id, body.decision, body.reason)
    return {"ok": True}


@app.delete("/runs/{run_id}")
def erase(run_id: str, user=Depends(current_user)):
    service.erase(user, run_id)
    return {"ok": True}


@app.get("/model")
def model_metrics(user=Depends(current_user)):
    return json.loads(model.METRICS.read_text(encoding="utf-8"))


@app.get("/security-events")
def security_events(user=Depends(current_user)):
    if user["role"] != "lead":
        raise Blocked("only the lead may read the security log")
    path = VAR / "security_events.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return [json.loads(x) for x in lines[-200:] if x.strip()]


@app.post("/api/v1/smoke-test")
def smoke(user=Depends(current_user)):
    from app import llm_router
    try:
        reply = llm_router.call_llm("Reply with one JSON object.", 'Reply {"ok": true}')
        return {"ai": reply["provider"]}
    except llm_router.LLMUnavailable as exc:
        return {"ai": None, "why": str(exc)}
