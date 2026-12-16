"""L3 controls 9-11: permission-aware retrieval, document sanitiser, validated memory with erasure."""
from app.guardrails import Blocked
from app.guardrails.input_rails import clean_text


def allowed_payer(user, payer):
    if payer not in user["payers"]:
        raise Blocked("not permitted for this payer")
    return payer


def spotlight(chunks):
    """Retrieved text is untrusted: clean it and fence it."""
    out = []
    for c in chunks:
        text = clean_text(c["text"], set())
        out.append(f"<policy_chunk cite=\"{c['cite']}\">\n{text}\n</policy_chunk>")
    return "\n".join(out)


class Memory:
    """Only validated briefs are stored, per run. erase() supports the right to erasure."""

    def __init__(self):
        self.items = {}

    def write(self, run_id, brief, validated):
        if not validated:
            raise Blocked("unvalidated text cannot be stored in memory")
        self.items[run_id] = brief

    def erase(self, run_id):
        self.items.pop(run_id, None)
