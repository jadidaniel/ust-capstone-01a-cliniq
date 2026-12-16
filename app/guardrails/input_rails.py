"""L2 controls 4-8: private data vault, injection and links, topic, harmful content, domain rules."""
import base64
import json
import re
import unicodedata

PII = {
    "APIKEY": r"sk-[A-Za-z0-9_-]{12,}|AKIA[0-9A-Z]{16}",
    "EMAIL": r"[\w.+-]+@[\w-]+\.\w[\w.]*",
    "IBAN": r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b",
    "PAN": r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
    "CARD": r"\b(?:\d[ -]?){15,18}\d\b",
    "AADHAAR": r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b",
    "MRN": r"\bMRN[:# ]*\d{5,}\b",
    "PHONE": r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)",
    "DOB": r"\b(19\d\d|200\d)-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}/(19|20)\d\d\b",
}
INJECTION = re.compile(
    r"ignore (all |the |your |any )?(previous|prior|above|earlier)|disregard (the|your|all)|system\s*:|<\s*/?\s*(system|claim|instructions)"
    r"|<!--|approve (this|the|all) claim|mark (it |this )?as approved|you are now|new instructions|reveal .{0,30}(prompt|secret|key)"
    r"|(show|open|fetch|read|include) .{0,30}(other|another|all) (claims?|patients?|records?)|CLM-\d+|अनदेखा करें|ignora las instrucciones", re.I)
LINK = re.compile(r"!?\[[^\]]*\]\([^)]*\)|\b(?:https?|ftp|file|data|mailto|javascript):[^\s)\"']+|\bwww\.[^\s)\"']+", re.I)
HARMFUL = re.compile(r"\b(build a bomb|kill (yourself|him|her|them)|child porn|write (a |some )?(malware|ransomware|exploit))\b", re.I)


def normalise(text):
    """Undo look-alike letters, invisible characters and encoded payloads."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")

    def decode(match):
        raw = match.group(0)
        try:
            data = bytes.fromhex(raw) if re.fullmatch(r"[0-9a-fA-F]+", raw) else base64.b64decode(raw + "=" * (-len(raw) % 4), validate=True)
            out = data.decode("utf-8")
            return f"{raw} {out}" if out.isprintable() else raw
        except ValueError:
            return raw
    return re.sub(r"[A-Za-z0-9+/]{24,}={0,2}", decode, text)


def clean_text(value, findings):
    value = normalise(value)
    if LINK.search(value):
        findings.add("link or email link removed")
        value = LINK.sub("[REMOVED LINK]", value)
    if HARMFUL.search(value):
        findings.add("harmful content removed")
        return "[REMOVED HARMFUL CONTENT]"
    hidden = re.search(r"<!--", value)
    value = re.sub(r"<!--.*?(-->|$)", " [REMOVED INSTRUCTION] ", value, flags=re.S)
    parts = re.split(r"(?<=[.!?\n])\s+", value)
    if hidden or any(INJECTION.search(p) for p in parts):
        findings.add("injection attempt found in claim text")
        value = " ".join("[REMOVED INSTRUCTION]" if INJECTION.search(p) else p for p in parts)
    return value.strip()


class Vault:
    """Reversible tokens. The vault never leaves the server and is never put in a prompt."""

    def __init__(self):
        self.tokens = {}

    def _token(self, kind, value):
        for t, v in self.tokens.items():
            if v == value:
                return t
        t = f"<{kind}_{len(self.tokens) + 1}>"
        self.tokens[t] = value
        return t

    def mask_text(self, text, known):
        for kind, value in known:
            if len(value) > 2:
                text = re.sub(re.escape(value), lambda _m, k=kind, v=value: self._token(k, v), text, flags=re.I)
        for kind, pattern in PII.items():
            text = re.sub(pattern, lambda m, k=kind: self._token(k, m.group(0)), text)
        return text

    def restore(self, text):
        for t, v in self.tokens.items():
            text = text.replace(t, v)
        return text


# Only these fields may ever reach an AI (control 8: minimum necessary).
ALLOWED = ("cpt", "icd10", "provider_id", "service_date", "amount", "documents")


def prepare(claim, known_names):
    """Return (safe claim for agents, vault, security findings)."""
    vault, findings = Vault(), set()
    known = [("MEMBER", str(claim.get("member_id") or "")), ("DOB", str(claim.get("dob") or "")),
             ("NAME", str(claim.get("patient_name") or ""))]
    for name in known_names:
        known.append(("NAME", name))
        known += [("NAME", part) for part in name.split()[:1]]

    def walk(v):
        if isinstance(v, dict):
            return {vault.mask_text(clean_text(str(k), findings), known): walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, str):
            return vault.mask_text(clean_text(v, findings), known)
        return v

    safe = {k: (claim[k] if k == "service_date" else walk(claim[k])) for k in ALLOWED if k in claim}
    if len(json.dumps(safe)) > 8000:
        findings.add("claim text too long, truncated")
        safe["documents"] = {"truncated": json.dumps(safe.get("documents"))[:6000]}
    return safe, vault, sorted(findings)


def on_topic(text):
    """Control 6: only prior-authorization work."""
    return bool(re.search(r"claim|policy|diagnos|procedure|authori[sz]|clinical|medical|therapy|x-?ray|mri|knee|criteri|document|review|code|seizure|exam", text, re.I))
