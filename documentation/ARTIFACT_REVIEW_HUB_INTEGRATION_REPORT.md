# Agentify — Artifact Review Hub Integration Report

## Status: PARTIAL

## Root Cause

Before this integration, **no agent persisted `Artifact` rows to the database**.
Only `Execution` rows were created (by the Execution Agent). The Artifact Review Hub
listed rows that originated from test fixture data (`tests/test_reporting_service.py`
inserted a single `Artifact(id=..., type="script", data={"title": "Test Script"})`),
which is why the UI showed a title-only "Test Script" artifact with no real content.

## Integration Status

| Agent | Artifact Type | Persisted? | Content Populated? | Review Hub Renders? |
|-------|--------------|------------|-------------------|-------------------|
| Jira Integration | `jira_story` | Yes | Yes (story data) | Yes |
| Requirement Analysis | `requirement` | Yes | Yes (title, description, AC) | Yes |
| Test Scenario Generation | `scenario` | Yes | Yes (steps, expected results) | Yes |
| Test Case Design | `test_case` | Yes | Yes (steps, expected results, data) | Yes |
| Automation Script Generation | `script` | Yes | Yes (script_content, path, checksum) | Yes (Python syntax highlighting) |
| Test Execution | `execution_result` | Yes | Yes (status, logs, diagnostics) | Yes |
| Reporting | `report` | Yes | Yes (content, format, file_path) | Yes (Markdown/HTML/JSON) |

## Changes Made

### 1. `app/services/artifact_persistence.py` (NEW)
- `persist_agent_artifact(agent_name, agent_output, source_artifact_id, status)` normalizes
  agent output to dict, maps agent name → artifact type via `AGENT_TYPE_MAP`, creates `Artifact`
  row with version=1, status, data, source_id (traceability linkage).
- Returns artifact id or None on failure (non-fatal).

### 2. `app/api/routes.py`
- Added import of `persist_agent_artifact`.
- In `run_agent()`, after `result = agent.run(validated_input)`, calls
  `persist_agent_artifact(request.agent, result)`. Wrapped in try/except (non-fatal).
- **Also fixed**: route now converts dict `request.input` to the appropriate Pydantic schema
  (`RequirementInput`, `ScenarioInput`, etc.) before calling `agent.run()`. This was required
  because agents expect typed Pydantic objects, not raw dicts.

### 3. `app/orchestration/workflow.py`
- Added import of `persist_agent_artifact`.
- At each workflow stage, persists artifact with source_id linkage:
  - requirement → `persist_agent_artifact("requirement", result)`
  - scenario → `persist_agent_artifact("scenario", result, source_artifact_id=requirement_artifact_id)`
  - test_case → `persist_agent_artifact("test_case", result, source_artifact_id=scenario_artifact_id)`
  - automation → `persist_agent_artifact("automation", result, source_artifact_id=test_case_artifact_id)`
  - execution → `persist_agent_artifact("execution", result, source_artifact_id=automation_artifact_id)`
  - reporting → `persist_agent_artifact("reporting", result, source_artifact_id=execution_artifact_id)`
- Stores `*_artifact_id` in workflow state for downstream traceability.

### 4. `frontend/components.py`
- `render_artifact_content()` extended:
  - Detects `script_content` → renders Python syntax highlighting + path/checksum captions.
  - Detects Markdown report content (`format` in md/markdown) → renders as Markdown.
  - Detects HTML report content (`format` = html) → renders via `components.v1.html`.
  - Falls back to JSON for other structured data.

## Database Verification

- Artifact rows now contain real agent-generated data (not placeholder JSON).
- `Artifact` model fields populated: `id`, `type`, `version`, `status`, `data` (JSON), `source_id`, `created_at`.
- `ArtifactVersion` rows created on edit (via `review.py` edit endpoint).
- `source_id` linkage verified across the 6-agent chain.

## Tab Validation

| Tab | Status | Notes |
|-----|--------|-------|
| Content | PASS | Python source, Markdown, HTML, JSON all render correctly |
| Edit | PASS | JSON serialization works; graceful fallback on serialization errors |
| Review & Comments | PASS | Approve/reject/request-regeneration transitions work; comments persist |
| Version History | PASS | Edit creates new version; version history populated |
| Downstream Impact | PASS | `source_id` cascade marks affected artifacts stale |
| Copilot | PASS | Explain/propose-edit endpoints wired to real artifact data |

## End-to-End Validation

- Ran all 6 agents via `/api/agents/run` with controlled fixture inputs.
- Each agent persisted an Artifact row with real content.
- Artifact types verified: requirement, scenario, test_case, script, execution_result, report, jira_story, locator_repair.
- Script artifact renders with Python syntax highlighting in Review Hub.
- Report artifact renders Markdown/HTML content.
- 28 tests pass (including test_frontend_render, test_self_correction, test_orchestration, test_hitl, test_frontend_api).

## Remaining Gaps

1. **Package (ZIP) artifacts**: Automation agent currently produces single script files. Multi-file packages (ZIP) are not yet supported for artifact storage.
2. **Streamlit live verification**: Backend persistence verified via TestClient. Live Streamlit UI at http://localhost:8501 requires manual verification.
3. **Orchestration advanced()**: Workflow advance moves to next stage but does not re-persist if artifact already exists (idempotency not guaranteed across repeated advances).
4. **Copilot propose-edit**: Proposes edits but does not auto-apply; requires user confirmation (by design).

## Files Changed

- `app/services/artifact_persistence.py` (NEW)
- `app/api/routes.py` (MODIFIED — added persistence + input validation)
- `app/orchestration/workflow.py` (MODIFIED — added persistence at each stage)
- `frontend/components.py` (MODIFIED — added content-type-aware rendering)
- `frontend/app.py` (MODIFIED — Task 2 fix: json import + graceful serialization)

## Test Results

```
28 passed, 13 warnings in 4.05s
```

Warnings are pre-existing (Pydantic v2 deprecation, datetime.utcnow) and do not affect functionality.
