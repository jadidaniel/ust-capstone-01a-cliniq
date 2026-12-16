import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
VAR = Path(os.getenv("CLINIQ_VAR") or ROOT / "var")  # runtime files, never committed
VAR.mkdir(parents=True, exist_ok=True)
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")


def policies():
    return json.loads((ROOT / "policies" / "policies.json").read_text(encoding="utf-8"))
