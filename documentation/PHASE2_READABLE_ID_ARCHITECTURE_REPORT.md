# Phase 2: Readable ID Architecture — Report

**Status:** Implemented and verified (backend architecture + database migration + unit tests).
**Scope:** Readable ID architecture and database migration only. No Phase 3/UI redesign or unrelated work.
**Project contract:** `CLAUDE.md` — Python-only stack, no Node.js, typed Pydantic interfaces, modular monolith.

---

## 1. Problem solved

Generated Agentify artifacts (requirements, scenarios, test cases, scripts, executions, reports) were addressed only by UUID primary keys. Humans cannot easily reference an artifact across systems or in conversation, and there was no guaranteed unique short identifier per project.

## 2. Architecture

### 2.1 Schema (`app/models/models.py`, `alembic/versions/c4a1b2d3e4f5_add_readable_ids.py`)

- **UUID primary keys are preserved** on `artifacts.id` and `executions.id`; all existing foreign keys remain intact.
- Added `readable_id = Column(String(40), nullable=True, unique=True)` to both `artifacts` and `executions`.
- Added `parent_execution_id = Column(String(36), ForeignKey("executions.id"), nullable=True)` to `executions` so reruns reference their parent.
- Added `id_sequences` table (`prefix` PK `String(40)`, `current_value` Integer NOT NULL default 0, `updated_at` DateTime) as the single concurrency-safe counter source.
- Unique indexes `uq_artifacts_readable_id`, `uq_executions_readable_id` allow `NULL` for historical rows until backfilled.

### 2.2 Readable ID format

`{project-alias}-{entity-suffix}-{counter:04d}`

Examples: `JIRA-REQ-0001`, `LOCAL01-REQ-0001`, `LOCAL01-EXE-0002`.

### 2.3 Entity suffix mapping

| Entity type | Suffix |
|-------------|--------|
| requirement | REQ |
| scenario | TS |
| test_case | TC |
| script | SCR |
| execution | EXE |
| defect | BUG |
| review | REV |
| agent_artifact | AGT |
| report | REP |

Defined in `ENTITY_SUFFIX` in `app/services/id_generator.py`; mirrored by `ARTIFACT_TYPE_TO_SUFFIX`.

### 2.4 Project alias (`_project_alias`)

- Jira project key when present (uppercased, e.g. `JIRA`).
- `LOCAL01` for non-Jira artifacts and all legacy backfill rows.

## 3. Counter allocation — never `MAX(id)+1`

`next_readable_id(db, project_key, entity_type, max_retries=10)` (`app/services/id_generator.py`):

1. Looks up or inserts the `id_sequences` row for `{alias}-{suffix}` starting at `current_value=1`.
2. On the create path: inserts `current_value=1` and commits; value 1 → first readable ID `{prefix}-0001`.
3. On the increment path: optimistic CAS `UPDATE ... SET current_value = :new WHERE prefix = :p AND current_value = :old`; retries up to `max_retries` on rowcount != 1.
4. Raises `RuntimeError` after exhausting retries; never returns an invalid ID.

Both insert and CAS paths commit so concurrent sessions observe the counter immediately. On CAS miss the session rolls back and re-reads before retrying, so a reused session cannot read a stale counter.

## 4. Persistence (`app/services/artifact_persistence.py`)

`persist_agent_artifact(..., project_key=None, db=None)`:

- Accepts an optional external SQLAlchemy `Session` (for tests/caller-managed transactions); otherwise opens and closes its own session from `SessionLocal`.
- Allocates a readable ID via `next_readable_id`.
- Stamps `data["readable_id"]` and `Artifact.readable_id`.
- Preserves agent-generated IDs (`requirement_id`, `scenario_id`, `test_case_id`, `script_id`, `execution_id`, `report_id`) as `agent_generated_id` so they survive versioning.
- Returns the artifact with the readable ID in both the row and the JSON payload.

## 5. Execution rerun with parent reference (`app/api/agents/execution_agent.py`, `app/schemas.py`)

- `ExecutionInput` gains `parent_execution_id: Optional[str] = None` and `project_key: Optional[str] = None`.
- The Execution Agent allocates a new `{project}-EXE-NNNN` readable ID per run and sets `parent_execution_id` from input.
- The `output.execution_id` remains the UUID (`exec_record.id`) so existing API consumers keep working.
- Routes list `"readable_id": row.readable_id` for `/executions`; rerun passes `parent_execution_id=row.id`.

Every rerun creates a new immutable execution record with a new readable ID and a parent link — never overwrites an earlier result.

## 6. Migration chain

`b3ee2df6d4ea` (initial) → `73c7ce4da413` (artifact_versions/review_comments) → `c4a1b2d3e4f5` (readable IDs).

`c4a1b2d3e4f5` (`alembic/versions/c4a1b2d3e4f5_add_readable_ids.py`):

1. Creates `id_sequences`.
2. Adds `readable_id` to `artifacts` and `executions`; adds `parent_execution_id` to `executions`.
3. Creates unique indexes on both `readable_id` columns.
4. Adds the execution self-FK `fk_executions_parent` via `op.batch_alter_table("executions")` (required on SQLite because `ALTER ADD CONSTRAINT` is unsupported outside batch mode).
5. Backfills historical rows using `id_sequences` counters and never `MAX(id)+1`, with type-appropriate suffixes and `LOCAL01` alias.
6. `downgrade()` reverses cleanly (batch drop FK, drop indexes/columns/table).

`alembic/env.py` was extended to honour an `-x url=...` override so tests can target a temporary DB instead of the application database.

## 7. Tests (`tests/test_readable_ids.py`)

10 unit tests:

1. `test_sequential_allocation_unique_values` — sequential IDs differ.
2. `test_separate_counters_per_entity` — distinct entity types get independent counters.
3. `test_jira_vs_non_jira_fallback` — `PROJ-REQ-0001` vs `LOCAL01-REQ-0001`.
4. `test_uniqueness_across_projects` — different project aliases never collide.
5. `test_entity_suffix_mapping` — suffix lookup is correct.
6. `test_readable_id_persisted_in_artifact_data` — readable ID in both row column and JSON `data`, via `persist_agent_artifact(..., db=db)`.
7. `test_agent_generated_id_preserved` — agent-generated IDs survive as `agent_generated_id`.
8. `test_concurrent_allocation_no_duplicates` — 5 threads × 20 allocations = 100 unique IDs.
9. `test_rerun_readable_id_parent_reference` — rerun gets a new readable ID with `parent_execution_id` persisted and re-readable.
10. `test_max_value_backfill_safety` — counter starts at `LOCAL01-REQ-0001`, never `MAX(id)+1`.

Plus a migration backfill regression test: seed legacy rows at `73c7ce4da413`, upgrade to `head`, assert every row got a type-appropriate unique readable ID, counters match allocation order, no NULLs remain, duplicates impossible, and post-migration allocation continues after the backfilled counter (`EXE-0002`, not a collision).

## 8. Verification performed

- `alembic upgrade head` on a fresh empty DB passes through all 3 revisions; `alembic_version` ends at `c4a1b2d3e4f5`; `artifacts.readable_id`, `executions.readable_id`, and `executions.parent_execution_id` columns present; `id_sequences`, `artifact_versions`, `review_comments` tables present.
- Migration backfill verified on a legacy-shaped DB: all historical rows receive `LOCAL01-{REQ|SCR|REP}-0001` / `LOCAL01-EXE-0001`; counters `{LOCAL01-REQ:1, LOCAL01-SCR:1, LOCAL01-REP:1, LOCAL01-EXE:1}`; zero NULLs; zero duplicates.
- `agentify.db` (dev DB) remains at revision `73c7ce4da413` pending the user's decision to run `alembic upgrade head` against it — it already contains drifted `id_sequences` data from prior manual experimentation and must not be silently migrated.

## 9. Remaining (out of Phase 2 scope)

- Running `alembic upgrade head` against the shared `agentify.db` dev database (requires user decision because of pre-existing `id_sequences` drift).
- API endpoints for readable-ID lookup (`GET /artifacts/{readable_id}`, `/executions/{readable_id}`) — currently accessible via UUID only; readable IDs are queryable through existing list/filter endpoints.
- Documentation of the chatbot explaining readable ID traceability (covered in existing Copilot chatbot requirements, not rewritten here).

## 10. Files changed

| File | Change |
|------|--------|
| `app/models/models.py` | `readable_id` columns on `Artifact`/`Execution`; `parent_execution_id` FK; `IdSequence` model |
| `app/services/id_generator.py` | `next_readable_id` CAS counter, `ENTITY_SUFFIX`, `_project_alias`, `entity_suffix_for_artifact_type` |
| `app/services/artifact_persistence.py` | `persist_agent_artifact` accepts optional `db`/`project_key`; stamps readable ID; preserves agent-generated IDs |
| `app/api/agents/execution_agent.py` | Execution readable ID allocation + parent reference; restored `run_playwright_script` import |
| `app/schemas.py` | `ExecutionInput.parent_execution_id`, `ExecutionInput.project_key` |
| `app/api/routes.py` | `/executions` list includes `readable_id`; rerun passes parent reference |
| `alembic/versions/c4a1b2d3e4f5_add_readable_ids.py` | Migration: `id_sequences`, readable ID columns, FK, backfill |
| `alembic/env.py` | `-x url` override for isolated test DBs |
| `tests/test_readable_ids.py` | 10 unit tests + migration backfill regression test |
| `documentation/PHASE2_READABLE_ID_ARCHITECTURE_REPORT.md` | This report |

No Node.js dependency introduced. No fake data or hardcoded success path. UUID API compatibility preserved.
