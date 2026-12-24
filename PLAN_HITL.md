# Implementation Plan: Human-in-the-Loop Workflow and Review Endpoints

## Objective
Implement mandatory human review gates (states, transitions, review endpoints) and artifact versioning as per Section 6 and Section 9 of CLAUDE.md.

## Proposed Changes

### 1. Database Model Updates (`app/models/models.py`)
- Add `ArtifactVersion` table to store immutable versions of artifacts.
- Update `Artifact` table to track status, current version, and linkage.
- Add `ReviewComment` table for review-related discussions.

### 2. Schema Updates (`app/schemas.py`)
- Define `ArtifactStatus` enum (`draft`, `validating`, `needs_human_review`, `approved`, `rejected`, `blocked`, `stale`).
- Add Pydantic models for `ArtifactUpdate`, `ArtifactReview`, `Comment` to support review API.

### 3. Review API (`app/api/review.py`)
- Implement FastAPI routes for:
    - GET `/artifacts/{artifact_id}`: View artifact details and history.
    - POST `/artifacts/{artifact_id}/review`: Approve/reject/add comments.
    - PATCH `/artifacts/{artifact_id}`: Apply controlled edits.
    - POST `/artifacts/{artifact_id}/regenerate`: Request regeneration with feedback.
    - GET `/artifacts/{artifact_id}/diff/{version}`: Compare versions.

### 4. Downstream Impact Logic
- Create a service method to identify and mark `stale` dependencies when a requirement or scenario changes.

### 5. Streamlit Frontend (Phase 5 prep)
- Create a simple UI component for artifact display and review actions.

## Verification
- Run tests for status transitions and version preservation.
- Verify that approved versions cannot be overwritten.
- Verify downstream staleness logic.

---

**Next step:** Update database models and schemas, then implement API endpoints.
