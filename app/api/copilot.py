"""FastAPI routes for Agentify Copilot chatbot."""

from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.copilot_service import CopilotService

router = APIRouter(prefix="/api/copilot", tags=["copilot"])


class CopilotQueryRequest(BaseModel):
    artifact_id: str
    query: str


class CopilotEditRequest(BaseModel):
    artifact_id: str
    instruction: str


@router.post("/explain")
def explain_artifact(req: CopilotQueryRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Explain an artifact's structure, traceability, and review status."""
    service = CopilotService(db)
    explanation = service.explain_artifact(req.artifact_id)
    return {"status": "success", "explanation": explanation}


@router.post("/propose-edit")
def propose_edit(req: CopilotEditRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Propose controlled edits to an artifact based on natural language instruction."""
    service = CopilotService(db)
    result = service.propose_edit(req.artifact_id, req.instruction)
    if result.get("status") == "error":
        raise HTTPException(status_code=404, detail=result["message"])
    return result
