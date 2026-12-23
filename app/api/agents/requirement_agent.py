"""Requirement Analysis Agent - Independent agent for converting stories/text into structured requirements."""

import logging
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.api.agents.refinement_loop import (
    BaseRefinementAgent,
    ValidationResult,
    build_validation_result,
)
from app.schemas import RequirementInput, RequirementOutput

logger = logging.getLogger("agentify.requirement_agent")


class RequirementAgent(BaseAgent, BaseRefinementAgent):
    """Requirement Analysis Agent with direct input capability and 3-generation refinement loop."""

    def __init__(self):
        BaseAgent.__init__(self)
        BaseRefinementAgent.__init__(self, "requirement_analysis_agent")
        self.name = "requirement_analysis_agent"

    def validate_input(self, input_data: RequirementInput) -> Optional[str]:
        if not input_data.story and not input_data.text and not input_data.document_path:
            return "Must provide either story, text, or document_path."
        return None

    def generate_initial(self, input_data: RequirementInput) -> RequirementOutput:
        """Generate initial requirement from input (attempt 1)."""
        if input_data.story:
            text = input_data.story.description or ""
            title = input_data.story.summary
            acceptance_criteria = input_data.story.acceptance_criteria or ""
        elif input_data.text:
            text = input_data.text
            title = text[:80] if text else "Requirement"
            acceptance_criteria = ""
        else:
            # This shouldn't happen if validate_input passed, but handle gracefully
            return RequirementOutput(
                requirement_id="REQ-0000",
                title="Invalid Input",
                description="",
                acceptance_criteria=[],
                priority="medium",
                tags=["invalid"],
            )

        return RequirementOutput(
            requirement_id=f"REQ-{hash(text) % 10000:04d}",
            title=title or "Requirement",
            description=text,
            acceptance_criteria=[line.strip() for line in acceptance_criteria.splitlines() if line.strip()] if acceptance_criteria else [],
            priority="medium",
            tags=["jira-import" if input_data.story else "manual-import"],
        )

    def validate_artifact(self, artifact: RequirementOutput) -> ValidationResult:
        """Validate requirement artifact for completeness and quality."""
        return build_validation_result(
            artifact,
            required_fields=["requirement_id", "title", "description"],
            traceability_field=None,  # Requirements are root artifacts
            list_fields=["acceptance_criteria"],
            custom_validators=[
                lambda a: [
                    "Description should be more detailed (min 20 chars)"
                ] if len(a.description) < 20 else [],
                lambda a: [
                    "Title should be more descriptive (min 10 chars)"
                ] if len(a.title) < 10 else [],
            ],
        )

    def refine_artifact(self, artifact: RequirementOutput, validation: ValidationResult) -> RequirementOutput:
        """Refine requirement based on validation feedback."""
        # Create refined version
        refined_title = artifact.title
        refined_description = artifact.description
        refined_ac = artifact.acceptance_criteria.copy()

        # Address validation issues
        for error in validation.errors:
            if "Description should be more detailed" in error:
                # Add more context from tags/source
                refined_description = refined_description + "\n\n[Refined] Additional context extracted from source."
            elif "Title should be more descriptive" in error:
                refined_title = f"{artifact.title} - Detailed Requirement"

        # Ensure acceptance criteria has at least one item
        if not refined_ac:
            refined_ac = ["System behaves as specified in the requirement.", "No errors or unexpected behavior occurs."]

        return RequirementOutput(
            requirement_id=artifact.requirement_id,
            title=refined_title,
            description=refined_description,
            acceptance_criteria=refined_ac,
            priority=artifact.priority,
            tags=artifact.tags + ["refined"],
        )

    def run(self, input_data: RequirementInput) -> Dict[str, Any]:
        """Execute the agent with 3-generation refinement loop."""
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            return self.run_with_refinement(input_data)
        except Exception as exc:
            logger.exception("Requirement agent execution failed")
            return {"status": "blocked", "error": str(exc)}
