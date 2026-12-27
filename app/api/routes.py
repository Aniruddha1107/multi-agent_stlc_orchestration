"""API routes for independent agents."""

from fastapi import APIRouter, Path as FastPath
from pydantic import BaseModel

from app.api.agents.jira_agent import JiraAgent
from app.api.agents.locator_repair_agent import LocatorRepairAgent
from app.api.agents.requirement_agent import RequirementAgent
from app.api.agents.scenario_agent import ScenarioAgent
from app.api.agents.test_case_agent import TestCaseAgent
from app.api.agents.automation_agent import AutomationAgent
from app.api.agents.execution_agent import ExecutionAgent
from app.api.agents.reporting_agent import ReportingAgent
from app.schemas import (
    RequirementInput,
    ScenarioInput,
    TestCaseInput,
    AutomationInput,
    ExecutionInput,
    ReportInput,
)
from app.services.cost_tracker import tracker
from app.database import SessionLocal
from app.models.models import Execution as ExecutionModel
from app.services.artifact_persistence import persist_agent_artifact

router = APIRouter()

# Instantiate agents
jira_agent = JiraAgent()
locator_repair_agent = LocatorRepairAgent()
requirement_agent = RequirementAgent()
scenario_agent = ScenarioAgent()
test_case_agent = TestCaseAgent()
automation_agent = AutomationAgent()
execution_agent = ExecutionAgent()
reporting_agent = ReportingAgent()

agent_map = {
    "jira": jira_agent,
    "locator_repair": locator_repair_agent,
    "requirement": requirement_agent,
    "scenario": scenario_agent,
    "test_case": test_case_agent,
    "automation": automation_agent,
    "execution": execution_agent,
    "reporting": reporting_agent,
}


class AgentRequest(BaseModel):
    agent: str
    input: dict


@router.post("/agents/run")
async def run_agent(request: AgentRequest):
    agent = agent_map.get(request.agent)
    if not agent:
        return {"status": "error", "message": f"Unknown agent: {request.agent}"}

    # Convert dict input to the appropriate Pydantic schema for the agent
    input_dict = request.input
    try:
        if request.agent == "requirement":
            validated_input = RequirementInput(**input_dict)
        elif request.agent == "scenario":
            validated_input = ScenarioInput(**input_dict)
        elif request.agent == "test_case":
            validated_input = TestCaseInput(**input_dict)
        elif request.agent == "automation":
            validated_input = AutomationInput(**input_dict)
        elif request.agent == "execution":
            validated_input = ExecutionInput(**input_dict)
        elif request.agent == "reporting":
            validated_input = ReportInput(**input_dict)
        else:
            validated_input = input_dict
    except Exception as exc:
        logger = __import__("logging").getLogger("agentify.routes")
        logger.exception("Failed to validate input for agent %s", request.agent)
        return {"status": "error", "message": f"Invalid input for agent {request.agent}: {str(exc)}"}

    with tracker.track(agent.name):
        result = agent.run(validated_input)
    # Persist agent output as a reviewable Artifact so it appears in the Artifact Review Hub.
    try:
        persist_agent_artifact(request.agent, result)
    except Exception:
        pass
    return result


@router.get("/costs")
async def get_costs():
    """Return cost/latency summary for agent invocations."""
    return tracker.summary()


@router.post("/costs/reset")
async def reset_costs():
    """Reset the cost/latency tracker records."""
    tracker.reset()
    return {"status": "reset"}


@router.get("/agents")
async def list_agents():
    return {"agents": list(agent_map.keys())}


# ---------------------------------------------------------------------------
# Execution / rerun endpoints
# ---------------------------------------------------------------------------


@router.get("/executions")
async def list_executions():
    """List all execution records (previous runs) for comparison/rerun selection."""
    db = SessionLocal()
    try:
        rows = db.query(ExecutionModel).order_by(ExecutionModel.created_at.desc()).all()
        return {
            "executions": [
                {
                    "id": row.id,
                    "readable_id": row.readable_id,
                    "artifact_id": row.artifact_id,
                    "status": row.status,
                    "duration_seconds": row.duration_seconds,
                    "logs": row.logs,
                    "evidence_path": row.evidence_path,
                    "execution_type": getattr(row, "execution_type", None) or "standard",
                    "parent_execution_id": getattr(row, "parent_execution_id", None),
                    "project_key": getattr(row, "project_key", None),
                    "script_path": getattr(row, "script_path", None),
                    "checksum": getattr(row, "checksum", None),
                    "script_content": getattr(row, "script_content", None),
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in rows
            ]
        }
    finally:
        db.close()


class RerunRequest(BaseModel):
    environment: str = "qa"
    browser: str = "chrome"


@router.post("/executions/{execution_id}/rerun")
async def rerun_execution(
    execution_id: str = FastPath(...),
    body: RerunRequest = RerunRequest(),
):
    """Rerun a previously saved execution independently. Creates a new immutable run record."""
    db = SessionLocal()
    try:
        row = db.query(ExecutionModel).filter(ExecutionModel.id == execution_id).first()
        if not row:
            return {"status": "error", "message": f"Execution {execution_id} not found"}

        from app.api.agents.execution_agent import ExecutionAgent
        from app.schemas import ExecutionInput

        agent = ExecutionAgent()

        # Prioritize script content stored directly on execution record, falling back to artifact data or path
        script_content = row.script_content or ""
        script_path = row.script_path or ""
        checksum = row.checksum or ""

        artifact_id = row.artifact_id
        if not script_content and artifact_id:
            artifact = db.execute(
                __import__("sqlalchemy").select(__import__("app.models.models", fromlist=["Artifact"]).Artifact).where(
                    __import__("app.models.models", fromlist=["Artifact"]).Artifact.id == artifact_id
                )
            ).scalar_one_or_none()
            if artifact and artifact.data:
                script_content = artifact.data.get("script_content", script_content)
                script_path = artifact.data.get("script_path", script_path)
                checksum = artifact.data.get("checksum", checksum)

        if not script_content and script_path:
            import pathlib
            p = pathlib.Path(script_path)
            if p.exists():
                script_content = p.read_text(encoding="utf-8")

        if not script_content:
            return {
                "status": "error",
                "message": f"Script content is unavailable for execution {execution_id}. Artifact or script file missing.",
            }

        # Derive project_key from the artifact data if available, so rerun records
        # get a proper readable_id instead of falling back to None/project_key=None
        project_key_from_artifact = None
        if row.artifact_id:
            from app.models.models import Artifact as ArtifactModel
            artifact = db.query(ArtifactModel).filter(ArtifactModel.id == row.artifact_id).first()
            if artifact and artifact.data:
                project_key_from_artifact = artifact.data.get("project_key")

        execution_input = ExecutionInput(
            script_id=row.artifact_id,
            script_content=script_content,
            script_path=script_path,
            checksum=checksum,
            artifact_version=row.artifact_version,
            environment=body.environment,
            browser=body.browser,
            parent_execution_id=row.id,
            project_key=project_key_from_artifact,
        )

        result = agent.run(execution_input)
        return {"status": "success", "result": result}
    finally:
        db.close()
