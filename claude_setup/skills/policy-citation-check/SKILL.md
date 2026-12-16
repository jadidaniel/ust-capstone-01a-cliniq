---
name: policy-citation-check
description: Reject any draft determination that lacks an exact policy citation.
---

For every criterion in a draft, check the cite such as [payer_a#1] was returned by search_policy for that payer. Reject the draft if a row has no cite, the cite does not exist, or a code is not in the claim or policy.
