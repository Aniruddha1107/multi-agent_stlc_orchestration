"""Test Case Design Agent - Independent agent for designing detailed test cases from scenarios."""

import logging
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.schemas import TestCaseInput, TestCaseOutput

logger = logging.getLogger("agentify.test_case_agent")


class TestCaseAgent(BaseAgent):
    """Test Case Design Agent with direct input capability."""

    def __init__(self):
        self.name = "test_case_design_agent"

    def validate_input(self, input_data: TestCaseInput) -> Optional[str]:
        if not input_data.scenario:
            return "Scenario must be provided."
        return None

    def run(self, input_data: TestCaseInput) -> Dict[str, Any]:
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            scn = input_data.scenario
            output = TestCaseOutput(
                test_case_id=f"TC-{hash(scn.description) % 10000:04d}",
                scenario_id=scn.scenario_id,
                title=f"Test Case: {scn.title}",
                priority="medium",
                preconditions=["Application is accessible", "User is logged in"],
                steps=scn.steps,
                expected_results=scn.expected_results,
                test_data={"input": "sample_test_data"},
            )
            return {"status": "success", "agent": self.name, "output": output.dict()}
        except Exception as exc:
            logger.exception("Test case agent execution failed")
            return {"status": "blocked", "error": str(exc)}
