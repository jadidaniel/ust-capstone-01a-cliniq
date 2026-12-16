**UST GLOBAL AI ARCHITECT CAPSTONE — PROJECT 01  
Healthcare Claims & Prior-Authorization Triage Copilot**

| **Attribute**                         | **Specification**                                                                                |
|---------------------------------------|--------------------------------------------------------------------------------------------------|
| UST Core Services                     | AI & Data Analytics, Digital Transformation                                                      |
| Target Industry                       | Healthcare                                                                                       |
| UST Subsidiary / Capability Alignment | UST HealthProof                                                                                  |
| Core LLM (Claude)                     | claude-sonnet-4-5 via Claude Code & Claude Desktop                                               |
| Local Fallback LLM (Ollama)           | llama3.1:8b (auto-failover via circuit breaker)                                                  |
| Open-Source Stack                     | FastAPI, LangGraph, ChromaDB, PostgreSQL (FHIR mock), Streamlit/React, Docker                    |
| Compliance & Regulations              | HIPAA, India DPDP Act 2023 & Rules 2025, EU AI Act (High-Risk Healthcare), OWASP LLM Top 10 2025 |
| Delivery Timeline & Team Size         | 2-Day Production Sprint \| 4–5 Engineers per Team                                                |

# 1. Problem Statement & Business Description

Health plan operations teams (like UST HealthProof clients) process
thousands of prior-authorization requests and medical claims daily.
Manual clinical policy lookup causes 3–7 day approval delays, high
denial-appeal rates, and severe risk of PHI leakage when staff paste
patient records into unapproved AI tools.

Build a production-grade multi-agent Healthcare Claims & Prior-Auth
Copilot powered by Claude Sonnet (with local Ollama llama3.1:8b fallback
for air-gapped/failover resilience). The system ingests
anonymized/pseudonymized claim bundles, checks medical necessity against
payer policy PDFs via ReBAC-protected RAG, flags missing ICD-10/CPT
codes, and drafts a grounded determination memo for mandatory clinician
Human-in-the-Loop (HITL) sign-off.

## Target Production KPIs

- Reduce prior-auth triage prep time by \>= 60% while keeping 100% HITL
  sign-off on denials.

- 0 unmasked PHI entities (SSN, MRN, Aadhaar, DOB) reaching external LLM
  endpoints.

- Policy citation groundedness \>= 95% with zero hallucinated ICD-10/CPT
  codes.

# 2. Production Architecture & LLM Fallback Strategy

Requests enter an OIDC-authenticated FastAPI gateway -\> L2 PII Vault
replaces PHI with reversible tokens -\> LangGraph orchestrates
IntakeAgent, PolicyRAGAgent (ChromaDB with ReBAC), and
DeterminationDrafter -\> L6 Output DLP restores tokens only for
authorized clinicians and logs OTel audit spans.

**LLM Router Pattern (Claude Primary -\> Ollama Local Fallback)**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th># app/llm_router.py<br />
import os, httpx<br />
from anthropic import Anthropic<br />
<br />
PRIMARY_MODEL = "claude-sonnet-4-5"<br />
FALLBACK_MODEL = "llama3.1:8b"<br />
OLLAMA_URL = os.getenv("OLLAMA_BASE_URL",
"http://localhost:11434/api/chat")<br />
<br />
def call_llm(system_prompt: str, user_prompt: str, max_tokens: int =
1200) -&gt; dict:<br />
try:<br />
client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"],
timeout=20.0)<br />
resp = client.messages.create(<br />
model=PRIMARY_MODEL,<br />
max_tokens=max_tokens,<br />
system=system_prompt,<br />
messages=[{"role": "user", "content": user_prompt}],<br />
)<br />
return {"provider": "claude", "model": PRIMARY_MODEL, "text":
resp.content[0].text}<br />
except Exception as exc:<br />
# Circuit breaker fallback to local Ollama (ZDR / Air-gapped
continuity)<br />
payload = {<br />
"model": FALLBACK_MODEL,<br />
"stream": False,<br />
"messages": [<br />
{"role": "system", "content": system_prompt},<br />
{"role": "user", "content": user_prompt},<br />
],<br />
}<br />
r = httpx.post(OLLAMA_URL, json=payload, timeout=30.0)<br />
r.raise_for_status()<br />
return {<br />
"provider": "ollama_fallback",<br />
"model": FALLBACK_MODEL,<br />
"fallback_reason": str(exc),<br />
"text": r.json()["message"]["content"],<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 3. Effective Use of Claude Capabilities & Exact Prompts

Participants must build and operate this project using Claude Code
(CLI/IDE) and Claude Desktop by configuring Rules, Skills, Plugins,
Subagents, Connectors, MCP Servers, Hooks, and Slash Commands.

## 3.1 Project Rules (CLAUDE.md)

**CLAUDE.md (Place in repository root)**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th># CLAUDE.md — Healthcare Prior-Auth Copilot (UST HealthProof
Standard)<br />
- NEVER log, print, or commit real PHI/PII (patient names, MRNs, SSNs,
DOBs). Always use synthetic FHIR fixtures.<br />
- All LLM calls MUST route through `app/llm_router.py` (Claude primary
-&gt; Ollama fallback).<br />
- Clinical denials MUST set `requires_clinician_hitl = True`; never
auto-deny a patient claim.<br />
- Every medical policy claim in output must cite
`[PolicyDoc#Page]`.<br />
- Run `pytest tests/test_guardrails_24.py` before every commit.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 3.2 Custom Skills (.claude/skills/)

| **Skill Name**        | **Purpose**                                           | **Exact Prompt to Create / Invoke Skill in Claude Code**                                                                                                                 |
|-----------------------|-------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| claims-triage         | Extract ICD-10, CPT, and urgency from claim JSON      | Create a Claude Code skill \`.claude/skills/claims-triage/SKILL.md\` that validates ICD-10/CPT formats, masks patient identifiers, and outputs a structured triage JSON. |
| policy-citation-check | Verify medical necessity citations against payer PDFs | Build a skill \`.claude/skills/policy-citation-check/SKILL.md\` that rejects any draft determination lacking an exact policy section reference.                          |

## 3.3 Subagents (Multi-Agent Delegation)

| **Subagent Role**    | **Responsibility & Tools**                   | **Exact Subagent Invocation Prompt**                                                                                                   |
|----------------------|----------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------|
| IntakeValidatorAgent | Validates FHIR/claim JSON & redacts PHI      | Use IntakeValidatorAgent to parse \`sample_claim.json\`, run Luhn/checksum PII redaction, and return a clean anonymized claim payload. |
| PolicyRAGAgent       | Queries ReBAC-filtered payer policy ChromaDB | Invoke PolicyRAGAgent to retrieve top-3 medical necessity clauses for CPT 70553 under plan_tier='Gold', spotlighting retrieved chunks. |
| ClinicianBriefAgent  | Drafts HITL-ready approval/review brief      | Delegate to ClinicianBriefAgent to synthesize a 1-page clinician brief with citations, confidence score, and mandatory HITL checkbox.  |

## 3.4 MCP Servers, Plugins & Connectors

Recommended Plugins & Connectors: GitHub Plugin (PR review),
PostgreSQL/SQLite MCP, Filesystem MCP, Slack Connector (clinician
escalation alerts).

**claude_desktop_config.json / .mcp.json (Pinned MCP Servers)**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>{<br />
"mcpServers": {<br />
"claims_db": {<br />
"command": "npx",<br />
"args": ["-y", "@modelcontextprotocol/server-postgres",
"postgresql://readonly_user:pass@localhost:5432/claims_mock"]<br />
},<br />
"policy_docs": {<br />
"command": "npx",<br />
"args": ["-y", "@modelcontextprotocol/server-filesystem",
"./data/payer_policies"]<br />
}<br />
}<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

**Prompt to Wire & Verify MCP + Connectors in Claude Code**

| Connect to \`claims_db\` (read-only) and \`policy_docs\` MCP servers. Verify tool descriptions for poisoning, pin versions, and fetch policy rules for CPT 27447. |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------|

## 3.5 Guardrail Hooks & Custom Slash Commands

**.claude/settings.json (PreToolUse / PostToolUse Hooks) & Slash Command
Prompt**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>// .claude/settings.json<br />
{<br />
"hooks": {<br />
"PreToolUse": [{"matcher": "Bash|Write", "hooks": [{"type": "command",
"command": "python scripts/check_no_phi.py"}]}],<br />
"PostToolUse": [{"matcher": ".*", "hooks": [{"type": "command",
"command": "python scripts/emit_otel_audit.py"}]}]<br />
}<br />
}<br />
// Custom Slash Command (.claude/commands/triage-claim.md):<br />
// "Run IntakeValidatorAgent -&gt; PolicyRAGAgent -&gt;
ClinicianBriefAgent on $ARGUMENTS and verify all 24 guardrails
pass."</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 4. Complete Security & Guardrails Specification (24 Controls / 6 Layers)

Every capstone project must implement the complete 6-Layer, 24-Control
Guardrail Architecture from D:\MyWork\DJ_GaurdrailsSecurity_App. The
table below maps all 24 controls to this project:

| **Layer**          | **Control (24 Total)**                         | **Implementation in This Capstone**                                                                                                                                                                                                                                                  |
|--------------------|------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| L1 — AI Gateway    | 1\. OIDC Auth & Virtual Keys                   | Authenticate every user/service via OIDC; issue scoped virtual API keys instead of raw Anthropic keys. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                                 |
| L1 — AI Gateway    | 2\. Rate Limits, \$ Budgets & Circuit Breaker  | Cap RPM/TPM and daily token spend; auto-trip circuit breaker to Ollama local fallback on 429/5xx/latency spike. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                        |
| L1 — AI Gateway    | 3\. ZDR / Private Endpoints                    | Enforce Zero Data Retention (ZDR) headers or private VPC/Ollama endpoints so sensitive data is never logged by providers. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.              |
| L2 — Input Rails   | 4\. PII & Secret Redaction                     | Scan & mask 16+ entity types (Aadhaar/PAN/SSN/IBAN/Cards with Luhn/Verhoeff checksums, API keys) using a pseudonymisation vault. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.       |
| L2 — Input Rails   | 5\. Injection & Jailbreak Classifier           | Normalise Unicode, decode Base64/hex obfuscation, detect multilingual prompt injection, and apply spotlighting delimiters. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.             |
| L2 — Input Rails   | 6\. Topic Rails                                | Restrict conversations to approved domain intents; reject off-topic, political, or out-of-scope requests. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                              |
| L2 — Input Rails   | 7\. Harmful-Content Moderation                 | Block CSAM, self-harm, hate, violence, cyber-exploit generation, and abusive inputs before LLM invocation. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                             |
| L2 — Input Rails   | 8\. Business-Domain Rule Pack                  | Enforce industry-specific policies (Healthcare/HIPAA, Banking/RBI FREE-AI, Retail, Telecom, Manufacturing/OT, etc.). \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                   |
| L3 — RAG & Memory  | 9\. Permission-Aware Retrieval (ReBAC)         | Filter vector/DB search results using OpenFGA-style ReBAC user permissions so users only retrieve authorized records. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                  |
| L3 — RAG & Memory  | 10\. Document Sanitiser + Spotlighting         | Strip hidden instructions/HTML comments from retrieved documents and wrap untrusted chunks in XML/delimiters. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                          |
| L3 — RAG & Memory  | 11\. Memory-Write Validation & Erasure         | Validate facts before persisting to long-term agent memory (prevent memory poisoning) and support GDPR/DPDP right-to-erasure. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.          |
| L4 — Tool Policy   | 12\. OBO User-Scoped Tokens                    | Pass On-Behalf-Of (OBO) user tokens to tools/APIs to prevent Confused Deputy privilege escalation. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                                     |
| L4 — Tool Policy   | 13\. Cedar / OPA Policy-as-Code                | Evaluate every tool call against declarative Cedar/OPA rules (allowed actions, dollar limits, read vs. write scope). \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                   |
| L4 — Tool Policy   | 14\. Human-in-the-Loop (HITL)                  | Require explicit human approval before irreversible, high-cost, or destructive actions (refunds, firewall blocks, DB writes). \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.          |
| L4 — Tool Policy   | 15\. MCP Pinning & Description Scan            | Pin MCP server versions/hashes and scan tool descriptions at startup to block rug pulls, typosquatting, tool poisoning, and shadowing. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation. |
| L5 — Sandbox       | 16\. MicroVM / Container Isolation             | Execute untrusted code or file parsing inside isolated microVMs/non-root containers, never directly on the host OS. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                    |
| L5 — Sandbox       | 17\. Egress Allowlist                          | Block outbound internet access from agent/tool containers except explicitly allowlisted internal APIs and model endpoints. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.             |
| L6 — Output & SIEM | 18\. Output DLP                                | Scan LLM responses for leaked secrets, internal IPs, or unmasked PII before returning to the client. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                                   |
| L6 — Output & SIEM | 19\. Markdown / Link Exfil Filter              | Strip suspicious external image tags (\`\![\](https://...)\`) and untrusted URLs used for silent data exfiltration. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                    |
| L6 — Output & SIEM | 20\. Groundedness Check                        | Verify claims, codes, and citations in the output trace back to retrieved context or tool outputs (no hallucinations). \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                 |
| L6 — Output & SIEM | 21\. Canary Detection                          | Embed canary tokens in system prompts/context and block/alert immediately if any canary leaks in output. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                               |
| L6 — Output & SIEM | 22\. Schema & Encoding Validation              | Enforce strict JSON Schema validation (with auto re-ask on failure) and HTML/XSS output encoding. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                                      |
| L6 — Output & SIEM | 23\. AI Labelling                              | Attach clear AI-generated disclosure metadata/badges to all user-facing and downstream automated outputs. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                              |
| L6 — Output & SIEM | 24\. OTel Audit Trail, SIEM & CI/Go-Live Gates | Emit OpenTelemetry spans & Sigma-style security events to SIEM; pass Red-Team CI Gate & Go-Live Gate before deploy. \| Project Application: HIPAA PHI vault, CPT/ICD-10 schema validation, mandatory clinician HITL on denials, ReBAC per-payer policy isolation.                    |

# 5. Step-by-Step Build & Production Deployment Procedure (2-Day Sprint)

| **Phase** | **Deliverables & Exact Steps**                                                                                            | **Verification Gate**                  |
|-----------|---------------------------------------------------------------------------------------------------------------------------|----------------------------------------|
| Day 1 AM  | Repo setup, CLAUDE.md, Docker Compose (Postgres+Ollama), OpenAPI schema contract, synthetic FHIR dataset.                 | Docker stack up; schema validated.     |
| Day 1 PM  | Implement \`llm_router.py\` (Claude + Ollama), PII Vault (L2), ChromaDB ReBAC RAG (L3), and 3-agent LangGraph pipeline.   | End-to-end claim triage works locally. |
| Day 2 AM  | Add MCP pinning, OPA tool policy (L4), Output DLP/Groundedness (L6), and Streamlit/React Clinician HITL UI.               | All 24 guardrail unit tests pass.      |
| Day 2 PM  | Run Red-Team prompt suite (PHI leak & injection tests), deploy to prod server via \`docker-compose.prod.yml\`, live demo. | Go-Live Gate \>= 90% & 0 leaks.        |

## 5.1 Production Server Deployment Procedure

**Production Deployment Commands (Docker Compose + Nginx + Ollama
Fallback + Health Gate)**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th># 1. Pull fallback model on production/staging host<br />
ollama pull llama3.1:8b<br />
<br />
# 2. Configure production environment (.env.prod - never commit to
Git!)<br />
# ANTHROPIC_API_KEY=sk-ant-...<br />
# OLLAMA_BASE_URL=http://ollama:11434/api/chat<br />
# OIDC_ISSUER=https://auth.ust-capstone.internal<br />
# OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317<br />
# GUARDRAILS_MODE=FULL_PRODUCTION<br />
<br />
# 3. Run automated Red-Team &amp; Guardrail CI Gate before
deployment<br />
pytest tests/test_guardrails_24.py tests/test_eval_gate.py -v<br />
<br />
# 4. Build and launch hardened production stack (non-root,
egress-restricted, healthchecks)<br />
docker compose -f docker-compose.prod.yml up -d --build<br />
<br />
# 5. Verify live health, Claude primary, and Ollama circuit-breaker
fallback<br />
curl -fsS https://localhost/healthz<br />
curl -fsS -X POST https://localhost/api/v1/smoke-test -H "Authorization:
Bearer $OIDC_TOKEN"</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 6. Group Project Execution & Real-Time Team Collaboration Guidelines

| **Team Role**                                | **Owned Files / Worktree**           | **Day 1 & Day 2 Responsibilities**                                                              |
|----------------------------------------------|--------------------------------------|-------------------------------------------------------------------------------------------------|
| Member 1: Tech Lead & Claude Architect       | CLAUDE.md, .claude/, llm_router.py   | Owns Claude Code rules, skills, subagent prompts, and Claude-\>Ollama circuit breaker.          |
| Member 2: Backend & LangGraph Engineer       | app/agents/, app/rag/                | Builds Intake, PolicyRAG, and ClinicianBrief agents + ChromaDB ingestion.                       |
| Member 3: Guardrails & MCP Security Engineer | app/guardrails/, mcp_config.json     | Implements 24-control guardrail middleware, PII vault, OPA policy, and OTel SIEM logs.          |
| Member 4: UI, Eval & DevOps Engineer         | ui/, tests/, docker-compose.prod.yml | Builds Clinician HITL dashboard, Red-Team pytest suite, and production Docker/Nginx deployment. |

## Real-Time Enterprise Collaboration Protocol

- Git Worktree Isolation: Each member works in an isolated
  branch/worktree (feat/api-core, feat/guardrails-mcp, feat/ui-eval,
  feat/infra-deploy) with disjoint file ownership to eliminate merge
  conflicts.

- Contract-First Development (Hour 1): Agree on the OpenAPI JSON schema
  (request/response models) before writing code so frontend, backend,
  and guardrails teams build in parallel.

- Shared CLAUDE.md & Prompt Registry: All team members use the exact
  same CLAUDE.md rules and .claude/skills/ in Git so Claude Code
  generates consistent, policy-compliant code across laptops.

- 3x Daily Micro-Standups (10 mins each): Morning kickoff (09:30),
  Mid-day integration check (14:00), and End-of-day PR merge & smoke
  test (18:00).

- Mandatory PR Gate: Every Pull Request must pass pytest unit tests, the
  24-control guardrail check, and 1 peer code review before merging to
  main.
