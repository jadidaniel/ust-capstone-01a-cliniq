"""Read-only MCP server over the mock claims database. Returns masked data only."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server import MCPServer  # noqa: E402

from app import store  # noqa: E402
from app.guardrails import gateway, input_rails  # noqa: E402

server = MCPServer("claims_db")


def _user():
    name = os.getenv("CLINIQ_MCP_USER", "reviewer_gold")
    return {"name": name, **gateway.USERS[name]}


@server.tool()
def list_claim_ids() -> str:
    """List the claim ids the current user may see."""
    store.seed()
    return json.dumps([c["claim_id"] for c in store.list_claims(_user())])


@server.tool()
def get_masked_claim(claim_id: str) -> str:
    """Return one claim with private data hidden."""
    store.seed()
    claim, _ = store.get_claim(_user(), claim_id)
    safe, _vault, findings = input_rails.prepare(claim, [])
    return json.dumps({"claim": safe, "security_findings": findings})


if __name__ == "__main__":
    server.run()
