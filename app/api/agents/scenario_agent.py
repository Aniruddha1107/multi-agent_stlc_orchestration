"""Test Scenario Generation Agent - Independent agent for generating test scenarios from requirements."""

import logging
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.api.agents.refinement_loop import (
    BaseRefinementAgent,
    ValidationResult,
    build_validation_result,
)
from app.schemas import ScenarioInput, ScenarioOutput

logger = logging.getLogger("agentify.scenario_agent")


class ScenarioAgent(BaseAgent, BaseRefinementAgent):
    """Test Scenario Generation Agent with direct input capability and 3-generation refinement loop."""

    def __init__(self):
        BaseAgent.__init__(self)
        BaseRefinementAgent.__init__(self, "scenario_generation_agent")
        self.name = "scenario_generation_agent"

    def validate_input(self, input_data: ScenarioInput) -> Optional[str]:
        if not input_data.requirement:
            return "Requirement must be provided."
        return None

    def generate_initial(self, input_data: ScenarioInput) -> ScenarioOutput:
        """Generate initial scenario from requirement (attempt 1)."""
        req = input_data.requirement
        return ScenarioOutput(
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

    def validate_artifact(self, artifact: ScenarioOutput) -> ValidationResult:
        """Validate scenario artifact for completeness and quality."""
        return build_validation_result(
            artifact,
            required_fields=["scenario_id", "title", "description", "requirement_id"],
            traceability_field="requirement_id",
            list_fields=["steps", "expected_results"],
            custom_validators=[
                lambda a: [
                    "Scenario should have at least 3 test steps"
                ] if len(a.steps) < 3 else [],
                lambda a: [
                    "Scenario description should be more detailed (min 30 chars)"
                ] if len(a.description) < 30 else [],
                lambda a: [
                    "Expected results should be specific and measurable"
                ] if any(len(r) < 10 for r in a.expected_results) else [],
            ],
        )

    def refine_artifact(self, artifact: ScenarioOutput, validation: ValidationResult) -> ScenarioOutput:
        """Refine scenario based on validation feedback."""
        refined_steps = artifact.steps.copy()
        refined_results = artifact.expected_results.copy()
        refined_description = artifact.description

        for error in validation.errors:
            if "at least 3 test steps" in error:
                # Add more specific steps
                refined_steps = [
                    "Open the application and navigate to the target feature.",
                    "Enter valid input data as specified in the requirement.",
                    "Trigger the action under test.",
                    "Verify the system response matches expected behavior.",
                    "Check for error messages or unexpected side effects.",
                ]
            elif "description should be more detailed" in error:
                refined_description = (
                    f"Test scenario derived from requirement: {artifact.title}. "
                    "This scenario covers the primary happy path described in the requirement. "
                    "Additional edge cases should be covered in separate scenarios."
                )
            elif "Expected results should be specific" in error:
                refined_results = [
                    "System processes the input without errors and produces the expected output.",
                    "Response time is within acceptable limits (< 2 seconds).",
                    "No data corruption or state inconsistency occurs.",
                ]

        return ScenarioOutput(
            scenario_id=artifact.scenario_id,
            title=artifact.title,
            description=refined_description,
            requirement_id=artifact.requirement_id,
            test_type=artifact.test_type,
            steps=refined_steps,
            expected_results=refined_results,
        )

    def run(self, input_data: ScenarioInput) -> Dict[str, Any]:
        """Execute the agent with 3-generation refinement loop."""
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            return self.run_with_refinement(input_data)
        except Exception as exc:
            logger.exception("Scenario agent execution failed")
            return {"status": "blocked", "error": str(exc)}
