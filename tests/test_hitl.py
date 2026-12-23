"""Tests for Human-in-the-Workflow state transitions, review endpoints, versioning, and downstream impact analysis."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import SessionLocal, get_db
from app.main import app
from app.models.models import Base, Artifact

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_hitl.db"

# Override the engine used by SessionLocal too
from app import database as db_module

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


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_artifact_lifecycle_and_review():
    db = TestingSessionLocal()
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
    db.close()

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
    db = TestingSessionLocal()
    art_obj = db.query(Artifact).filter(Artifact.id == art_id).first()
    art_obj.status = "needs_human_review"
    db.commit()
    db.close()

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
    assert len(versions_data["versions"]) == 2
    assert versions_data["versions"][0]["version"] == 1
    assert versions_data["versions"][1]["version"] == 1


def test_downstream_impact_staleness():
    db = TestingSessionLocal()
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
