"""SQLAlchemy models for Agentify."""

import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, JSON, ForeignKey, Text
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()

class Artifact(Base):
    """Base model for all versioned artifacts."""
    __tablename__ = "artifacts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    type = Column(String(50), nullable=False)  # requirement, scenario, test_case, script
    version = Column(Integer, default=1, nullable=False)
    status = Column(String(20), default="draft", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    data = Column(JSON, nullable=False)
    source_id = Column(String(36), nullable=True)  # Traceability link to parent artifact ID

class Execution(Base):
    """Execution records for automation scripts."""
    __tablename__ = "executions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    artifact_id = Column(String(36), ForeignKey("artifacts.id"), nullable=False)
    status = Column(String(20), nullable=False)  # passed, failed, blocked, skipped
    duration_seconds = Column(Integer)
    logs = Column(Text)
    evidence_path = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
