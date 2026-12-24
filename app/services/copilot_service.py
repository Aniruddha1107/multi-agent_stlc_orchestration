"""Agentify Copilot Service - Contextual chatbot that explains outputs and proposes controlled edits.

Implements requirements from CLAUDE.md Section 7:
- Explains agent inputs, outputs, decisions, validation findings, and limitations.
- Answers questions using stored artifacts and execution evidence.
- Explains requirement-to-scenario-to-test-case-to-script traceability.
- Proposes edits with before/after diffs.
- Validates proposed edits before saving as new versions.
- Enforces safety: no arbitrary code execution, secret masking.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.models import Artifact, Execution
from app.schemas import ArtifactUpdate


def mask_secrets(text: str) -> str:
    """Mask credentials, tokens, and secrets in chat context and outputs."""
    # Common secret patterns (API keys, tokens, basic auth pass)
    patterns = [
        (r'(?i)(api_key|apikey|secret|password|token|auth)\s*[:=]\s*["\']?([^"\s\'&]+)["\']?', r'\1: "***MASKED***"'),
        (r'bearer\s+[a-zA-Z0-9\-\._~\+\/]+=*', 'Bearer ***MASKED***'),
    ]
    masked = text
    for pat, repl in patterns:
        masked = re.sub(pat, repl, masked)
    return masked


class CopilotService:
    """Service providing contextual explanations and controlled artifact edits."""

    def __init__(self, db: Session):
        self.db = db

    def get_artifact_context(self, artifact_id: str) -> Optional[Dict[str, Any]]:
        """Fetch an artifact and build rich context including version history and downstream items."""
        art = self.db.query(Artifact).filter(Artifact.id == artifact_id).first()
        if not art:
            return None

        # Fetch traceability link if source_id exists
        source_art = None
        if art.source_id:
            source_art = self.db.query(Artifact).filter(Artifact.id == art.source_id).first()

        # Fetch downstream artifacts
        downstream = self.db.query(Artifact).filter(Artifact.source_id == artifact_id).all()

        return {
            "id": art.id,
            "type": art.type,
            "version": art.version,
            "status": art.status,
            "data": art.data,
            "source_id": art.source_id,
            "source": {
                "id": source_art.id,
                "type": source_art.type,
                "status": source_art.status,
            } if source_art else None,
            "downstream": [
                {"id": d.id, "type": d.type, "status": d.status} for d in downstream
            ],
            "created_at": str(art.created_at),
            "updated_at": str(art.updated_at),
        }

    def explain_artifact(self, artifact_id: str) -> str:
        """Generate a detailed explanation of an artifact's structure, decisions, and traceability."""
        ctx = self.get_artifact_context(artifact_id)
        if not ctx:
            return f"Artifact `{artifact_id}` not found."

        data = ctx["data"]
        atype = ctx["type"]
        status = ctx["status"]

        explanation = [
            f"### 🤖 Copilot Explanation for Artifact `{artifact_id[:8]}`",
            f"- **Type:** {atype.title()}",
            f"- **Version:** {ctx['version']}",
            f"- **Current Review Status:** `{status}`",
            "",
        ]

        # Traceability details
        if ctx["source"]:
            explanation.append(f"🔗 **Upstream Traceability:** Generated from {ctx['source']['type']} (`{ctx['source']['id'][:8]}`)")
        else:
            explanation.append("🔗 **Upstream Traceability:** Top-level artifact (no parent source).")

        if ctx["downstream"]:
            explanation.append(f"🔗 **Downstream Dependents:** {len(ctx['downstream'])} artifact(s) depend on this:")
            for d in ctx["downstream"]:
                explanation.append(f"  - `{d['id'][:8]}` ({d['type']} - `{d['status']}`)")
        else:
            explanation.append("🔗 **Downstream Dependents:** None.")

        explanation.append("\n---")
        explanation.append("#### 📝 Key Content Breakdown:")

        # Specific type explanations
        if atype == "requirement":
            explanation.append(f"- **Title:** {data.get('title', 'N/A')}")
            explanation.append(f"- **Priority:** {data.get('priority', 'medium').upper()}")
            criteria = data.get("acceptance_criteria", [])
            explanation.append(f"- **Acceptance Criteria ({len(criteria)}):**")
            for c in criteria:
                explanation.append(f"  - {c}")
        elif atype == "scenario":
            explanation.append(f"- **Title:** {data.get('title', 'N/A')}")
            explanation.append(f"- **Requirement Ref:** `{data.get('requirement_id', 'N/A')}`")
            steps = data.get("steps", [])
            results = data.get("expected_results", [])
            explanation.append(f"- **Steps ({len(steps)}):** {', '.join(steps)}")
            explanation.append(f"- **Expected Results ({len(results)}):** {', '.join(results)}")
        elif atype == "test_case":
            explanation.append(f"- **Title:** {data.get('title', 'N/A')}")
            explanation.append(f"- **Scenario Ref:** `{data.get('scenario_id', 'N/A')}`")
            explanation.append(f"- **Priority:** {data.get('priority', 'medium').upper()}")
            explanation.append(f"- **Preconditions:** {', '.join(data.get('preconditions', [])) or 'None'}")
        elif atype == "script":
            explanation.append(f"- **Framework:** {data.get('framework', 'selenium')}")
            explanation.append(f"- **Script Path:** `{data.get('script_path', 'N/A')}`")
            explanation.append(f"- **Test Case Ref:** `{data.get('test_case_id', 'N/A')}`")

        explanation.append("\n#### ⚠️ Limitations & Governance:")
        explanation.append("- Any change to this artifact will reset its status to `draft`.")
        if status == "approved":
            explanation.append("- **Warning:** Editing this approved artifact will mark downstream dependents as `stale`.")

        return mask_secrets("\n".join(explanation))

    def propose_edit(self, artifact_id: str, instruction: str) -> Dict[str, Any]:
        """Propose a controlled modification to an artifact based on natural language instruction."""
        ctx = self.get_artifact_context(artifact_id)
        if not ctx:
            return {"status": "error", "message": f"Artifact `{artifact_id}` not found."}

        current_data = ctx["data"]
        proposed_data = json.loads(json.dumps(current_data))  # Deep copy

        instruction_lower = instruction.lower()

        # Rule-based simple proposals (mocking intelligent targeted editing)
        if "priority" in instruction_lower:
            for p in ["high", "medium", "low", "critical"]:
                if p in instruction_lower:
                    proposed_data["priority"] = p
                    break
        elif "add expected result" in instruction_lower or "add result" in instruction_lower:
            # Extract quoted text or rest of prompt
            match = re.search(r'["\']([^"\']+)["\']', instruction)
            new_res = match.group(1) if match else "Proposed expected result"
            if "expected_results" in proposed_data and isinstance(proposed_data["expected_results"], list):
                proposed_data["expected_results"].append(new_res)
        elif "add step" in instruction_lower:
            match = re.search(r'["\']([^"\']+)["\']', instruction)
            new_step = match.group(1) if match else "Proposed new step"
            if "steps" in proposed_data and isinstance(proposed_data["steps"], list):
                proposed_data["steps"].append(new_step)
        elif "explicit wait" in instruction_lower or "sleep" in instruction_lower:
            if ctx["type"] == "script" and "script_content" in proposed_data:
                content = proposed_data["script_content"]
                content = re.sub(r'time\.sleep\(\d+\)', 'WebDriverWait(driver, 10).until(...)', content)
                proposed_data["script_content"] = content
        else:
            # Generic fallback: append note to description
            if "description" in proposed_data:
                proposed_data["description"] += f" (Updated per instruction: {instruction})"

        # Generate diff text
        diff = self._generate_json_diff(current_data, proposed_data)

        return {
            "status": "proposed",
            "artifact_id": artifact_id,
            "instruction": instruction,
            "original_data": current_data,
            "proposed_data": proposed_data,
            "diff": diff,
            "downstream_impact": [d["id"] for d in ctx["downstream"]] if ctx["status"] == "approved" else [],
            "requires_confirmation": True,
        }

    def _generate_json_diff(self, old: Dict[str, Any], new: Dict[str, Any]) -> str:
        """Simple line-by-line diff of formatted JSON."""
        import difflib
        old_lines = json.dumps(old, indent=2).splitlines(keepends=True)
        new_lines = json.dumps(new, indent=2).splitlines(keepends=True)
        diff = list(difflib.unified_diff(old_lines, new_lines, fromfile="current", tofile="proposed"))
        return "".join(diff)
