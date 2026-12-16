"""PreToolUse hook named in the requirement. The logic lives in guard.py."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("guard.py")), run_name="__main__")
