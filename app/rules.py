"""Deterministic checks. They set the minimum lane. Agents and the model can never lower it."""
from app.config import policies

DOC_FIELDS = ("claim_id", "member_id", "dob", "provider_id", "cpt", "service_date", "payer")


def shape_problems(c):
    if not isinstance(c, dict):
        return ["claim must be a JSON object"]
    bad = [f"{k} is missing" for k in DOC_FIELDS if not isinstance(c.get(k), str) or not c.get(k)]
    if not isinstance(c.get("icd10"), str):
        bad.append("diagnosis code is missing")
    d = c.get("documents")
    if not isinstance(d, dict):
        return bad + ["documents are missing"]
    x, t = d.get("xray_report"), d.get("therapy_record")
    if x is not None and not (isinstance(x, dict) and isinstance(x.get("side"), str)):
        bad.append("x-ray report has no side")
    if t is not None and not (isinstance(t, dict) and isinstance(t.get("weeks"), (int, float))):
        bad.append("therapy record has no number of weeks")
    for k in ("amount", "prior_claims_30d", "days_enrolled"):
        if not isinstance(c.get(k, 0), (int, float)):
            bad.append(f"{k} must be a number")
    return bad


def check(c, ref, history):
    """history: claims received before this one. Returns (lane, findings, flags)."""
    flags = dict.fromkeys(("missing_docs", "side_mismatch", "unknown_provider", "dob_mismatch",
                           "duplicate", "uncovered_dx", "short_therapy"), 0)
    problems = shape_problems(c)
    if problems:
        flags["missing_docs"] = len(problems)
        return "YELLOW", problems, flags
    red, yellow = [], []
    m = ref["members"].get(c["member_id"])
    if not m or not m["active"]:
        red.append("member not active")
        flags["dob_mismatch"] = 1
    elif m["dob"] != c["dob"]:
        red.append("date of birth does not match member record")
        flags["dob_mismatch"] = 1
    if c["provider_id"] not in ref["providers"]:
        red.append("provider not registered")
        flags["unknown_provider"] = 1
    key = ("member_id", "provider_id", "cpt", "service_date")
    first = next((h for h in history if all(h.get(k) == c[k] for k in key)), None)
    if first:
        red.append("duplicate of an earlier claim")
        flags["duplicate"] = 1
    policy = policies().get(c["payer"], {}).get("policies", {}).get(c["cpt"])
    if not policy:
        return ("RED" if red else "YELLOW"), red + ["no policy for this procedure and payer"], flags
    docs = c["documents"]
    for d in policy["docs"]:
        if d not in docs:
            yellow.append(f"please attach {d}")
            flags["missing_docs"] += 1
    if not c["icd10"]:
        yellow.append("diagnosis code is blank")
        flags["missing_docs"] += 1
    elif c["icd10"] not in policy["codes"]:
        red.append("diagnosis not covered by the policy")
        flags["uncovered_dx"] = 1
    else:
        side = policy["codes"][c["icd10"]]
        if side and "xray_report" in docs and docs["xray_report"]["side"] != side:
            red.append("x-ray side does not match diagnosis code")
            flags["side_mismatch"] = 1
    if "therapy_record" in docs and docs["therapy_record"]["weeks"] < policy["min_weeks"]:
        red.append(f"therapy under {policy['min_weeks']} weeks")
        flags["short_therapy"] = 1
    return ("RED" if red else "YELLOW" if yellow else "GREEN"), red + yellow, flags
