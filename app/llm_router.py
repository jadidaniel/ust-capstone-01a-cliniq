"""Claude first, Ollama if Claude fails, with a circuit breaker. No canned replies."""
import os
import time

import httpx

from app import config
from app.guardrails import audit, gateway, sandbox


class LLMUnavailable(Exception):
    pass


_breaker = {"fails": 0, "open_until": 0.0}


def _claude(system, user):
    from anthropic import Anthropic

    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    sandbox.allowed_url("https://api.anthropic.com")
    reply = Anthropic(timeout=45.0, max_retries=1, base_url="https://api.anthropic.com").messages.create(
        model=config.CLAUDE_MODEL, max_tokens=2000, system=system, messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in reply.content if b.type == "text").strip()


def _ollama(system, user):
    r = httpx.post(sandbox.allowed_url(config.OLLAMA_URL), timeout=300.0, trust_env=False, json={
        "model": config.OLLAMA_MODEL, "stream": False, "format": "json", "options": {"temperature": 0.1},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    r.raise_for_status()
    return r.json()["message"]["content"].strip()


def call_llm(system, user):
    errors = []
    use_claude = not gateway.local_only() and time.time() >= _breaker["open_until"]
    for name, fn in ([("claude", _claude)] if use_claude else []) + [("ollama", _ollama)]:
        try:
            with audit.tracer.start_as_current_span("llm_call") as span:
                span.set_attribute("provider", name)
                text = fn(system, user)
            if not text:
                raise RuntimeError("empty reply")
            if name == "claude":
                _breaker["fails"] = 0
            return {"provider": name, "text": text}
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {str(exc)[:160]}")
            if name == "claude":
                _breaker["fails"] += 1
                if _breaker["fails"] >= 3:
                    _breaker.update(fails=0, open_until=time.time() + 60)
                    audit.event("circuit_open", "medium")
    raise LLMUnavailable("; ".join(errors) or "no AI provider")
