"""Test Case Design Agent - Independent agent for designing detailed test cases from scenarios."""

import logging
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.api.agents.refinement_loop import (
    BaseRefinementAgent,
    ValidationResult,
    build_validation_result,
)
from app.schemas import TestCaseInput, TestCaseOutput

logger = logging.getLogger("agentify.test_case_agent")


class TestCaseAgent(BaseAgent, BaseRefinementAgent):
    """Test Case Design Agent with direct input capability and 3-generation refinement loop."""

    def __init__(self):
        BaseAgent.__init__(self)
        BaseRefinementAgent.__init__(self, "test_case_design_agent")
        self.name = "test_case_design_agent"

    def validate_input(self, input_data: TestCaseInput) -> Optional[str]:
        if not input_data.scenario:
            return "Scenario must be provided."
        return None

    def generate_initial(self, input_data: TestCaseInput) -> TestCaseOutput:
        """Generate initial test case from scenario (attempt 1)."""
        scn = input_data.scenario
        return TestCaseOutput(
            test_case_id=f"TC-{hash(scn.description) % 10000:04d}",
            scenario_id=scn.scenario_id,
            title=f"Test Case: {scn.title}",
            priority="medium",
            preconditions=["Application is accessible", "User is logged in"],
            steps=scn.steps,
            expected_results=scn.expected_results,
            test_data={"input": "sample_test_data"},
        )

    def validate_artifact(self, artifact: TestCaseOutput) -> ValidationResult:
        """Validate test case artifact for completeness and quality."""
        return build_validation_result(
            artifact,
            required_fields=["test_case_id", "scenario_id", "title", "priority", "preconditions", "steps", "expected_results", "test_data"],
            traceability_field="scenario_id",
            list_fields=["preconditions", "steps", "expected_results"],
            custom_validators=[
                lambda a: [
                    "Test case should have at least 3 preconditions"
                ] if len(a.preconditions) < 3 else [],
                lambda a: [
                    "Test case should have at least 3 test steps"
                ] if len(a.steps) < 3 else [],
                lambda a: [
                    "Test case should have at least 2 expected results"
                ] if len(a.expected_results) < 2 else [],
                lambda a: [
                    "Test data should contain meaningful test values"
                ] if not a.test_data or a.test_data.get("input") == "sample_test_data" else [],
                lambda a: [
                    "Priority must be one of: high, medium, low"
                ] if a.priority not in ["high", "medium", "low"] else [],
            ],
        )

    def refine_artifact(self, artifact: TestCaseOutput, validation: ValidationResult) -> TestCaseOutput:
        """Refine test case based on validation feedback."""
        refined_preconditions = artifact.preconditions.copy()
        refined_steps = artifact.steps.copy()
        refined_results = artifact.expected_results.copy()
        refined_test_data = artifact.test_data.copy()
        refined_priority = artifact.priority

        for error in validation.errors:
            if "at least 3 preconditions" in error:
                refined_preconditions = [
                    "Application is accessible and responsive",
                    "User has valid credentials and is logged in",
                    "Test environment is configured with required test data",
                    "No other test cases are running that could interfere",
                ]
            elif "at least 3 test steps" in error:
                refined_steps = [
                    "Navigate to the target feature from the main menu.",
                    "Enter the required input data as specified.",
                    "Execute the primary action under test.",
                    "Verify intermediate state if applicable.",
                    "Confirm final system state matches expectations.",
                ]
            elif "at least 2 expected results" in error:
                refined_results = [
                    "System processes the input correctly and returns the expected output.",
                    "No error messages or exceptions are displayed to the user.",
                    "Database records are updated as expected (if applicable).",
                ]
            elif "Test data should contain meaningful" in error:
                refined_test_data = {
                    "input": {"field1": "valid_value", "field2": "another_value"},
                    "expected_output": {"result": "success", "id": "generated_id"},
                    "test_user": "test_user_001",
                }
            elif "Priority must be one of" in error:
                refined_priority = "medium"

        return TestCaseOutput(
            test_case_id=artifact.test_case_id,
            scenario_id=artifact.scenario_id,
            title=artifact.title,
            priority=refined_priority,
            preconditions=refined_preconditions,
            steps=refined_steps,
            expected_results=refined_results,
            test_data=refined_test_data,
        )

    def run(self, input_data: TestCaseInput) -> Dict[str, Any]:
        """Execute the agent with 3-generation refinement loop."""
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            return self.run_with_refinement(input_data)
        except Exception as exc:
            logger.exception("Test case agent execution failed")
            return {"status": "blocked", "error": str(exc)}
