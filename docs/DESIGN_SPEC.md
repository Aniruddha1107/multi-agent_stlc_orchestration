# DESIGN_SPEC

## Data Contracts
- All agents use Pydantic models for input and output validation.
- Artifacts (requirements, scenarios, test cases, scripts) are versioned and stored with timestamps.

## Workflow
- Each agent must support a 3-generation-loop limit (Generate -> Validate -> Refine).
- Human review is required for artifacts before they can proceed.
- Execution records are immutable and linked to specific artifact versions.
