---
name: claims-triage
description: Extract ICD-10, CPT and urgency from claim JSON with identifiers masked.
---

1. Get the claim with get_masked_claim.
2. Check ICD-10 looks like a letter, two digits, dot, digits; CPT is five digits.
3. Output JSON: {cpt, icd10, urgency, problems, security_findings}.
Never print names, member ids or birth dates.
