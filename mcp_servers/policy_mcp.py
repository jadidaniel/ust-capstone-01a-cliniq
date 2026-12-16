"""Read-only MCP server over payer policies, filtered by user."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server import MCPServer  # noqa: E402

from app.guardrails import gateway  # noqa: E402
from app.rag import store as rag  # noqa: E402

server = MCPServer("policy_docs")


@server.tool()
def search_policy(payer: str, question: str) -> str:
    """Search one payer's policy and return cited text."""
    name = os.getenv("CLINIQ_MCP_USER", "reviewer_gold")
    return json.dumps(rag.search({"name": name, **gateway.USERS[name]}, payer, question))


if __name__ == "__main__":
    server.run()
