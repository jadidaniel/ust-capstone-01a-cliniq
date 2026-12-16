# ClinIQ: prior-authorization copilot (fictional data only)

```
Sign in -> API -> rules + private-data vault -> LangGraph:
   Orchestrator <-> IntakeAgent | RiskModel | PolicyRAGAgent (ChromaDB) | ClinicianBriefAgent
-> output guardrails -> clinician sign-off (graph pauses) -> audit
```

## Run on Windows
1. Python 3.11+ (Anaconda Prompt is fine). For the backup model: install Ollama, `ollama pull llama3.1:8b`.
2. Run `run.bat`. First run installs packages (needs internet). Two windows open: API and screen.
3. Put your Claude API key in `.env` (`ANTHROPIC_API_KEY=`), then restart both windows.
4. Open http://localhost:8501. Passwords are in `var\demo_logins.json`.

Agents need a real model: Claude or Ollama. With neither, the claim goes to manual review. Nothing is faked.
A run makes about 8 model calls, so Ollama on a laptop CPU can take several minutes.

## Demo
1. `reviewer_gold`: run CLM-001 (amount over the reviewer limit, only `lead` can approve).
2. CLM-005: clean claim. Watch the agents talk, then sign off.
3. "Submit a claim" tab: the example hides an instruction and a link. Run it and show both were removed.
4. Sign in as `reviewer_silver`: gold claims are not visible.
5. Stop using Claude (`LOCAL_ONLY=true` in `.env`, restart) to show Ollama.
6. `lead`: show security events and the model's test results.

## Test
`.venv\Scripts\activate`, then `python -m pytest`. Tests use a scripted stand-in for the AI,
so they check the plumbing and guardrails, not the quality of real model answers.

## The risk model
A small neural network trained on 7,000 synthetic cases and tested on 3,000 (`python -m ml.model`).
The "truth" labels are invented by a formula, so its scores only show it learned that formula.
It is advisory and can only make a claim more cautious. The requirement does not ask for it.

## Claude Code setup (optional, you do this by hand)
Review the files in `claude_setup`, then in this folder run:
```
copy claude_setup\mcp.json .mcp.json
ren claude_setup .claude
```
If `.claude` already exists, copy the new files into it instead. `.mcp.json` adds two read-only MCP servers.
Needs Git for Windows. If MCP tools change, review them and run `python mcp_servers/verify.py --pin`.

## Docker (not tested)
`docker compose -f docker-compose.prod.yml up -d --build`, then
`docker compose -f docker-compose.prod.yml exec ollama ollama pull llama3.1:8b`.
Passwords: `docker compose -f docker-compose.prod.yml exec api cat var/demo_logins.json`.

## Differences from the requirement
- Mock claims database is SQLite, not PostgreSQL (FHIR mock).
- Local sign-in instead of a real OIDC provider. ReBAC is simple tuples, not OpenFGA.
- Two local MCP servers instead of the npx Postgres and filesystem servers.
- Default model `claude-sonnet-5-5` (document: `claude-sonnet-4-5`). Change `CLAUDE_MODEL` if needed.
- Guardrail levels are listed in `docs/guardrails_24.md`. Several are basic or stand-ins.
- Not suitable for real patient data.
