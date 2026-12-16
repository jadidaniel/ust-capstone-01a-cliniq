---
name: triage-claim
description: Triage one claim with the three subagents.
---

Run intake-validator, then policy-rag, then clinician-brief on claim $ARGUMENTS. Then run `python -m pytest tests/test_guardrails_24.py` and report the result. Do not approve or deny.
