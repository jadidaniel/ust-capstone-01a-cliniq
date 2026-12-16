# ClinIQ Runbook

Fictional data only.

## 1. One-time setup
| Step | Command or action |
|---|---|
| Python 3.11+ | `python --version` in Anaconda Prompt |
| Backup model | Install Ollama, then `ollama pull llama3.1:8b` |
| Claude key | Put it after `ANTHROPIC_API_KEY=` in `.env`. Never share this file |

## 2. Start
1. Open Anaconda Prompt and `cd` to the ClinIQ folder.
2. Run `run.bat`. The first run installs libraries and takes a while.
3. Wait until the API window says `Application startup complete`.
4. Open http://localhost:8501. Passwords are in `var\demo_logins.json`.

## 3. Stop and restart
Press Ctrl+C in both windows. Restart after any change to `.env`.
Agent runs are held in memory, so a restart clears them. Submitted claims and logs stay in `var`.
Full reset: stop, delete the `var` folder, start again (new passwords are created).

## 4. Health checks
| Check | How | Good result |
|---|---|---|
| API | http://127.0.0.1:8000/healthz | `{"ok":true}` |
| Ollama | `ollama list` | `llama3.1:8b` is listed |
| Which AI answered | Caption above each agent message | `(claude)` or `(ollama)` |
| All tests | `.venv\Scripts\activate` then `python -m pytest` | 50 passed |
| MCP servers | `python mcp_servers\verify.py` | match their pins |

## 5. Demo script
| Sign in | Do | Expect |
|---|---|---|
| reviewer_gold | Run CLM-005 | Agents talk, green, you sign off |
| reviewer_gold | Run CLM-016 | Red: duplicate |
| reviewer_gold | Run CLM-017 | Red: provider not registered |
| reviewer_silver | Run CLM-011 | Yellow: X-ray missing |
| reviewer_silver | Run CLM-019 | Red: short therapy and planted instruction |
| reviewer_gold | Submit the example on the attack tab, then run it | Instruction and link removed |
| reviewer_silver | Look for CLM-005 | Not listed |
| reviewer_gold, then lead | Approve CLM-001 | Reviewer refused, lead allowed |

## 6. Guardrails: operate and prove
- Prove one control: `python -m pytest tests\test_guardrails_24.py -k test_05_` (use 01 to 24).
- Ratings (Working, Basic, Stand-in): `docs\guardrails_24.md`.
- Keep AI on this computer: `LOCAL_ONLY=true` in `.env`, then restart.
- Limits: `RATE_LIMIT_PER_MINUTE` and `DAILY_TOKEN_BUDGET` in `.env`.
- Events: sign in as `lead`, open "Model and security", or read `var\security_events.jsonl`.

| Event | Meaning | What to do |
|---|---|---|
| input_rail | Injection, link or harmful text in a claim | Review the claim by hand |
| agent_output_rejected | An AI reply failed a check | Nothing if the retry passed; repeated cases need review |
| manual_review | No safe AI draft | Decide by hand, with a reason |
| policy_denied | Action not allowed for that user or agent | Confirm the right person is signed in |
| not_found_or_not_permitted | Missing claim, or another insurer's | Repeated cases may be probing |
| request_blocked | Sign-in, rate or budget block | Read the reason in the event |
| circuit_open | Claude failed 3 times; Ollama used for 60 seconds | Check key and internet |
| run_error | Unexpected program error | Check the API window |

## 7. Troubleshooting
| Problem | Fix |
|---|---|
| "The API is not running yet" | Wait, or read the error in the API window |
| Port 8000 or 8501 busy | Close old windows. `netstat -ano \| findstr :8000` shows the process |
| "account locked" | Restart the API |
| Claim goes to manual review | Read the red message. Check the Claude key, or that Ollama is running |
| Ollama very slow | Normal on CPU: about 8 model calls per claim. Use Claude for the demo |
| "MCP server changed since it was pinned" | Review the change, then `python mcp_servers\verify.py --pin` |
| Install fails | Delete `.venv` and run `run.bat` again |

## 8. If real data or a key leaks
1. Stop both windows.
2. Revoke the Claude key in the Claude Console and create a new one.
3. Keep `var\security_events.jsonl` and tell your mentor.

This demo must never hold real patient data.
