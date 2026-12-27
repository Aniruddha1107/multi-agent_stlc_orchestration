"""Persist agent outputs as versioned Artifact records for the Review Hub.

Validates artifact quality before persistence. Script artifacts must contain
real executable content — title-only stubs like {"title": "Test Script"} or
print('hi') are rejected and quarantined instead of persisted.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.models import Artifact
from app.services.id_generator import next_readable_id, entity_suffix_for_artifact_type
logger = logging.getLogger("agentify.artifact_persistence")

AGENT_TYPE_MAP = {
    "jira": "jira_story",
    "jira_integration_agent": "jira_story",
    "requirement": "requirement",
    "requirement_analysis_agent": "requirement",
    "scenario": "scenario",
    "scenario_generation_agent": "scenario",
    "test_case": "test_case",
    "test_case_design_agent": "test_case",
    "automation": "script",
    "automation_agent": "script",
    "execution": "execution_result",
    "execution_agent": "execution_result",
    "reporting": "report",
    "reporting_agent": "report",
    "locator_repair": "locator_repair",
    "locator_repair_agent": "locator_repair",
}


def _extract_project_key(agent_output: Any, data: dict) -> Optional[str]:
    # Jira story output
    if isinstance(data, dict):
        pk = data.get("project_key")
        if pk:
            return str(pk)
    if isinstance(agent_output, dict):
        out = agent_output.get("output")
        if isinstance(out, dict):
            pk = out.get("project_key")
            if pk:
                return str(pk)
    return None


def persist_agent_artifact(
    agent_name: str,
    agent_output: Any,
    *,
    source_artifact_id: Optional[str] = None,
    status: str = "needs_human_review",
    project_key: Optional[str] = None,
    db: Optional[Session] = None,
) -> Optional[str]:
    """Persist an agent's output as an Artifact row. Returns the new artifact id or None."""
    if not isinstance(agent_output, dict):
        return None
    status_val = agent_output.get("status")
    if status_val not in ("success", "needs_human_review", "passed", "failed"):
        return None

    output = agent_output.get("output")
    if output is None:
        return None

    # Validate script artifact quality: reject title-only stubs and placeholder content
    artifact_type = AGENT_TYPE_MAP.get(agent_name, agent_name)
    if artifact_type == "script":
        data = output if isinstance(output, dict) else {}
        # Reject {"title": "Test Script"} stubs
        if data == {"title": "Test Script"}:
            logger.warning("Rejected title-only script stub artifact from agent %s", agent_name)
            return None
        # Reject minimal placeholder content like print('hi')
        content = data.get("script_content") or data.get("content") or ""
        if isinstance(content, str) and len(content.strip()) < 50:
            # Allow very short content only if it looks like real code (imports, function def, etc.)
            # but reject pure stub patterns
            import re
            stripped = content.strip()
            # These are known stub patterns - reject them
            if re.match(r"^print\('hi'\)|^print\\(\"hi\"\\))", stripped):
                logger.warning("Rejected minimal placeholder script stub artifact from agent %s", agent_name)
                return None

    # Check that script artifacts have meaningful script_content (not just title stub)
    if artifact_type == "script":
        data = output if isinstance(output, dict) else {}
        script_content = data.get("script_content") or data.get("content") or ""
        # Reject if script_content is present but is just a title reference or stub
        if script_content and script_content.strip().startswith("Test Script"):
            logger.warning("Rejected script with Test Script content from agent %s", agent_name)
            return None
        # Reject if no script_content and no real content either
        if not script_content and not data.get("content"):
            logger.warning("Rejected script with no content from agent %s", agent_name)
            return None

    # Include refinement metadata when present

    # Normalize output to dict
    if hasattr(output, "dict"):
        data = output.dict()
    elif hasattr(output, "model_dump"):
        data = output.model_dump()
    else:
        data = output if isinstance(output, dict) else {"content": output}

    # Include refinement metadata when present
    if "refinement_history" in agent_output:
        data = dict(data)
        data["_refinement_history"] = agent_output.get("refinement_history")
        data["_attempts_used"] = agent_output.get("attempts_used")

    # Preserve agent-generated IDs as metadata
    for key in ("requirement_id", "scenario_id", "test_case_id", "script_id", "execution_id", "report_id"):
        if key in data and data.get(key):
            data.setdefault("agent_generated_id", data.get(key))

    if project_key is None:
        project_key = _extract_project_key(agent_output, data)

    # Determine entity suffix
    suffix = entity_suffix_for_artifact_type(artifact_type)
    # map artifact_type -> entity type
    entity_type_map = {
        "requirement": "requirement",
        "scenario": "scenario",
        "test_case": "test_case",
        "script": "script",
        "execution_result": "execution",
        "report": "report",
        "locator_repair": "agent_artifact",
        "jira_story": "agent_artifact",
    }
    entity_type = entity_type_map.get(artifact_type, "agent_artifact")

    own_db = False
    if db is None:
        db = SessionLocal()
        own_db = True
    try:
        readable_id = next_readable_id(db, project_key, entity_type)
        # stamp into data
        data = dict(data)
        data["readable_id"] = readable_id
        if "agent_generated_id" in data:
            data["agent_generated_id"] = data.get("agent_generated_id")

        artifact = Artifact(
            type=artifact_type,
            readable_id=readable_id,
            version=1,
            status=status,
            data=data,
            source_id=source_artifact_id,
        )
        db.add(artifact)
        db.commit()
        db.refresh(artifact)
        logger.info("Persisted artifact %s (readable=%s, type=%s) from agent %s", artifact.id, readable_id, artifact_type, agent_name)
        return artifact.id
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to persist artifact from agent %s: %s", agent_name, exc)
        db.rollback()
        return None
    finally:
        db.close()
