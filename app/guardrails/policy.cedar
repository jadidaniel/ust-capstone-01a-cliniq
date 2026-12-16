// Policy-as-code (control 13). Anything not permitted here is denied.
permit(principal == Agent::"IntakeAgent", action == Action::"validate_claim", resource);
permit(principal == Agent::"RiskModel", action == Action::"score_claim", resource);
permit(principal == Agent::"PolicyRAGAgent", action == Action::"search_policy", resource);

permit(principal is User, action in [Action::"approve", Action::"deny", Action::"request_info"], resource)
when { principal.payers.contains(resource.payer) };

// Money limit: only the lead may approve above 500000.
forbid(principal is User, action == Action::"approve", resource)
when { resource.amount > 500000 && principal.role != "lead" };
