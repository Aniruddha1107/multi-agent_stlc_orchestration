"""Requirement Analysis Agent - Independent agent for converting stories/text into structured requirements."""

import logging
from typing import Any, Dict, List, Optional

from app.api.agents.base_agent import BaseAgent
from app.schemas import RequirementInput, RequirementOutput

logger = logging.getLogger("agentify.requirement_agent")


class RequirementAgent(BaseAgent):
    """Requirement Analysis Agent with direct input capability."""

    def __init__(self):
        self.name = "requirement_analysis_agent"

    def validate_input(self, input_data: RequirementInput) -> Optional[str]:
        if not input_data.story and not input_data.text and not input_data.document_path:
            return "Must provide either story, text, or document_path."
        return None

    def run(self, input_data: RequirementInput) -> Dict[str, Any]:
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            if input_data.story:
                text = input_data.story.description or ""
                title = input_data.story.summary
                acceptance_criteria = input_data.story.acceptance_criteria or ""
            elif input_data.text:
                text = input_data.text
                title = text[:80] if text else "Requirement"
                acceptance_criteria = ""
            else:
                return {"status": "blocked", "error": "Document path input not yet implemented."}

            output = RequirementOutput(
                requirement_id=f"REQ-{hash(text) % 10000:04d}",
                title=title or "Requirement",
                description=text,
                acceptance_criteria=[line.strip() for line in acceptance_criteria.splitlines() if line.strip()] if acceptance_criteria else [],
                priority="medium",
                tags=["jira-import" if input_data.story else "manual-import"],
            )
            return {"status": "success", "agent": self.name, "output": output.dict()}
        except Exception as exc:
            logger.exception("Requirement agent execution failed")
            return {"status": "blocked", "error": str(exc)}
