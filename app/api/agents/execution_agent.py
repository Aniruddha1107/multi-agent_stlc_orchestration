"""Automated Test Execution Agent - Independent agent for executing automation scripts."""

import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.config import settings
from app.schemas import ExecutionInput, ExecutionOutput

logger = logging.getLogger("agentify.execution_agent")


class ExecutionAgent(BaseAgent):
    """Automated Test Execution Agent with direct input capability.

    Accepts user-provided scripts directly and executes them in an isolated process.
    """

    def __init__(self):
        self.name = "test_execution_agent"
        self.evidence_dir = Path("artifacts/evidence")
        self.evidence_dir.mkdir(parents=True, exist_ok=True)

    def validate_input(self, input_data: ExecutionInput) -> Optional[str]:
        if not input_data.script_id:
            return "Script ID must be provided."
        return None

    def run(self, input_data: ExecutionInput) -> Dict[str, Any]:
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        start_time = time.time()
        logs: list[str] = []
        screenshots: list[str] = []
        status = "blocked"
        failure_classification = None

        try:
            script_path = Path(input_data.script_path) if input_data.script_path else None

            if script_path and script_path.exists():
                logs.append(f"Executing saved script: {script_path}")
                result = subprocess.run(
                    [sys.executable, str(script_path)],
                    capture_output=True,
                    text=True,
                    timeout=settings.selenium_timeout_seconds,
                )
            else:
                # Write user-provided script content to a temp file and execute
                tmp_script = self.evidence_dir / f"{input_data.script_id}_temp_script.py"
                tmp_script.write_text(input_data.script_content, encoding="utf-8")
                logs.append(f"Executing user-provided script: {tmp_script}")
                result = subprocess.run(
                    [sys.executable, str(tmp_script)],
                    capture_output=True,
                    text=True,
                    timeout=settings.selenium_timeout_seconds,
                )

            logs.append(result.stdout)
            if result.stderr:
                logs.append(f"STDERR: {result.stderr}")
                failure_classification = "execution_error"

            status = "passed" if result.returncode == 0 else "failed"

        except subprocess.TimeoutExpired:
            status = "blocked"
            failure_classification = "timeout"
            logs.append("Execution timed out.")
        except Exception as exc:
            logger.exception("Execution agent failed")
            status = "blocked"
            failure_classification = "internal_error"
            logs.append(str(exc))

        duration = time.time() - start_time

        output = ExecutionOutput(
            execution_id=f"EXEC-{int(time.time() * 1000) % 100000000:08d}",
            script_id=input_data.script_id,
            status=status,
            duration_seconds=duration,
            logs=logs,
            screenshots=screenshots,
            evidence_path=str(self.evidence_dir / f"{input_data.script_id}_evidence.txt"),
            failure_classification=failure_classification,
        )

        # Save execution evidence immutably
        evidence_file = self.evidence_dir / f"execution_{output.execution_id}.txt"
        evidence_file.write_text("\n".join(logs), encoding="utf-8")

        return {"status": "success", "agent": self.name, "output": output.dict()}
