"""Concurrency-safe, DB-backed readable ID generator.

Never uses MAX(id)+1. Uses an id_sequences counter table with optimistic
CAS (compare-and-swap) retry so it works on both SQLite and PostgreSQL.
"""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import text, select
from sqlalchemy.orm import Session

from app.models.models import IdSequence

logger = logging.getLogger("agentify.id_generator")

# entity type -> prefix suffix
ENTITY_SUFFIX = {
    "requirement": "REQ",
    "scenario": "TS",
    "test_case": "TC",
    "script": "SCR",
    "execution": "EXE",
    "defect": "BUG",
    "review": "REV",
    "agent_artifact": "AGT",
    "report": "REP",
}

# Type -> entity suffix mapping for artifacts
ARTIFACT_TYPE_TO_SUFFIX = {
    "requirement": "REQ",
    "scenario": "TS",
    "test_case": "TC",
    "script": "SCR",
    "execution": "EXE",
    "report": "REP",
}


def _project_alias(project_key: Optional[str]) -> str:
    """Return a project alias. Jira project key if present, else LOCAL01."""
    if project_key and str(project_key).strip():
        return str(project_key).strip().upper()
    return "LOCAL01"


def next_readable_id(db: Session, project_key: Optional[str], entity_type: str, max_retries: int = 10) -> str:
    """Allocate the next readable ID for a project+entity type.

    Uses optimistic CAS on id_sequences row. Creates the row if missing.
    """
    alias = _project_alias(project_key)
    suffix = ENTITY_SUFFIX.get(entity_type, entity_type.upper()[:3])
    prefix = f"{alias}-{suffix}"

    for attempt in range(max_retries):
        # Always start from a clean transaction so a previous CAS miss/rollback
        # cannot leave a stale identity-map entry behind on a reused session.
        db.rollback()
        row = db.execute(
            select(IdSequence).where(IdSequence.prefix == prefix)
        ).scalar_one_or_none()

        if row is None:
            # Try to insert; may collide with concurrent insert -> retry
            try:
                seq = IdSequence(prefix=prefix, current_value=1)
                db.add(seq)
                db.flush()
                db.commit()
                value = 1
            except Exception:
                db.rollback()
                continue
        else:
            old = row.current_value
            new = old + 1
            # CAS update
            res = db.execute(
                text("UPDATE id_sequences SET current_value = :new, updated_at = CURRENT_TIMESTAMP WHERE prefix = :p AND current_value = :old"),
                {"new": new, "old": old, "p": prefix},
            )
            if res.rowcount != 1:
                db.rollback()
                continue
            db.commit()
            value = new

        readable = f"{prefix}-{value:04d}"
        return readable

    raise RuntimeError(f"Failed to allocate readable ID for {prefix} after {max_retries} attempts")


def entity_suffix_for_artifact_type(artifact_type: str) -> str:
    return ARTIFACT_TYPE_TO_SUFFIX.get(artifact_type, "AGT")
