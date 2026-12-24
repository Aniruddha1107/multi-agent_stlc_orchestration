"""Reporting Agent - Independent agent for generating consolidated reports."""

import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.schemas import ReportInput, ReportOutput
from app.services.reporting_service import ReportingService
from app.database import SessionLocal

logger = logging.getLogger("agentify.reporting_agent")

REPORT_DIR = Path("artifacts/reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)


class ReportingAgent(BaseAgent):
    """Reporting Agent with direct input capability.

    Supports direct report generation from supplied execution data,
    not requiring the entire workflow to have run in the current session.
    """

    def __init__(self):
        self.name = "reporting_agent"

    def validate_input(self, input_data: ReportInput) -> Optional[str]:
        if input_data.format not in ("json", "markdown", "html", "pdf"):
            return "Report format must be one of: json, markdown, html, pdf."
        return None

    def run(self, input_data: ReportInput) -> Dict[str, Any]:
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            report_content = self._generate_report(input_data)
            report_id = f"REP-{int(datetime.utcnow().timestamp())}"
            file_path = str(REPORT_DIR / f"{report_id}.{input_data.format}")

            if input_data.format == "json":
                REPORT_DIR.joinpath(f"{report_id}.json").write_text(report_content, encoding="utf-8")
            elif input_data.format == "markdown":
                REPORT_DIR.joinpath(f"{report_id}.md").write_text(report_content, encoding="utf-8")
            elif input_data.format == "html":
                REPORT_DIR.joinpath(f"{report_id}.html").write_text(report_content, encoding="utf-8")
            else:
                # PDF format via ReportLab
                try:
                    from reportlab.pdfgen import canvas as pdf_canvas
                    c = pdf_canvas.Canvas(file_path)
                    c.drawString(100, 750, f"Agentify Test Execution Report ({report_id})")
                    c.drawString(100, 730, f"Generated: {datetime.utcnow().isoformat()}")
                    y = 700
                    for line in report_content.splitlines()[:30]:
                        c.drawString(100, y, line[:80])
                        y -= 15
                    c.save()
                except ImportError:
                    # Fallback if ReportLab not available
                    REPORT_DIR.joinpath(f"{report_id}.pdf").write_text(report_content, encoding="utf-8")

            output = ReportOutput(
                report_id=report_id,
                format=input_data.format,
                content=report_content,
                file_path=file_path,
            )
            return {"status": "success", "agent": self.name, "output": output.dict()}
        except Exception as exc:
            logger.exception("Reporting agent execution failed")
            return {"status": "blocked", "error": str(exc)}

    def _generate_report(self, input_data: ReportInput) -> str:
        # Try gathering real data from DB if available
        db = None
        try:
            db = SessionLocal()
            service = ReportingService(db)
            data = service.gather_report_data(input_data.execution_ids)

            if input_data.format == "json":
                return json.dumps(data, indent=2)
            elif input_data.format == "markdown":
                return service.generate_markdown(data)
            elif input_data.format == "html":
                return service.generate_html(data)
            else:
                return service.generate_markdown(data)  # Base for PDF
        except Exception as exc:
            logger.warning(f"Could not gather DB data for report, using fallback: {exc}")
            # Fallback to direct input formatting if DB session fails
            if input_data.format == "json":
                return json.dumps({
                    "report_id": f"REP-{int(datetime.utcnow().timestamp())}",
                    "format": input_data.format,
                    "execution_ids": input_data.execution_ids,
                    "generated_at": str(datetime.utcnow()),
                    "status": "generated_fallback",
                }, indent=2)
            elif input_data.format == "markdown":
                return f"""# Test Execution Report (Fallback)
Generated: {datetime.utcnow()}
Execution IDs: {', '.join(input_data.execution_ids) or 'None'}
Format: {input_data.format}
"""
            elif input_data.format == "html":
                return f"""<html><body><h1>Test Report</h1><p>Generated: {datetime.utcnow()}</p></body></html>"""
            return "Test Execution Report Content"
        finally:
            if db:
                db.close()

