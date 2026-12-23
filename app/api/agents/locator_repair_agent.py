"""Locator Repair Agent - Independent agent for proposing and validating replacement locators.

Implements the bounded three-generation refinement loop per CLAUDE.md Section 5,
versioned proposals with HITL review per CLAUDE.md Section 6, and operates
independently per CLAUDE.md Section 3.
"""

import logging
import re
from typing import Any, Dict, List, Optional

from app.api.agents.base_agent import BaseAgent
from app.api.agents.refinement_loop import (
    BaseRefinementAgent,
    ValidationResult,
    build_validation_result,
)
from app.schemas import LocatorRepairInput, LocatorRepairOutput

logger = logging.getLogger("agentify.locator_repair_agent")

# Common locator transformation strategies: (description, transform_fn)
LOCATOR_STRATEGIES = [
    ("by_id", lambda l: l.replace("#", "")),
    ("by_class", lambda l: l.replace(".", "")),
    ("by_text_contains", lambda l: f"//*[contains(text(), '{l.strip().strip('#.') }')]"),
    ("by_placeholder", lambda l: f"//*[contains(@placeholder, '{l.strip().strip('#.') }')]"),
    ("by_name", lambda l: l.replace("[name='", "").replace("']", "")),
]


class LocatorRepairAgent(BaseAgent, BaseRefinementAgent):
    """Locator Repair Agent with direct input capability and 3-generation refinement loop.

    Given a broken locator and context (target URL, optional failed script, optional test case),
    proposes replacement locators, validates them deterministically, and returns versioned
    proposals for human-in-the-loop review.
    """

    def __init__(self):
        BaseAgent.__init__(self)
        BaseRefinementAgent.__init__(self, "locator_repair_agent")
        self.name = "locator_repair_agent"

    def validate_input(self, input_data: LocatorRepairInput) -> Optional[str]:
        if not input_data.broken_locator or not input_data.broken_locator.strip():
            return "Broken locator must be provided."
        if not input_data.target_url or not input_data.target_url.strip():
            return "Target URL must be provided."
        return None

    def generate_initial(self, input_data: LocatorRepairInput) -> LocatorRepairOutput:
        """Generate initial locator repair proposals (attempt 1)."""
        broken = input_data.broken_locator.strip()
        locator_type = input_data.locator_type.lower()

        proposed_locators: List[str] = []
        proposed_types: List[str] = []

        # Generate candidate replacements using deterministic strategies
        for strategy_name, transform in LOCATOR_STRATEGIES:
            try:
                candidate = transform(broken)
            except Exception:
                continue
            if candidate and candidate != broken and candidate not in proposed_locators:
                proposed_locators.append(candidate)
                proposed_types.append(strategy_name)

        # If no strategies produced candidates, add a generic fallback
        if not proposed_locators:
            proposed_locators = [f"//*[contains(., '{broken}')]", f"[data-testid*='{broken}']"]
            proposed_types = ["xpath_contains", "data_testid"]

        justification = (
            f"Original '{locator_type}' locator '{broken}' could not locate an element. "
            f"Generated {len(proposed_locators)} alternative locator strategies "
            f"({', '.join(proposed_types[:3])}) as replacement candidates."
        )

        return LocatorRepairOutput(
            repair_id=f"LR-{hash(broken + input_data.target_url) % 10000:04d}",
            original_locator=broken,
            original_locator_type=locator_type,
            proposed_locators=proposed_locators,
            proposed_locator_types=proposed_types,
            justification=justification,
            confidence_score=0.5,
            verified=False,
            verification_method="",
            source_script_id=input_data.failed_script_id,
            test_case_id=input_data.test_case_id,
            status="pending_review",
        )

    def validate_artifact(self, artifact: LocatorRepairOutput) -> ValidationResult:
        """Validate locator repair artifact for completeness and quality."""
        return build_validation_result(
            artifact,
            required_fields=["repair_id", "original_locator", "original_locator_type", "justification"],
            traceability_field=None,
            list_fields=["proposed_locators", "proposed_locator_types"],
            custom_validators=[
                lambda a: [
                    "At least one proposed locator is required"
                ] if not a.proposed_locators else [],
                lambda a: [
                    "Proposed locator types must match proposed locators count"
                ] if len(a.proposed_locator_types) != len(a.proposed_locators) else [],
                lambda a: [
                    "Justification should describe the repair rationale (min 20 chars)"
                ] if len(a.justification) < 20 else [],
                lambda a: [
                    "Confidence score must be between 0.0 and 1.0"
                ] if not (0.0 <= a.confidence_score <= 1.0) else [],
                lambda a: [
                    "Proposed locators should differ from the original locator"
                ] if a.original_locator in a.proposed_locators else [],
            ],
        )

    def refine_artifact(self, artifact: LocatorRepairOutput, validation: ValidationResult) -> LocatorRepairOutput:
        """Refine locator repair proposals based on validation feedback."""
        refined_locators = artifact.proposed_locators.copy()
        refined_types = artifact.proposed_locator_types.copy()
        refined_justification = artifact.justification
        refined_confidence = artifact.confidence_score

        for error in validation.errors:
            if "At least one proposed locator" in error:
                refined_locators = [
                    f"//*[contains(., '{artifact.original_locator}')]",
                    f"[data-testid*='{artifact.original_locator}']",
                ]
                refined_types = ["xpath_contains", "data_testid"]
            elif "Proposed locator types must match" in error:
                # Rebuild types to match locators count
                refined_types = []
                for i, loc in enumerate(refined_locators):
                    if i < len(refined_types):
                        refined_types.append(refined_types[i])
                    else:
                        refined_types.append("unknown")
            elif "Justification should describe" in error:
                refined_justification = (
                    f"{artifact.justification} "
                    f"The original locator '{artifact.original_locator}' failed to locate "
                    f"an element on {artifact.original_locator_type}; alternative strategies "
                    f"were generated to restore element identification."
                )
            elif "Confidence score must be between" in error:
                refined_confidence = 0.5
            elif "Proposed locators should differ" in error:
                refined_locators = [
                    loc for loc in refined_locators if loc != artifact.original_locator
                ]
                if not refined_locators:
                    refined_locators = [f"//*[contains(., '{artifact.original_locator}')]"]
                    refined_types = ["xpath_contains"]

        return LocatorRepairOutput(
            repair_id=artifact.repair_id,
            original_locator=artifact.original_locator,
            original_locator_type=artifact.original_locator_type,
            proposed_locators=refined_locators,
            proposed_locator_types=refined_types,
            justification=refined_justification,
            confidence_score=refined_confidence,
            verified=artifact.verified,
            verification_method=artifact.verification_method,
            source_script_id=artifact.source_script_id,
            test_case_id=artifact.test_case_id,
            status=artifact.status,
        )

    def run(self, input_data: LocatorRepairInput) -> Dict[str, Any]:
        """Execute the agent with 3-generation refinement loop."""
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            return self.run_with_refinement(input_data)
        except Exception as exc:
            logger.exception("Locator repair agent execution failed")
            return {"status": "blocked", "error": str(exc)}
