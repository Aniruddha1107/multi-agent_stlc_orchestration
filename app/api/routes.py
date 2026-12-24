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
from app.services.cost_tracker import tracker
from app.database import SessionLocal
from app.models.models import Execution as ExecutionModel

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

    with tracker.track(agent.name):
        return agent.run(request.input)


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
                    "artifact_id": row.artifact_id,
                    "status": row.status,
                    "duration_seconds": row.duration_seconds,
                    "logs": row.logs,
                    "evidence_path": row.evidence_path,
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

        # Find the artifact/script associated with this execution
        from app.api.agents.execution_agent import ExecutionAgent
        from app.schemas import ExecutionInput

        agent = ExecutionAgent()

        # We need to read the artifact to get script content
        artifact = db.execute(
            __import__("sqlalchemy").select(__import__("app.models.models", fromlist=["Artifact"]).Artifact).where(
                __import__("app.models.models", fromlist=["Artifact"]).Artifact.id == row.artifact_id
            )
        ).scalar_one_or_none()

        if not artifact:
            return {"status": "error", "message": f"Script artifact {row.artifact_id} not found"}

        script_content = artifact.data.get("script_content", "") if artifact.data else ""
        script_path = artifact.data.get("script_path", "") if artifact.data else ""

        execution_input = ExecutionInput(
            script_id=row.artifact_id,
            script_content=script_content,
            script_path=script_path,
            environment=body.environment,
            browser=body.browser,
        )

        result = agent.run(execution_input)
        return {"status": "success", "result": result}
    finally:
        db.close()
