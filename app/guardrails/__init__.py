"""Six layers, 24 controls. See registry.py for what each one really does."""


class Blocked(Exception):
    """A guardrail refused the action."""
