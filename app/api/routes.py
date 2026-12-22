"""API routes for independent agents."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.agents.jira_agent import JiraAgent
from app.api.agents.requirement_agent import RequirementAgent
from app.api.agents.scenario_agent import ScenarioAgent
from app.api.agents.test_case_agent import TestCaseAgent
from app.api.agents.automation_agent import AutomationAgent
from app.api.agents.execution_agent import ExecutionAgent
from app.api.agents.reporting_agent import ReportingAgent

router = APIRouter()

# Instantiate agents
jira_agent = JiraAgent()
requirement_agent = RequirementAgent()
scenario_agent = ScenarioAgent()
test_case_agent = TestCaseAgent()
automation_agent = AutomationAgent()
execution_agent = ExecutionAgent()
reporting_agent = ReportingAgent()

agent_map = {
    "jira": jira_agent,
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

    return agent.run(request.input)


@router.get("/agents")
async def list_agents():
    return {"agents": list(agent_map.keys())}
