"""L5 controls 16-17: parse files in a separate process, allow only listed network destinations."""
import json
import subprocess
import sys
from urllib.parse import urlparse

from app.config import OLLAMA_URL
from app.guardrails import Blocked

PARSER = "import sys,json;from pypdf import PdfReader;print(json.dumps([p.extract_text() for p in PdfReader(sys.argv[1]).pages]))"


def parse_pdf(path):
    """Separate isolated process with a time limit. Containers add the real isolation."""
    done = subprocess.run([sys.executable, "-I", "-c", PARSER, str(path)], capture_output=True, text=True, timeout=30)
    if done.returncode:
        raise Blocked("policy file could not be parsed")
    return json.loads(done.stdout)


def allowed_url(url):
    hosts = {"api.anthropic.com", "localhost", "127.0.0.1", "ollama", "host.docker.internal", urlparse(OLLAMA_URL).hostname}
    if urlparse(url).hostname not in hosts:
        raise Blocked(f"network destination not allowed: {urlparse(url).hostname}")
    return url
