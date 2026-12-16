---
name: claims-validation
description: Rules for validating prior-authorization claims in ClinIQ. Use when changing claim checks, lanes, masking, AI summaries, guardrails or test claims.
---

# Claims validation

## Goal (from docs/project_requirement.md)
Cut prior-auth preparation time by at least 60%, keep private data away from external AI,
cite policy correctly, invent no codes, and keep a clinician in charge of decisions.

## Principle
Rules check the facts, AI reads and explains, humans decide.

## The five checks (app/rules.py and policies/policies.json)
1. Member active and identity matches
2. Provider registered
3. Not a duplicate
4. Diagnosis, procedure and documents agree
5. Required evidence attached

## Lanes
- GREEN: all pass. Still needs a human click.
- YELLOW: something missing or unclear. Ask for the specific item.
- RED: warning sign or policy not met. Clinician review.

## Protect valid patients
- A flag is not proof of fraud. Never auto-deny.
- Missing is not fake.
- Every flag states its reason and, where it applies, the policy page.
- Never judge by name, religion, income or address.
- Count false alarms on valid claims, not only fraud caught.

## Agent team (app/agents/graph.py)
Orchestrator chooses among IntakeAgent, RiskModel, PolicyRAGAgent, ClinicianBriefAgent, HumanReview.
The brief agent may send one question back to the policy agent. No AI reply means manual review, never a canned answer.

## Claim isolation (do not weaken)
- Every read is filtered by the user's payer; "not yours" and "not found" look the same.
- One run holds one masked claim; agents have no tool that can fetch another.
- Claims are reachable only with a signed token in a header, never through a link.

## Before finishing any change
1. Run `python -m pytest`. All tests must pass.
2. For a new rule, add a valid claim and a failing claim to data/claims.json and data/expected_results.csv.
3. Never weaken a test or a guardrail to make a change pass.
4. Use fake data only.
