"""Deterministic end-to-end orchestration workflow for Agentify.

Connects independent specialist agents in sequence while keeping each agent
independently callable. Manages workflow state, pauses at human approval gates,
and supports resuming from a saved checkpoint.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from app.api.agents.jira_agent import JiraAgent
from app.api.agents.requirement_agent import RequirementAgent
from app.api.agents.scenario_agent import ScenarioAgent
from app.api.agents.test_case_agent import TestCaseAgent
from app.api.agents.automation_agent import AutomationAgent
from app.api.agents.execution_agent import ExecutionAgent
from app.api.agents.reporting_agent import ReportingAgent
from app.services.cost_tracker import tracker
from app.services.artifact_persistence import persist_agent_artifact

from app.schemas import (
    JiraStoryInput,
    RequirementInput,
    ScenarioInput,
    TestCaseInput,
    AutomationInput,
    ExecutionInput,
    ReportInput,
)


class WorkflowStage(str, Enum):
    JIRA = "jira"
    REQUIREMENT = "requirement"
    SCENARIO = "scenario"
    TEST_CASE = "test_case"
    AUTOMATION = "automation"
    EXECUTION = "execution"
    REPORTING = "reporting"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"


STAGE_ORDER = [
    WorkflowStage.JIRA,
    WorkflowStage.REQUIREMENT,
    WorkflowStage.SCENARIO,
    WorkflowStage.TEST_CASE,
    WorkflowStage.AUTOMATION,
    WorkflowStage.EXECUTION,
    WorkflowStage.REPORTING,
    WorkflowStage.COMPLETED,
]


@dataclass
class WorkflowState:
    workflow_id: str
    target_url: str = ""
    environment: str = "qa"
    browser: str = "chrome"
    report_format: str = "json"
    current_stage: WorkflowStage = WorkflowStage.JIRA
    artifacts: Dict[str, Any] = field(default_factory=dict)
    history: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    paused: bool = False
    pause_reason: Optional[str] = None
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "target_url": self.target_url,
            "environment": self.environment,
            "browser": self.browser,
            "report_format": self.report_format,
            "current_stage": self.current_stage.value,
            "artifacts": self.artifacts,
            "history": self.history,
            "errors": self.errors,
            "paused": self.paused,
            "pause_reason": self.pause_reason,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


class WorkflowOrchestrator:
    """Deterministic orchestrator chaining independent agents."""

    def __init__(self):
        self.jira = JiraAgent()
        self.requirement = RequirementAgent()
        self.scenario = ScenarioAgent()
        self.test_case = TestCaseAgent()
        self.automation = AutomationAgent()
        self.execution = ExecutionAgent()
        self.reporting = ReportingAgent()
        self._workflows: Dict[str, WorkflowState] = {}

    def start(self, *, issue_key: Optional[str] = None, jql: Optional[str] = None,
             text: Optional[str] = None, target_url: str = "", environment: str = "qa",
             browser: str = "chrome", report_format: str = "json") -> WorkflowState:
        wf_id = str(uuid.uuid4())
        state = WorkflowState(
            workflow_id=wf_id,
            target_url=target_url,
            environment=environment,
            browser=browser,
            report_format=report_format,
        )
        self._workflows[wf_id] = state
        # Seed Jira input into artifacts for first stage
        state.artifacts["jira_input"] = {"issue_key": issue_key, "jql": jql, "text": text}
        return state

    def get(self, workflow_id: str) -> Optional[WorkflowState]:
        return self._workflows.get(workflow_id)

    def run_until_pause(self, workflow_id: str) -> WorkflowState:
        state = self._workflows[workflow_id]
        while state.current_stage not in (WorkflowStage.COMPLETED, WorkflowStage.FAILED, WorkflowStage.PAUSED):
            self._run_stage(state)
            if state.paused:
                break
        return state

    def _run_stage(self, state: WorkflowState):
        stage = state.current_stage
        record = {"stage": stage.value, "started_at": datetime.now(timezone.utc).isoformat()}
        try:
            if stage == WorkflowStage.JIRA:
                inp = state.artifacts.get("jira_input", {})
                if inp.get("text"):
                    # Skip Jira, build a synthetic story from text
                    story = {
                        "issue_key": "MANUAL",
                        "summary": inp["text"][:80],
                        "description": inp["text"],
                        "acceptance_criteria": "",
                        "project_key": "MANUAL",
                        "issue_type": "Story",
                        "status": "Open",
                        "raw": {},
                    }
                    result = {"status": "success", "agent": "jira", "output": story}
                else:
                    ji = JiraStoryInput(issue_key=inp.get("issue_key"), jql=inp.get("jql"))
                    with tracker.track("jira_integration_agent"):
                        result = self.jira.run(ji)
                state.artifacts["jira"] = result
                if result.get("status") != "success":
                    state.errors.append(result.get("error", "Jira failed"))
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                story_out = result["output"]
                # Pause for human approval of requirements input (Jira story review gate)
                state.artifacts["story"] = story_out
                state.current_stage = WorkflowStage.REQUIREMENT

            elif stage == WorkflowStage.REQUIREMENT:
                story = state.artifacts.get("story")
                if story is None:
                    state.errors.append("Missing story for requirement stage")
                    state.current_stage = WorkflowStage.FAILED
                    return
                from app.schemas import JiraStoryOutput
                try:
                    story_obj = JiraStoryOutput(**story)
                except Exception:
                    story_obj = None
                ri = RequirementInput(story=story_obj, text=story.get("description") if story_obj is None else None)
                with tracker.track("requirement_analysis_agent"):
                    result = self.requirement.run(ri)
                state.artifacts["requirement"] = result
                if result.get("status") not in ("success", "needs_human_review"):
                    state.errors.append(result.get("error", "Requirement failed"))
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                # Persist as reviewable artifact
                try:
                    art_id = persist_agent_artifact("requirement", result)
                    if art_id:
                        state.artifacts["requirement_artifact_id"] = art_id
                except Exception:
                    pass
                # Pause for human approval of requirement artifact
                state.paused = True
                state.pause_reason = "Requirement artifact requires human review/approval before proceeding."
                record["status"] = result.get("status")
                state.history.append(record)
                return

            elif stage == WorkflowStage.SCENARIO:
                req = state.artifacts.get("requirement", {}).get("output")
                if not req:
                    state.errors.append("Missing requirement for scenario stage")
                    state.current_stage = WorkflowStage.FAILED
                    return
                from app.schemas import RequirementOutput
                ro = RequirementOutput(**req)
                si = ScenarioInput(requirement=ro)
                with tracker.track("scenario_generation_agent"):
                    result = self.scenario.run(si)
                state.artifacts["scenario"] = result
                if result.get("status") not in ("success", "needs_human_review"):
                    state.errors.append(result.get("error", "Scenario failed"))
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                try:
                    req_id = state.artifacts.get("requirement_artifact_id")
                    art_id = persist_agent_artifact("scenario", result, source_artifact_id=req_id)
                    if art_id:
                        state.artifacts["scenario_artifact_id"] = art_id
                except Exception:
                    pass
                state.paused = True
                state.pause_reason = "Scenario artifact requires human review/approval before proceeding."
                record["status"] = result.get("status")
                state.history.append(record)
                return

            elif stage == WorkflowStage.TEST_CASE:
                scen = state.artifacts.get("scenario", {}).get("output")
                if not scen:
                    state.errors.append("Missing scenario for test case stage")
                    state.current_stage = WorkflowStage.FAILED
                    return
                from app.schemas import ScenarioOutput
                so = ScenarioOutput(**scen)
                tci = TestCaseInput(scenario=so)
                with tracker.track("test_case_design_agent"):
                    result = self.test_case.run(tci)
                state.artifacts["test_case"] = result
                if result.get("status") not in ("success", "needs_human_review"):
                    state.errors.append(result.get("error", "Test case failed"))
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                try:
                    scen_id = state.artifacts.get("scenario_artifact_id")
                    art_id = persist_agent_artifact("test_case", result, source_artifact_id=scen_id)
                    if art_id:
                        state.artifacts["test_case_artifact_id"] = art_id
                except Exception:
                    pass
                state.paused = True
                state.pause_reason = "Test case artifact requires human review/approval before proceeding."
                record["status"] = result.get("status")
                state.history.append(record)
                return

            elif stage == WorkflowStage.AUTOMATION:
                tc = state.artifacts.get("test_case", {}).get("output")
                if not tc:
                    state.errors.append("Missing test case for automation stage")
                    state.current_stage = WorkflowStage.FAILED
                    return
                if not state.target_url:
                    state.errors.append("target_url is required for automation stage")
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                from app.schemas import TestCaseOutput
                tco = TestCaseOutput(**tc)
                ai = AutomationInput(test_case=tco, target_url=state.target_url)
                with tracker.track("automation_agent"):
                    result = self.automation.run(ai)
                state.artifacts["automation"] = result
                if result.get("status") not in ("success", "needs_human_review"):
                    state.errors.append(result.get("error", "Automation failed"))
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                try:
                    tc_id = state.artifacts.get("test_case_artifact_id")
                    art_id = persist_agent_artifact("automation", result, source_artifact_id=tc_id)
                    if art_id:
                        state.artifacts["automation_artifact_id"] = art_id
                except Exception:
                    pass
                state.paused = True
                state.pause_reason = "Automation script requires human review/approval before proceeding."
                record["status"] = result.get("status")
                state.history.append(record)
                return

            elif stage == WorkflowStage.EXECUTION:
                auto = state.artifacts.get("automation", {}).get("output")
                if not auto:
                    state.errors.append("Missing automation for execution stage")
                    state.current_stage = WorkflowStage.FAILED
                    return
                ei = ExecutionInput(
                    script_id=auto.get("script_id", ""),
                    script_content=auto.get("script_content", ""),
                    script_path=auto.get("script_path", ""),
                    environment=state.environment,
                    browser=state.browser,
                )
                with tracker.track("execution_agent"):
                    result = self.execution.run(ei)
                state.artifacts["execution"] = result
                if result.get("status") not in ("success", "passed", "failed"):
                    state.errors.append(result.get("error", "Execution failed"))
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                try:
                    auto_id = state.artifacts.get("automation_artifact_id")
                    art_id = persist_agent_artifact("execution", result, source_artifact_id=auto_id)
                    if art_id:
                        state.artifacts["execution_artifact_id"] = art_id
                except Exception:
                    pass
                state.current_stage = WorkflowStage.REPORTING
                record["status"] = result.get("status")
                state.history.append(record)
                return

            elif stage == WorkflowStage.REPORTING:
                exec_out = state.artifacts.get("execution", {}).get("output", {})
                exec_id = exec_out.get("execution_id")
                ri = ReportInput(execution_ids=[exec_id] if exec_id else [], format=state.report_format)
                with tracker.track("reporting_agent"):
                    result = self.reporting.run(ri)
                state.artifacts["report"] = result
                if result.get("status") != "success":
                    state.errors.append(result.get("error", "Reporting failed"))
                    state.current_stage = WorkflowStage.FAILED
                    record["status"] = "failed"
                    state.history.append(record)
                    return
                try:
                    exec_id = state.artifacts.get("execution_artifact_id")
                    art_id = persist_agent_artifact("reporting", result, source_artifact_id=exec_id)
                    if art_id:
                        state.artifacts["report_artifact_id"] = art_id
                except Exception:
                    pass
                state.current_stage = WorkflowStage.COMPLETED
                state.completed_at = datetime.now(timezone.utc).isoformat()
                record["status"] = "success"
                state.history.append(record)
                return

            else:
                state.current_stage = WorkflowStage.FAILED
                state.errors.append(f"Unknown stage: {stage}")
                record["status"] = "failed"
                state.history.append(record)
                return

        except Exception as exc:
            state.errors.append(str(exc))
            state.current_stage = WorkflowStage.FAILED
            record["status"] = "failed"
            record["error"] = str(exc)
            state.history.append(record)

    def advance(self, workflow_id: str, approved: bool = True) -> WorkflowState:
        state = self._workflows[workflow_id]
        if not state.paused:
            return state
        if not approved:
            state.paused = False
            state.current_stage = WorkflowStage.FAILED
            state.errors.append("Human rejected artifact; workflow stopped.")
            return state
        # Move to next stage
        current = state.current_stage
        idx = STAGE_ORDER.index(current) if current in STAGE_ORDER else -1
        if idx >= 0 and idx + 1 < len(STAGE_ORDER):
            state.current_stage = STAGE_ORDER[idx + 1]
        state.paused = False
        state.pause_reason = None
        return self.run_until_pause(workflow_id)

    def cancel(self, workflow_id: str) -> WorkflowState:
        state = self._workflows[workflow_id]
        state.paused = False
        state.current_stage = WorkflowStage.FAILED
        state.errors.append("Workflow cancelled by user.")
        return state


# Singleton instance for API use
orchestrator = WorkflowOrchestrator()
