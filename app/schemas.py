"""Pydantic schemas shared across agents and API boundaries."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class ArtifactStatus(str, Enum):
    DRAFT = "draft"
    VALIDATING = "validating"
    NEEDS_HUMAN_REVIEW = "needs_human_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    BLOCKED = "blocked"
    STALE = "stale"


class ArtifactBase(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: Optional[datetime] = None
    version: int = Field(default=1)
    status: ArtifactStatus = Field(default=ArtifactStatus.DRAFT)
    source: Optional[str] = None


class ArtifactUpdate(BaseModel):
    data: Dict[str, Any]
    change_description: Optional[str] = None
    reviewer_info: Optional[str] = None


class ArtifactReview(BaseModel):
    action: str  # approve, reject, request_regeneration
    comment: Optional[str] = None
    reviewer_info: Optional[str] = None


# --- Jira Integration Agent ---

class JiraStoryInput(BaseModel):
    issue_key: Optional[str] = None
    jql: Optional[str] = None
    project_key: Optional[str] = None


class JiraStoryOutput(BaseModel):
    issue_key: str
    summary: str
    description: str
    acceptance_criteria: Optional[str] = None
    project_key: str
    issue_type: str
    status: str
    raw: Dict[str, Any] = Field(default_factory=dict)


# --- Requirement Analysis Agent ---

class RequirementInput(BaseModel):
    story: Optional[JiraStoryOutput] = None
    text: Optional[str] = None
    document_path: Optional[str] = None


class RequirementOutput(BaseModel):
    requirement_id: str
    title: str
    description: str
    acceptance_criteria: List[str] = Field(default_factory=list)
    priority: str = "medium"
    tags: List[str] = Field(default_factory=list)


# --- Test Scenario Generation Agent ---

class ScenarioInput(BaseModel):
    requirement: RequirementOutput


class ScenarioOutput(BaseModel):
    scenario_id: str
    title: str
    description: str
    requirement_id: str
    test_type: str = "functional"
    steps: List[str] = Field(default_factory=list)
    expected_results: List[str] = Field(default_factory=list)


# --- Test Case Design Agent ---

class TestCaseInput(BaseModel):
    scenario: ScenarioOutput


class TestCaseOutput(BaseModel):
    test_case_id: str
    scenario_id: str
    title: str
    priority: str = "medium"
    preconditions: List[str] = Field(default_factory=list)
    steps: List[str] = Field(default_factory=list)
    expected_results: List[str] = Field(default_factory=list)
    test_data: Dict[str, Any] = Field(default_factory=dict)


# --- Automation Script Generation Agent ---

class StepTraceability(BaseModel):
    step_index: int
    step_description: str
    action_type: str  # navigate, click, fill, assert, wait, screenshot
    target_locator: Optional[str] = None
    expected_result: Optional[str] = None
    assertion_type: Optional[str] = None  # to_be_visible, to_have_text, to_have_url, custom


class AutomationInput(BaseModel):
    test_case: TestCaseOutput
    target_url: str
    framework: str = "playwright"


class AutomationOutput(BaseModel):
    script_id: str
    test_case_id: str
    framework: str
    script_content: str
    script_path: str
    checksum: Optional[str] = None
    traceability_matrix: List[StepTraceability] = Field(default_factory=list)


# --- Test Execution Agent ---

class ExecutionInput(BaseModel):
    script_id: str
    script_content: str
    script_path: str
    checksum: Optional[str] = None
    artifact_version: Optional[int] = None
    environment: str = "qa"
    browser: str = "chrome"
    parent_execution_id: Optional[str] = None
    project_key: Optional[str] = None


class Diagnostics(BaseModel):
    exception_type: Optional[str] = None
    failed_step_index: Optional[int] = None
    failed_locator: Optional[str] = None
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None


class ExecutionOutput(BaseModel):
    execution_id: str
    script_id: str
    status: str  # passed, failed, blocked, skipped
    duration_seconds: float
    logs: List[str] = Field(default_factory=list)
    screenshots: List[str] = Field(default_factory=list)
    evidence_path: Optional[str] = None
    failure_classification: Optional[str] = None
    diagnostics: Optional[Diagnostics] = None



# --- Reporting Agent ---

class ReportInput(BaseModel):
    execution_ids: List[str] = Field(default_factory=list)
    format: str = "json"


class ReportOutput(BaseModel):
    report_id: str
    format: str
    content: str
    file_path: str


# --- Locator Repair Agent ---

class LocatorRepairInput(BaseModel):
    broken_locator: str
    locator_type: str = "css"
    target_url: str
    context: Optional[str] = None
    failed_script_id: Optional[str] = None
    test_case_id: Optional[str] = None


class LocatorRepairOutput(BaseModel):
    repair_id: str
    original_locator: str
    original_locator_type: str
    proposed_locators: List[str] = Field(default_factory=list)
    proposed_locator_types: List[str] = Field(default_factory=list)
    justification: str
    confidence_score: float = 0.0
    verified: bool = False
    verification_method: str = ""
    source_script_id: Optional[str] = None
    test_case_id: Optional[str] = None
    status: str = "pending_review"
