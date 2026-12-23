"""API endpoints for Human-in-the-Loop review, approval, editing, versioning, and downstream impact analysis."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Artifact, ArtifactVersion, ReviewComment
from app.schemas import ArtifactReview, ArtifactStatus, ArtifactUpdate

router = APIRouter(prefix="/artifacts", tags=["artifacts"])

# Valid state transitions
VALID_TRANSITIONS = {
    ArtifactStatus.DRAFT: [ArtifactStatus.VALIDATING, ArtifactStatus.BLOCKED],
    ArtifactStatus.VALIDATING: [ArtifactStatus.NEEDS_HUMAN_REVIEW, ArtifactStatus.BLOCKED],
    ArtifactStatus.NEEDS_HUMAN_REVIEW: [ArtifactStatus.APPROVED, ArtifactStatus.REJECTED, ArtifactStatus.BLOCKED],
    ArtifactStatus.APPROVED: [ArtifactStatus.STALE, ArtifactStatus.DRAFT],  # Editing approved converts to new draft version
    ArtifactStatus.REJECTED: [ArtifactStatus.DRAFT],  # Regeneration creates a new draft attempt
    ArtifactStatus.BLOCKED: [ArtifactStatus.DRAFT],
    ArtifactStatus.STALE: [ArtifactStatus.NEEDS_HUMAN_REVIEW, ArtifactStatus.DRAFT],
}


def _validate_transition(current_status: str, new_status: str) -> None:
    current_enum = ArtifactStatus(current_status)
    new_enum = ArtifactStatus(new_status)
    allowed = VALID_TRANSITIONS.get(current_enum, [])
    if new_enum not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from '{current_status}' to '{new_status}'. Allowed transitions: {[s.value for s in allowed]}",
        )


def _mark_downstream_stale(artifact_id: str, db: Session) -> List[str]:
    """Recursively identify and mark downstream dependent artifacts as stale."""
    stale_ids = []
    children = db.query(Artifact).filter(Artifact.source_id == artifact_id).all()
    for child in children:
        if child.status != ArtifactStatus.STALE.value:
            # Save version before updating status
            version_record = ArtifactVersion(
                artifact_id=child.id,
                version=child.version,
                status=child.status,
                data=child.data,
                change_description=f"Marked stale due to upstream change in artifact {artifact_id}",
                reviewer_info="system_staleness_cascade",
            )
            db.add(version_record)

            child.status = ArtifactStatus.STALE.value
            child.updated_at = datetime.now(timezone.utc)
            stale_ids.append(child.id)

            # Recurse downstream
            stale_ids.extend(_mark_downstream_stale(child.id, db))

    return stale_ids


@router.get("/", response_model=List[Dict[str, Any]])
def list_artifacts(db: Session = Depends(get_db)):
    """List all artifacts with their current status and version."""
    artifacts = db.query(Artifact).all()
    return [
        {
            "id": a.id,
            "type": a.type,
            "version": a.version,
            "status": a.status,
            "created_at": a.created_at,
            "updated_at": a.updated_at,
            "source_id": a.source_id,
        }
        for a in artifacts
    ]


@router.get("/{artifact_id}")
def get_artifact(artifact_id: str, db: Session = Depends(get_db)):
    """Get complete artifact details including content and current status."""
    artifact = db.query(Artifact).filter(Artifact.id == artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    comments = [
        {"id": c.id, "author": c.author, "comment": c.comment, "created_at": c.created_at}
        for c in artifact.comments
    ]

    return {
        "id": artifact.id,
        "type": artifact.type,
        "version": artifact.version,
        "status": artifact.status,
        "data": artifact.data,
        "source_id": artifact.source_id,
        "reviewer_info": artifact.reviewer_info,
        "change_description": artifact.change_description,
        "created_at": artifact.created_at,
        "updated_at": artifact.updated_at,
        "comments": comments,
    }


@router.patch("/{artifact_id}")
def edit_artifact(artifact_id: str, update: ArtifactUpdate, db: Session = Depends(get_db)):
    """Edit artifact content. Creates a new version and handles downstream staleness if approved."""
    artifact = db.query(Artifact).filter(Artifact.id == artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    # Preserve current state in version history before mutating
    version_record = ArtifactVersion(
        artifact_id=artifact.id,
        version=artifact.version,
        status=artifact.status,
        data=artifact.data,
        change_description=artifact.change_description or "Previous version preserved before edit",
        reviewer_info=artifact.reviewer_info,
    )
    db.add(version_record)

    # Was it approved? If so, editing forces downstream staleness analysis
    was_approved = artifact.status == ArtifactStatus.APPROVED.value

    # Update artifact
    artifact.version += 1
    artifact.data = update.data
    artifact.change_description = update.change_description or f"Edited to version {artifact.version}"
    artifact.reviewer_info = update.reviewer_info
    artifact.updated_at = datetime.now(timezone.utc)

    # Reset status to draft for review
    artifact.status = ArtifactStatus.DRAFT.value

    stale_impact = []
    if was_approved:
        stale_impact = _mark_downstream_stale(artifact.id, db)

    db.commit()
    db.refresh(artifact)

    return {
        "message": f"Artifact updated to version {artifact.version}",
        "artifact_id": artifact.id,
        "version": artifact.version,
        "status": artifact.status,
        "downstream_stale_artifacts": stale_impact,
    }


@router.post("/{artifact_id}/review")
def review_artifact(artifact_id: str, review: ArtifactReview, db: Session = Depends(get_db)):
    """Approve, reject, or request regeneration for an artifact."""
    artifact = db.query(Artifact).filter(Artifact.id == artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    action = review.action.lower()
    if action == "approve":
        target_status = ArtifactStatus.APPROVED.value
    elif action == "reject":
        target_status = ArtifactStatus.REJECTED.value
    elif action == "request_regeneration":
        target_status = ArtifactStatus.DRAFT.value
    else:
        raise HTTPException(status_code=400, detail=f"Invalid review action: {review.action}")

    _validate_transition(artifact.status, target_status)

    # Save version record
    version_record = ArtifactVersion(
        artifact_id=artifact.id,
        version=artifact.version,
        status=artifact.status,
        data=artifact.data,
        change_description=f"Status changed from {artifact.status} to {target_status} via review ({action})",
        reviewer_info=review.reviewer_info or "reviewer",
    )
    db.add(version_record)

    artifact.status = target_status
    artifact.reviewer_info = review.reviewer_info or "reviewer"
    artifact.updated_at = datetime.now(timezone.utc)

    if review.comment:
        comment_record = ReviewComment(
            artifact_id=artifact.id,
            author=review.reviewer_info or "reviewer",
            comment=f"[{action.upper()}] {review.comment}",
        )
        db.add(comment_record)

    db.commit()
    db.refresh(artifact)

    return {
        "message": f"Artifact status changed to {target_status}",
        "artifact_id": artifact.id,
        "version": artifact.version,
        "status": artifact.status,
    }


@router.get("/{artifact_id}/versions")
def get_artifact_versions(artifact_id: str, db: Session = Depends(get_db)):
    """Retrieve full version history for an artifact."""
    artifact = db.query(Artifact).filter(Artifact.id == artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    versions = (
        db.query(ArtifactVersion)
        .filter(ArtifactVersion.artifact_id == artifact_id)
        .order_by(ArtifactVersion.version.asc())
        .all()
    )

    history = [
        {
            "version": v.version,
            "status": v.status,
            "data": v.data,
            "change_description": v.change_description,
            "reviewer_info": v.reviewer_info,
            "created_at": v.created_at,
        }
        for v in versions
    ]

    return {"artifact_id": artifact_id, "versions": history}


@router.get("/{artifact_id}/diff/{target_version}")
def compare_artifact_versions(artifact_id: str, target_version: int, db: Session = Depends(get_db)):
    """Compare current version data with a specific past version."""
    artifact = db.query(Artifact).filter(Artifact.id == artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")

    past_version = (
        db.query(ArtifactVersion)
        .filter(ArtifactVersion.artifact_id == artifact_id, ArtifactVersion.version == target_version)
        .first()
    )
    if not past_version:
        raise HTTPException(status_code=404, detail=f"Version {target_version} not found")

    return {
        "artifact_id": artifact_id,
        "current_version": artifact.version,
        "current_data": artifact.data,
        "target_version": past_version.version,
        "target_data": past_version.data,
    }
