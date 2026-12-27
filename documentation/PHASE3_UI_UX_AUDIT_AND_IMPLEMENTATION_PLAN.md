# Phase 3 UI/UX Audit and Implementation Plan

> Audit-only deliverable. No source code, schema, migration, API, or dependency changes were made. No files or databases were deleted. Phase 3 implementation requires explicit approval.

## 1. Audit scope and method

- Inspected frontend entrypoint and component modules, API client, backend route contracts, orchestration workflow, execution persistence/rerun, artifact persistence/readable IDs, and representative tests.
- Verified current migration head on the shared database: `c4a1b2d3e4f5`.
- Verified test baseline: `tests/test_readable_ids.py` 11 passed; frontend render/API tests pass; broader suite currently 39 passed from latest verification.
- No edits were applied during this audit.

## 2. Current frontend architecture

### 2.1 Navigation and state model
- `frontend/app.py` uses one Streamlit script with `session_state.view_mode` in `{list, detail, workflow, executions}`.
- Sidebar provides three primary navigation buttons and two filters: artifact type and review status.
- Artifact list is a custom table built from `st.columns`, not `st.dataframe`/`st.data_editor`.
- Detail view is tabbed: Content, Edit, Review & Comments, Version History, Downstream Impact, Copilot.

### 2.2 API coupling
- `frontend/api_client.py` centralizes all backend calls with a fixed `BASE_URL = http://localhost:8000/api` and `TIMEOUT = 30`.
- Artifact list endpoint is `/artifacts/` (trailing slash). Execution list endpoint is `/executions` (no trailing slash).
- Frontend list view assumes list responses are arrays or dict-wrapped arrays, but `list_artifacts` returns the raw response; `_load_artifacts` does not normalize a `{"artifacts": [...]}` shape.
- Frontend execution view reads `result.get("executions", [])`, matching backend `/executions` response.

### 2.3 Readable ID integration
- Backend `/executions` now returns `readable_id`, but frontend `_render_executions` only displays the UUID-derived `id[:8]`; readable IDs are not shown or searchable.
- Artifact list displays UUID-derived `id[:8]` in the ID column and does not surface `readable_id`.
- Detail view captions show full UUID, not readable ID.
- Downstream impact matching uses raw UUID `source_id`, which remains correct for UUID relationships.

### 2.4 HITL and versioning
- Review transitions are enforced in UI via allowed actions and backend endpoints.
- Version comparison exists but has a latent issue: `version_diff` compares `target_lines` to `current_lines` while the UI labels previous/current; direction may be confusing.
- Validation findings are not returned by `get_artifact` according to the UI comment; only reviewer/change metadata is shown.
- Copilot proposal state is stored globally in `st.session_state.copilot_proposal`, which can leak between artifacts.

### 2.5 Workflow orchestration
- Workflow state is session-local and not persisted across browser refreshes.
- Progress bar assumes a fixed stage list and can misreport if backend stage values differ.
- Artifact output in stage expander uses `st.json`, acceptable for structured data but not readable for scripts.
- Approval buttons are only shown when `state.get("paused")` is true.

### 2.6 Executions and reruns
- Rerun creates new immutable run records via `/executions/{id}/rerun`.
- UI rerun selection is by UUID-derived short ID; readable execution IDs are not used.
- Execution list does not show artifact readable ID, parent execution, duration classification, or evidence links.
- Search filters only UUID-derived IDs and artifact IDs.

### 2.7 Error handling and resilience
- API errors are surfaced through `show_error`.
- Network exceptions are caught separately.
- No retry/backoff or request correlation IDs.
- No explicit handling for empty artifact list response shape differences.
- Backend base URL is read-only in UI.

## 3. Identified UX and implementation issues

1. Readable IDs are implemented in backend but not exposed in frontend primary surfaces.
2. Artifact list uses full UUID short codes instead of human-readable IDs, making navigation and communication difficult.
3. Execution list and rerun confirmation use UUID short codes instead of readable execution IDs.
4. Artifact list response shape is not normalized; potential mismatch if backend returns `{"artifacts": [...]}`.
5. Copilot proposal state is global and can cross-contaminate artifact views.
6. Version diff direction and labels may be confusing.
7. Workflow progress and stage display are brittle and session-local only.
8. Validation findings are not surfaced from backend responses.
9. Filtering lacks readable ID search and combined type/status/query search.
10. No accessible navigation affordances for keyboard/screen-reader users beyond Streamlit defaults.
11. No loading skeletons or empty-state guidance for execution/rerun flows.
12. No evidence/artifact deep links from execution records.
13. No display of parent execution lineage for reruns.
14. No explicit confirmation around destructive or consequential review actions beyond current confirm flow.
15. No pagination or virtualization for large artifact/execution lists.

## 4. Proposed Phase 3 implementation phases

### Phase 3A — Design system and navigation foundation
- Introduce a shared theme/token layer in `frontend/components.py` or a dedicated `frontend/theme.py`.
- Standardize spacing, typography, color tokens, status badge variants, and empty states.
- Replace ad hoc inline styles with reusable helpers.
- Add consistent page header, breadcrumbs, and back navigation.
- Add accessible labels and stable keys for all interactive controls.
- No backend changes.

### Phase 3B — Artifact Review Hub modernization
- Surface `readable_id` in list, detail, version, downstream, and Copilot views.
- Normalize artifact list response shape in `_load_artifacts`.
- Improve artifact table: readable ID, type, status, version, source readable ID, updated timestamp, action.
- Add search by readable ID, UUID, type, status, and source.
- Add pagination or bounded rendering for large lists.
- Fix Copilot proposal state scoping per artifact.
- Improve version diff labeling and direction.
- Surface validation findings if backend provides them; otherwise clearly mark unavailable.

### Phase 3C — Execution history and rerun UX
- Surface readable execution IDs and parent execution lineage.
- Add artifact readable ID linkage in execution rows.
- Add evidence links and duration/status summaries.
- Improve rerun confirmation with selected version/environment/browser and immutable-run warning.
- Add result summary after rerun, including new readable execution ID and parent reference.
- Add filtering/search by readable execution ID, artifact readable ID, status, and date.

### Phase 3D — Dashboard and end-to-end workflow UX
- Add a dashboard/overview landing view with counts by status and recent activity.
- Improve workflow progress with explicit stage state, errors, and artifact links.
- Persist workflow state reference in session and allow resume by workflow ID.
- Add approval gate explanations and downstream impact preview.
- Add non-blocking loading indicators.

### Phase 3E — Final integration and regression
- Add frontend tests for readable ID rendering, response normalization, rerun lineage, and Copilot state isolation.
- Run full backend/frontend test suite.
- Perform manual Streamlit smoke test against local FastAPI backend.
- Document changes in a Phase 3 report.

## 5. Files expected to change in future implementation (not now)

- `frontend/app.py`
- `frontend/components.py`
- `frontend/api_client.py`
- `tests/test_frontend_render.py`
- `tests/test_frontend_api.py`
- New tests for readable ID frontend integration and rerun lineage
- Documentation report under `documentation/`

## 6. Risks and constraints

- Must not alter backend contracts unless a frontend gap requires it; prefer frontend normalization first.
- Must preserve UUID-based relationships and readable ID uniqueness guarantees.
- Must not introduce Node.js or non-Python frontend tooling.
- Must maintain existing HITL review transitions and approval semantics.
- Must keep changes incremental and testable.
- Must preserve all current functionality while improving UX.

## 7. Approval gate

This report is audit-only. Implementation must not begin until explicit approval for Phase 3A is provided. Upon approval, Phase 3A should be implemented and verified before proceeding to Phase 3B.