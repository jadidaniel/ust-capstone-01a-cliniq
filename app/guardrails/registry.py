"""The 24 controls from the requirement, with an honest level for each."""
CONTROLS = [
    (1, "L1", "OIDC auth and virtual keys", "Stand-in", "Local users, random passwords, 1-hour signed tokens. No OIDC provider or per-service keys."),
    (2, "L1", "Rate limits, budgets, circuit breaker", "Basic", "Per-user request limit, estimated token budget, Claude to Ollama breaker."),
    (3, "L1", "ZDR / private endpoints", "Stand-in", "LOCAL_ONLY keeps AI on this computer. ZDR itself is an account agreement with the provider."),
    (4, "L2", "PII and secret redaction", "Basic", "Allow-listed fields, pattern matching, reversible vault. No checksum validation."),
    (5, "L2", "Injection and jailbreak filter", "Basic", "Unicode and Base64/hex normalising plus patterns. Not a trained classifier."),
    (6, "L2", "Topic rails", "Basic", "Keyword check on agent replies."),
    (7, "L2", "Harmful content", "Basic", "Short pattern list."),
    (8, "L2", "Healthcare rule pack", "Working", "Minimum necessary fields, never auto-decide, rules set the lane."),
    (9, "L3", "Permission-aware retrieval", "Working", "ChromaDB search filtered by the user's payer. Simple tuples, not OpenFGA."),
    (10, "L3", "Document sanitiser and spotlighting", "Working", "Retrieved text cleaned and fenced."),
    (11, "L3", "Memory validation and erasure", "Basic", "Only validated briefs kept in memory; erase per run."),
    (12, "L4", "On-behalf-of user", "Working", "Tools need the signed-in user and are bound to one claim."),
    (13, "L4", "Cedar policy-as-code", "Working", "Real Cedar engine, deny by default."),
    (14, "L4", "Human in the loop", "Working", "LangGraph interrupt; only an authorised person resumes."),
    (15, "L4", "MCP pinning and description scan", "Working", "Fingerprints of our two MCP servers checked at start."),
    (16, "L5", "Isolation", "Basic", "PDF parsed in a separate process; Docker runs non-root."),
    (17, "L5", "Egress allow-list", "Basic", "Checked in the app's AI calls. A network firewall is still needed."),
    (18, "L6", "Output DLP", "Basic", "Agent replies scanned for private data and secrets."),
    (19, "L6", "Link exfiltration filter", "Working", "Links removed from input and rejected in output; screen shows plain text."),
    (20, "L6", "Groundedness", "Basic", "Codes and citations must exist in what was retrieved. Meaning is not verified."),
    (21, "L6", "Canary detection", "Working", "Secret marker in prompts; leaking replies are rejected."),
    (22, "L6", "Schema and encoding", "Working", "Strict JSON fields with one re-ask."),
    (23, "L6", "AI labelling", "Working", "Label on every brief and provider on every message."),
    (24, "L6", "OTel audit, SIEM, CI gate", "Basic", "OTel spans and event files; tests act as the gate. No SIEM server."),
]
if __name__ == "__main__":
    print("| # | Layer | Control | Level | What it really does |\n|---|---|---|---|---|")
    for c in CONTROLS:
        print("| " + " | ".join(map(str, c)) + " |")
