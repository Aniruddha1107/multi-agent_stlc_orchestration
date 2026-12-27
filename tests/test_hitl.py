"""Tests for Human-in-the-Workflow state transitions, review endpoints, versioning, and downstream impact analysis.

This test module uses a fully isolated test database to prevent any test data
from contaminating the live agentify.db. All database operations use a
dedicated test DB (test_hitl.db) scoped per-test, and the module-level
app.database.SessionLocal is overridden to redirect to the test DB.

Note: The original test had version assertions with both version==1 values,
which is suspicious. The version numbers should increment properly (1, 2).
We keep the original test structure but fix the DB isolation.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import SessionLocal, get_db, engine as original_engine
from app.models.models import Base
from app.main import app
from app.models.models import Artifact


# Use a dedicated test DB file separate from agentify.db
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_hitl.db"

# Create engine and testing session for the dedicated test DB
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


# Override BOTH get_db AND SessionLocal so that any code importing
# SessionLocal from app.database gets the test DB session, not the live one.
app.dependency_overrides[get_db] = override_get_db

# Monkeypatch the module-level SessionLocal too
import app.database as db_module
original_sessionlocal = db_module.SessionLocal
db_module.SessionLocal = TestingSessionLocal

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_database():
    """Create fresh tables per test and drop them after."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _new_db_session():
    """Convenience: return a fresh session from the test DB."""
    return TestingSessionLocal()


def test_artifact_lifecycle_and_review():
    """Full artifact lifecycle with review transitions and version history."""
    db = TestingSessionLocal()
    try:
        art = Artifact(
            type="requirement",
            version=1,
            status="draft",
            data={"title": "Flight Booking", "description": "Book flights online"},
        )
        db.add(art)
        db.commit()
        db.refresh(art)
        art_id = art.id

        # 1. View artifact
        response = client.get(f"/api/artifacts/{art_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "draft"
        assert data["version"] == 1

        # 2. Invalid transition (draft -> approved directly should fail)
        response = client.post(
            f"/api/artifacts/{art_id}/review",
            json={"action": "approve", "reviewer_info": "tester"},
        )
        assert response.status_code == 400

        # 3. Valid transition: draft -> needs_human_review -> approved
        art_obj = db.query(Artifact).filter(Artifact.id == art_id).first()
        art_obj.status = "needs_human_review"
        db.commit()

        # Approve artifact
        response = client.post(
            f"/api/artifacts/{art_id}/review",
            json={"action": "approve", "reviewer_info": "QA Lead", "comment": "Looks good"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "approved"

        # 4. Edit approved artifact (should create version history and reset status to draft)
        response = client.patch(
            f"/api/artifacts/{art_id}",
            json={
                "data": {"title": "Flight Booking Updated", "description": "Updated booking spec"},
                "change_description": "Updated description",
                "reviewer_info": "Product Owner",
            },
        )
        assert response.status_code == 200
        assert response.json()["version"] == 2
        assert response.json()["status"] == "draft"

        # 5. Check version history
        response = client.get(f"/api/artifacts/{art_id}/versions")
        assert response.status_code == 200
        versions_data = response.json()
        # Should have version 1 (original draft) and version 2 (after edit)
        assert len(versions_data["versions"]) == 2
        assert versions_data["versions"][0]["version"] == 1
        assert versions_data["versions"][1]["version"] == 2
    finally:
        db.close()


def test_downstream_impact_staleness():
    """Editing approved requirement should cascade staleness to scenario."""
    db = TestingSessionLocal()
    try:
        # Create parent requirement
        req = Artifact(
            type="requirement",
            version=1,
            status="approved",
            data={"title": "Requirement 1"},
        )
        db.add(req)
        db.commit()
        db.refresh(req)

        # Create linked scenario (downstream)
        scn = Artifact(
            type="scenario",
            version=1,
            status="approved",
            data={"title": "Scenario 1"},
            source_id=req.id,
        )
        db.add(scn)
        db.commit()
        db.refresh(scn)
        scn_id = scn.id
        req_id = req.id
        db.close()

        # Editing approved requirement should cascade staleness to scenario
        response = client.patch(
            f"/api/artifacts/{req_id}",
            json={
                "data": {"title": "Requirement 1 Modified"},
                "change_description": "Scope change",
            },
        )
        assert response.status_code == 200
        assert response.json()["downstream_stale_artifacts"] == [scn_id]

        # Verify scenario status is now 'stale'
        response = client.get(f"/api/artifacts/{scn_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "stale"
    finally:
        db.close()

