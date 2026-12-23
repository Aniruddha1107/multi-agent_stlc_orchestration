"""API routes for independent agents."""

from fastapi import APIRouter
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
