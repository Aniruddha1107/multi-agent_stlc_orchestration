"""API routes for end-to-end orchestration workflow."""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from app.orchestration.workflow import orchestrator

router = APIRouter()


class WorkflowStartRequest(BaseModel):
    issue_key: Optional[str] = None
    jql: Optional[str] = None
    text: Optional[str] = None
    target_url: str = ""
    environment: str = "qa"
    browser: str = "chrome"
    report_format: str = "json"


@router.post("/orchestration/start")
async def start_workflow(req: WorkflowStartRequest):
    state = orchestrator.start(**req.dict())
    return orchestrator.run_until_pause(state.workflow_id).to_dict()


@router.get("/orchestration/{workflow_id}")
async def get_workflow(workflow_id: str):
    state = orchestrator.get(workflow_id)
    if not state:
        return {"status": "error", "message": "Workflow not found"}
    return state.to_dict()


@router.post("/orchestration/{workflow_id}/advance")
async def advance_workflow(workflow_id: str, approved: bool = True):
    state = orchestrator.advance(workflow_id, approved=approved)
    return state.to_dict()


@router.post("/orchestration/{workflow_id}/cancel")
async def cancel_workflow(workflow_id: str):
    state = orchestrator.cancel(workflow_id)
    return state.to_dict()
