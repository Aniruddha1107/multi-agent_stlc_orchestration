"""Tests for end-to-end orchestration workflow."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_orchestration_text_flow_pauses_at_requirement():
    resp = client.post("/api/orchestration/start", json={
        "text": "The system shall allow users to search for flights by origin, destination, and date.",
        "target_url": "https://example.com",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["paused"] is True
    assert data["current_stage"] == "requirement"
    assert "requirement" in data["artifacts"]
    wf_id = data["workflow_id"]

    # Advance (approve requirement)
    resp2 = client.post(f"/api/orchestration/{wf_id}/advance", json={"approved": True})
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["paused"] is True
    assert data2["current_stage"] == "scenario"
    assert "scenario" in data2["artifacts"]


def test_orchestration_cancel():
    resp = client.post("/api/orchestration/start", json={
        "text": "Simple requirement text for cancellation test path.",
        "target_url": "https://example.com",
    })
    assert resp.status_code == 200
    wf_id = resp.json()["workflow_id"]
    resp2 = client.post(f"/api/orchestration/{wf_id}/cancel")
    assert resp2.status_code == 200
    assert resp2.json()["current_stage"] == "failed"


def test_orchestration_not_found():
    resp = client.get("/api/orchestration/nonexistent-id")
    assert resp.status_code == 200
    assert resp.json().get("status") == "error"