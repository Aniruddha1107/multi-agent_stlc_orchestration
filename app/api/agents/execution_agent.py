"""Automated Test Execution Agent using Playwright Python."""

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.schemas import ExecutionInput, ExecutionOutput, Diagnostics
from app.services.id_generator import next_readable_id
from app.services.playwright_runner import run_playwright_script

logger = logging.getLogger("agentify.execution_agent")


class ExecutionAgent(BaseAgent):
    """Automated Test Execution Agent using Playwright Python.

    Accepts user-provided or saved scripts and executes them with Playwright.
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
        diagnostics = Diagnostics()

        try:
            script_path = Path(input_data.script_path) if input_data.script_path else None

            # Persistence: Use provided content if available, otherwise check path
            if input_data.script_content:
                target_path = self.evidence_dir / f"{input_data.script_id}_script.py"
                target_path.write_text(input_data.script_content, encoding="utf-8")
            elif script_path and script_path.exists():
                target_path = script_path
            else:
                return {"status": "blocked", "error": "Script content or valid path missing."}

            res = run_playwright_script(str(target_path))
            logs.extend(res.logs)
            screenshots.extend(res.screenshots)
            status = res.status
            failure_classification = res.error

            # Simple diagnostic extraction
            if status == "failed" and res.stderr:
                diagnostics.error_message = res.stderr[:200]
                if "Locator" in res.stderr:
                    diagnostics.exception_type = "locator_error"
                elif "AssertionError" in res.stderr:
                    diagnostics.exception_type = "assertion_error"

        except Exception as exc:
            logger.exception("Execution agent failed")
            status = "blocked"
            failure_classification = "internal_error"
            logs.append(str(exc))
            diagnostics.exception_type = "internal_error"
            diagnostics.error_message = str(exc)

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
            diagnostics=diagnostics,
        )

        evidence_file = self.evidence_dir / f"execution_{output.execution_id}.txt"
        evidence_file.write_text("\n".join(logs), encoding="utf-8")

        # Persist execution record
        from app.database import SessionLocal
        from app.models.models import Execution as ExecutionModel

        db = SessionLocal()
        try:
            try:
                readable_id = next_readable_id(db, input_data.project_key, "execution")
            except Exception:
                readable_id = None
            exec_record = ExecutionModel(
                artifact_id=input_data.script_id,
                artifact_version=input_data.artifact_version,
                parent_execution_id=getattr(input_data, "parent_execution_id", None),
                status=status,
                duration_seconds=int(duration),
                logs="\n".join(logs),
                evidence_path=str(self.evidence_dir / f"execution_{output.execution_id}.txt"),
                script_content=input_data.script_content,
                script_path=input_data.script_path,
                checksum=input_data.checksum,
                readable_id=readable_id,
            )
            db.add(exec_record)
            db.commit()
            db.refresh(exec_record)
            output.execution_id = exec_record.id
        finally:
            db.close()

        return {"status": "success", "agent": self.name, "output": output.dict()}
