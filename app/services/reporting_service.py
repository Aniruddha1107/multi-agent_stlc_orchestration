"""Agentify Reporting Service - Consolidated report generation.

Supports JSON, Markdown, HTML, and PDF formats.
Consolidates data from executions, artifacts, and traceability links.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.models import Artifact, Execution


class ReportingService:
    """Service for gathering data and generating multi-format reports."""

    def __init__(self, db: Session):
        self.db = db

    def gather_report_data(self, execution_ids: List[str]) -> Dict[str, Any]:
        """Gather all relevant data for the specified executions."""
        executions = self.db.query(Execution).filter(Execution.id.in_(execution_ids)).all()

        report_data = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "summary": {
                "total": len(executions),
                "passed": sum(1 for e in executions if e.status == "passed"),
                "failed": sum(1 for e in executions if e.status == "failed"),
                "blocked": sum(1 for e in executions if e.status == "blocked"),
                "skipped": sum(1 for e in executions if e.status == "skipped"),
            },
            "executions": []
        }

        for exe in executions:
            # Fetch related artifact (script)
            script_art = self.db.query(Artifact).filter(Artifact.id == exe.artifact_id).first()

            # Fetch parent test case if available
            test_case_art = None
            if script_art and script_art.source_id:
                test_case_art = self.db.query(Artifact).filter(Artifact.id == script_art.source_id).first()

            exe_info = {
                "execution_id": exe.id,
                "status": exe.status,
                "duration_seconds": exe.duration_seconds,
                "created_at": exe.created_at.isoformat(),
                "artifact": {
                    "id": script_art.id,
                    "type": script_art.type,
                    "version": script_art.version,
                } if script_art else None,
                "test_case": {
                    "id": test_case_art.id,
                    "title": test_case_art.data.get("title", "N/A"),
                } if test_case_art else None,
                "logs_preview": (exe.logs[:500] + "...") if exe.logs and len(exe.logs) > 500 else exe.logs
            }
            report_data["executions"].append(exe_info)

        return report_data

    def generate_markdown(self, data: Dict[str, Any]) -> str:
        """Generate Markdown report content."""
        summary = data["summary"]
        md = [
            f"# Agentify Test Execution Report",
            f"**Generated at:** {data['generated_at']}",
            "",
            "## Summary",
            f"- **Total Executions:** {summary['total']}",
            f"- **Passed:** {summary['passed']} ✅",
            f"- **Failed:** {summary['failed']} ❌",
            f"- **Blocked:** {summary['blocked']} ✋",
            f"- **Skipped:** {summary['skipped']} ⏭",
            "",
            "## Execution Details",
            "| ID | Test Case | Status | Duration |",
            "| :--- | :--- | :--- | :--- |"
        ]

        for exe in data["executions"]:
            tc_title = exe["test_case"]["title"] if exe["test_case"] else "N/A"
            md.append(f"| {exe['execution_id'][:8]} | {tc_title} | {exe['status'].upper()} | {exe['duration_seconds']}s |")

        return "\n".join(md)

    def generate_html(self, data: Dict[str, Any]) -> str:
        """Generate HTML report content."""
        summary = data["summary"]
        rows = ""
        for exe in data["executions"]:
            tc_title = exe["test_case"]["title"] if exe["test_case"] else "N/A"
            status_color = "#28a745" if exe["status"] == "passed" else "#dc3545" if exe["status"] == "failed" else "#6c757d"
            rows += f"""
            <tr>
                <td>{exe['execution_id'][:8]}</td>
                <td>{tc_title}</td>
                <td style="color: {status_color}; font-weight: bold;">{exe['status'].upper()}</td>
                <td>{exe['duration_seconds']}s</td>
            </tr>
            """

        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: sans-serif; margin: 40px; color: #333; }}
                h1 {{ color: #007bff; }}
                table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
                th, td {{ padding: 12px; border: 1px solid #dee2e6; text-align: left; }}
                th {{ background-color: #f8f9fa; }}
                .summary {{ display: flex; gap: 20px; margin-bottom: 30px; }}
                .summary-item {{ padding: 15px; border-radius: 8px; border: 1px solid #eee; flex: 1; text-align: center; }}
            </style>
        </head>
        <body>
            <h1>Agentify Test Execution Report</h1>
            <p>Generated at: {data['generated_at']}</p>

            <div class="summary">
                <div class="summary-item"><b>Total</b><br>{summary['total']}</div>
                <div class="summary-item" style="color: #28a745"><b>Passed</b><br>{summary['passed']}</div>
                <div class="summary-item" style="color: #dc3545"><b>Failed</b><br>{summary['failed']}</div>
            </div>

            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>Test Case</th>
                        <th>Status</th>
                        <th>Duration</th>
                    </tr>
                </thead>
                <tbody>
                    {rows}
                </tbody>
            </table>
        </body>
        </html>
        """
        return html
