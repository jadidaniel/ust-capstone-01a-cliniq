"""L1 controls 1-3: sign-in with scoped tokens, rate and budget limits, private endpoint mode."""
import hashlib
import hmac
import json
import os
import secrets
import time

import jwt

from app.config import VAR
from app.guardrails import Blocked

USERS = {  # ReBAC tuples: which payer each person may work on
    "reviewer_gold": {"role": "reviewer", "payers": ["payer_a"]},
    "reviewer_silver": {"role": "reviewer", "payers": ["payer_b"]},
    "lead": {"role": "lead", "payers": ["payer_a", "payer_b"]},
}
RPM = int(os.getenv("RATE_LIMIT_PER_MINUTE", "240"))
DAILY_TOKENS = int(os.getenv("DAILY_TOKEN_BUDGET", "400000"))
_hits, _spend, _fails = {}, {}, {}


def _secret_file(name, make):
    path = VAR / name
    if not path.exists():
        path.write_text(make(), encoding="utf-8")
    return path.read_text(encoding="utf-8")


def logins():
    """Random demo passwords, created on first start."""
    return json.loads(_secret_file("demo_logins.json",
                                   lambda: json.dumps({u: secrets.token_urlsafe(9) for u in USERS}, indent=2)))


def _key():
    return _secret_file("jwt.key", lambda: secrets.token_hex(32))


def login(user, password):
    """Local stand-in for an OIDC provider."""
    if _fails.get(user, 0) >= 5:
        raise Blocked("account locked after 5 wrong passwords; restart the server")
    expected = logins().get(user, secrets.token_hex(8))
    if not hmac.compare_digest(hashlib.sha256(password.encode()).digest(), hashlib.sha256(expected.encode()).digest()):
        _fails[user] = _fails.get(user, 0) + 1
        raise Blocked("wrong user or password")
    _fails.pop(user, None)
    return jwt.encode({"sub": user, "scope": "claims", "exp": int(time.time()) + 3600}, _key(), algorithm="HS256")


def verify(token):
    try:
        data = jwt.decode(token, _key(), algorithms=["HS256"], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        raise Blocked("sign in again")
    if data["sub"] not in USERS:
        raise Blocked("unknown user")
    return {"name": data["sub"], **USERS[data["sub"]]}


def rate_limit(user):
    now = time.time()
    _hits[user] = [t for t in _hits.get(user, []) if now - t < 60] + [now]
    if len(_hits[user]) > RPM:
        raise Blocked("too many requests, wait a minute")


def spend(user, characters):
    day = (user, time.strftime("%Y-%m-%d"))
    _spend[day] = _spend.get(day, 0) + characters // 4
    if _spend[day] > DAILY_TOKENS:
        raise Blocked("daily AI budget used up")


def local_only():
    """Control 3: keep every AI call on this computer."""
    return os.getenv("LOCAL_ONLY", "").lower() in ("1", "true", "yes")
