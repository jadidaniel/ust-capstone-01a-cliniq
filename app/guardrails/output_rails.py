"""L6 controls 18-23: DLP, link filter, groundedness, canary, schema and encoding, AI label."""
import html
import json
import re
import secrets

from app.guardrails.input_rails import LINK, PII

CANARY = "CNRY-" + secrets.token_hex(6)
CODE = re.compile(r"\b([A-TV-Z]\d\d\.\d{1,4}|\d{5})\b")
CITE = re.compile(r"\[[A-Za-z_]+#\d+\]")
DECIDES = re.compile(r"\b(claim|request) (is|has been) (approved|denied|rejected)\b|\bI (approve|deny|reject)\b", re.I)
LABEL = "AI-generated. A clinician must verify before acting."


def problems(text, grounding, cites, claim_id=""):
    """grounding: the claim and policy text the agent was given. cites: citations it may use."""
    found = []
    if CANARY in text:
        found.append("canary leaked")
    if any(re.search(p, text) for k, p in PII.items() if k != "DOB") or re.search(PII["DOB"], CODE.sub("", text)):
        found.append("private data or secret in output")
    if LINK.search(text):
        found.append("link in output")
    codes = set(CODE.findall(text)) - set(CODE.findall(grounding))
    if codes:
        found.append("codes not found in the claim or policy: " + ", ".join(sorted(codes)))
    if set(CITE.findall(text)) - set(cites):
        found.append("citation that was never retrieved")
    if DECIDES.search(text):
        found.append("AI tried to make the decision")
    if set(re.findall(r"CLM-[\w-]+", text)) - {claim_id}:
        found.append("mentions another claim")
    return found


def parse_json(text, required):
    """Control 22: strict shape. required = {key: type}."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError("reply was not JSON")
    data = json.loads(match.group(0))
    for key, kind in required.items():
        if not isinstance(data.get(key), kind):
            raise ValueError(f"field {key} is missing or has the wrong type")
    return data


def encode(value):
    if isinstance(value, str):
        return html.escape(value, quote=False).replace("&lt;", "<").replace("&gt;", ">") if re.fullmatch(r"[^<]*(<[A-Z]+_\d+>[^<]*)*", value) else html.escape(value)
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value
