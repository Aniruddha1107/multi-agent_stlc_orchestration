"""Three-generation refinement loop for content-generating agents.

Implements the bounded generate-validate-refine cycle per CLAUDE.md Section 5.
Each agent invocation gets up to 3 attempts to produce a valid artifact.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

from pydantic import BaseModel

logger = logging.getLogger("agentify.refinement_loop")

T = TypeVar("T", bound=BaseModel)


@dataclass
class ValidationResult:
    """Result of a validation check."""
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class RefinementAttempt:
    """Record of a single generation attempt."""
    attempt_number: int
    artifact: Optional[Dict[str, Any]] = None
    validation: Optional[ValidationResult] = None
    feedback: str = ""


class RefinementLoop:
    """Manages the 3-generation refinement loop for an agent."""

    MAX_ATTEMPTS = 3

    def __init__(
        self,
        agent_name: str,
        generate_fn: Callable[[], T],
        validate_fn: Callable[[T], ValidationResult],
        refine_fn: Callable[[T, ValidationResult], T],
    ):
        self.agent_name = agent_name
        self.generate_fn = generate_fn
        self.validate_fn = validate_fn
        self.refine_fn = refine_fn
        self.attempts: List[RefinementAttempt] = []
        self.best_artifact: Optional[T] = None
        self.best_validation: Optional[ValidationResult] = None

    def run(self) -> Tuple[bool, Optional[T], List[RefinementAttempt]]:
        """
        Execute the refinement loop.

        Returns:
            (success, final_artifact, all_attempts)
        """
        logger.info(f"[{self.agent_name}] Starting refinement loop (max {self.MAX_ATTEMPTS} attempts)")

        for attempt_num in range(1, self.MAX_ATTEMPTS + 1):
            logger.info(f"[{self.agent_name}] Attempt {attempt_num}/{self.MAX_ATTEMPTS}")

            # Generate or refine
            if attempt_num == 1:
                artifact = self.generate_fn()
            else:
                prev_attempt = self.attempts[-1]
                artifact = self.refine_fn(prev_attempt.artifact, prev_attempt.validation)

            # Validate
            validation = self.validate_fn(artifact)

            # Record attempt
            attempt = RefinementAttempt(
                attempt_number=attempt_num,
                artifact=artifact.dict() if hasattr(artifact, 'dict') else artifact,
                validation=validation,
            )
            self.attempts.append(attempt)

            # Track best candidate
            if self.best_artifact is None or (validation.is_valid and not self.best_validation.is_valid):
                self.best_artifact = artifact
                self.best_validation = validation

            # Log validation results
            if validation.is_valid:
                logger.info(f"[{self.agent_name}] Attempt {attempt_num}: VALID")
            else:
                logger.warning(f"[{self.agent_name}] Attempt {attempt_num}: INVALID - {validation.errors}")

            # Stop if valid
            if validation.is_valid:
                logger.info(f"[{self.agent_name}] Validation passed on attempt {attempt_num}")
                return True, artifact, self.attempts

            # If not last attempt, prepare feedback for refinement
            if attempt_num < self.MAX_ATTEMPTS:
                attempt.feedback = self._format_feedback(validation)
                logger.info(f"[{self.agent_name}] Refining with feedback: {attempt.feedback[:200]}...")

        # All attempts exhausted
        logger.warning(f"[{self.agent_name}] All {self.MAX_ATTEMPTS} attempts exhausted. Best candidate: {'valid' if self.best_validation and self.best_validation.is_valid else 'invalid'}")
        return False, self.best_artifact, self.attempts

    def _format_feedback(self, validation: ValidationResult) -> str:
        """Format validation errors into actionable feedback."""
        parts = []
        if validation.errors:
            parts.append("ERRORS: " + "; ".join(validation.errors))
        if validation.warnings:
            parts.append("WARNINGS: " + "; ".join(validation.warnings))
        return " | ".join(parts)


class BaseRefinementAgent(ABC):
    """Base class for agents that implement the 3-generation refinement loop."""

    def __init__(self, name: str):
        self.name = name
        self.logger = logging.getLogger(f"agentify.{name}")
        self.last_refinement_loop: Optional[RefinementLoop] = None

    @abstractmethod
    def generate_initial(self, input_data: Any) -> BaseModel:
        """Generate the initial artifact (attempt 1)."""
        pass

    @abstractmethod
    def validate_artifact(self, artifact: BaseModel) -> ValidationResult:
        """Validate an artifact. Return ValidationResult with errors/warnings."""
        pass

    @abstractmethod
    def refine_artifact(self, artifact: BaseModel, validation: ValidationResult) -> BaseModel:
        """Refine an artifact based on validation feedback. Return improved artifact."""
        pass

    def run_with_refinement(self, input_data: Any) -> Dict[str, Any]:
        """
        Execute the agent with the 3-generation refinement loop.

        Returns structured result with status, output, and refinement history.
        """
        # Create closure functions for the refinement loop
        def generate_fn() -> BaseModel:
            return self.generate_initial(input_data)

        def validate_fn(artifact: BaseModel) -> ValidationResult:
            return self.validate_artifact(artifact)

        def refine_fn(artifact: BaseModel, validation: ValidationResult) -> BaseModel:
            # Convert dict back to model if needed
            if isinstance(artifact, dict):
                artifact = type(self.best_model)(**artifact)
            return self.refine_artifact(artifact, validation)

        loop = RefinementLoop(self.name, generate_fn, validate_fn, refine_fn)
        self.last_refinement_loop = loop

        success, final_artifact, attempts = loop.run()

        if success and final_artifact:
            return {
                "status": "success",
                "agent": self.name,
                "output": final_artifact.dict() if hasattr(final_artifact, 'dict') else final_artifact,
                "refinement_history": self._serialize_attempts(attempts),
                "attempts_used": len(attempts),
            }
        else:
            return {
                "status": "needs_human_review" if final_artifact else "blocked",
                "agent": self.name,
                "output": final_artifact.dict() if final_artifact and hasattr(final_artifact, 'dict') else None,
                "error": "Validation failed after maximum refinement attempts" if final_artifact else "Generation blocked",
                "refinement_history": self._serialize_attempts(attempts),
                "attempts_used": len(attempts),
                "validation_errors": attempts[-1].validation.errors if attempts and attempts[-1].validation else [],
            }

    def _serialize_attempts(self, attempts: List[RefinementAttempt]) -> List[Dict[str, Any]]:
        """Serialize refinement attempts for audit trail."""
        return [
            {
                "attempt": a.attempt_number,
                "validation_passed": a.validation.is_valid if a.validation else False,
                "errors": a.validation.errors if a.validation else [],
                "warnings": a.validation.warnings if a.validation else [],
                "feedback": a.feedback,
            }
            for a in attempts
        ]


# --- Standard Validators ---

def validate_required_fields(artifact: BaseModel, required_fields: List[str]) -> List[str]:
    """Check that all required fields are present and non-empty."""
    errors = []
    for field_name in required_fields:
        value = getattr(artifact, field_name, None)
        if value is None or (isinstance(value, str) and not value.strip()) or (isinstance(value, list) and not value):
            errors.append(f"Required field '{field_name}' is missing or empty")
    return errors


def validate_string_length(artifact: BaseModel, field_name: str, min_len: int = 1, max_len: int = 5000) -> List[str]:
    """Validate string field length."""
    value = getattr(artifact, field_name, None)
    if value is not None and isinstance(value, str):
        if len(value) < min_len:
            return [f"Field '{field_name}' is too short (min {min_len} chars)"]
        if len(value) > max_len:
            return [f"Field '{field_name}' is too long (max {max_len} chars)"]
    return []


def validate_list_not_empty(artifact: BaseModel, field_name: str) -> List[str]:
    """Validate that a list field is not empty."""
    value = getattr(artifact, field_name, None)
    if value is not None and isinstance(value, list) and not value:
        return [f"List field '{field_name}' must not be empty"]
    return []


def validate_traceability(artifact: BaseModel, source_id_field: str = "requirement_id") -> List[str]:
    """Validate traceability link to source artifact."""
    source_id = getattr(artifact, source_id_field, None)
    if not source_id or not str(source_id).strip():
        return [f"Traceability field '{source_id_field}' is missing or empty"]
    return []


# --- Validation Result Builders ---

def build_validation_result(
    artifact: BaseModel,
    required_fields: List[str] = None,
    traceability_field: str = None,
    list_fields: List[str] = None,
    custom_validators: List[Callable[[BaseModel], List[str]]] = None,
) -> ValidationResult:
    """Build ValidationResult using standard validators."""
    errors = []
    warnings = []

    if required_fields:
        errors.extend(validate_required_fields(artifact, required_fields))

    if traceability_field:
        errors.extend(validate_traceability(artifact, traceability_field))

    if list_fields:
        for field_name in list_fields:
            errors.extend(validate_list_not_empty(artifact, field_name))

    if custom_validators:
        for validator in custom_validators:
            errors.extend(validator(artifact))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )
