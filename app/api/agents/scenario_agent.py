"""Test Scenario Generation Agent - Independent agent for generating test scenarios from requirements."""

import logging
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.schemas import ScenarioInput, ScenarioOutput

logger = logging.getLogger("agentify.scenario_agent")


class ScenarioAgent(BaseAgent):
    """Test Scenario Generation Agent with direct input capability."""

    def __init__(self):
        self.name = "scenario_generation_agent"

    def validate_input(self, input_data: ScenarioInput) -> Optional[str]:
        if not input_data.requirement:
            return "Requirement must be provided."
        return None

    def run(self, input_data: ScenarioInput) -> Dict[str, Any]:
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            req = input_data.requirement
            output = ScenarioOutput(
                scenario_id=f"SCN-{hash(req.description) % 10000:04d}",
                title=f"Scenario: {req.title}",
                description=f"Test scenario derived from requirement: {req.title}",
                requirement_id=req.requirement_id,
                test_type="functional",
                steps=[
                    "Navigate to the relevant application feature.",
                    "Execute the described user action.",
                    "Observe the system behavior.",
                    "Compare actual results against expected results.",
                ],
                expected_results=[
                    "System behaves as specified in the requirement.",
                    "No errors or unexpected behavior occurs.",
                ],
            )
            return {"status": "success", "agent": self.name, "output": output.dict()}
        except Exception as exc:
            logger.exception("Scenario agent execution failed")
            return {"status": "blocked", "error": str(exc)}
