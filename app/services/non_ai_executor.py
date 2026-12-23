"""Non-AI execution mode: run approved scripts without requiring LLM/API keys."""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def execute_script(script_path: str, timeout: int = 300) -> Dict:
    path = Path(script_path)
    if not path.exists():
        return {"status": "blocked", "error": f"Script not found: {script_path}"}
    try:
        proc = subprocess.run(
            [sys.executable, str(path)],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "status": "passed" if proc.returncode == 0 else "failed",
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"status": "blocked", "error": "Execution timed out"}
    except Exception as exc:
        return {"status": "blocked", "error": str(exc)}
