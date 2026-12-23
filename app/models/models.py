"""SQLAlchemy models for Agentify."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, JSON, ForeignKey, Text
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Artifact(Base):
    """Base model for all versioned artifacts with HITL states."""
    __tablename__ = "artifacts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    type = Column(String(50), nullable=False)  # requirement, scenario, test_case, script
    version = Column(Integer, default=1, nullable=False)
    status = Column(String(20), default="draft", nullable=False)  # draft, validating, needs_human_review, approved, rejected, blocked, stale
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)
    data = Column(JSON, nullable=False)
    source_id = Column(String(36), nullable=True)  # Traceability link to parent artifact ID
    reviewer_info = Column(String(100), nullable=True)
    change_description = Column(Text, nullable=True)

    versions = relationship("ArtifactVersion", back_populates="artifact", cascade="all, delete-orphan")
    comments = relationship("ReviewComment", back_populates="artifact", cascade="all, delete-orphan")


class ArtifactVersion(BaseModel if False else Base):
    """Immutable version history for artifacts."""
    __tablename__ = "artifact_versions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    artifact_id = Column(String(36), ForeignKey("artifacts.id"), nullable=False)
    version = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False)
    data = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    change_description = Column(Text, nullable=True)
    reviewer_info = Column(String(100), nullable=True)

    artifact = relationship("Artifact", back_populates="versions")


class ReviewComment(Base):
    """Review comments attached to artifacts."""
    __tablename__ = "review_comments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    artifact_id = Column(String(36), ForeignKey("artifacts.id"), nullable=False)
    author = Column(String(100), nullable=False, default="reviewer")
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    artifact = relationship("Artifact", back_populates="comments")


class Execution(Base):
    """Execution records for automation scripts."""
    __tablename__ = "executions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    artifact_id = Column(String(36), ForeignKey("artifacts.id"), nullable=False)
    status = Column(String(20), nullable=False)  # passed, failed, blocked, skipped
    duration_seconds = Column(Integer)
    logs = Column(Text)
    evidence_path = Column(String(255))
    created_at = Column(DateTime, default=_utcnow, nullable=False)
