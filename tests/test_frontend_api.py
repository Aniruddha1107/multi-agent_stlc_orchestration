"""Tests for the Streamlit frontend API client and helper components."""

from __future__ import annotations

from unittest.mock import patch
import json
import requests
import pytest

from frontend.api_client import AgentifyAPIError, list_artifacts, get_artifact


class _FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, json_data, status_code=200):
        self._json = json_data
        self.status_code = status_code
        self.text = json.dumps(json_data) if status_code < 400 else ""

    def raise_for_status(self):
        if self.status_code >= 400:
            http_err = requests.HTTPError(f"HTTP {self.status_code}")
            http_err.response = self
            raise http_err

    def json(self):
        return self._json


def _mock_get(payload, status_code=200):
    return patch("frontend.api_client.requests.get", return_value=_FakeResponse(payload, status_code))


# ---------------------------------------------------------------------------
# list_artifacts
# ---------------------------------------------------------------------------

def test_list_artifacts_returns_artifact_list():
    payload = [
        {"id": "a1", "type": "requirement", "version": 1, "status": "draft"},
        {"id": "a2", "type": "scenario", "version": 2, "status": "approved"},
    ]
    with _mock_get(payload):
        result = list_artifacts()
    assert result == payload


def test_list_artifacts_raises_on_http_error():
    with _mock_get({"detail": "Not found"}, status_code=404):
        with pytest.raises(AgentifyAPIError):
            list_artifacts()


# ---------------------------------------------------------------------------
# get_artifact
# ---------------------------------------------------------------------------

def test_get_artifact_returns_detail():
    payload = {
        "id": "a1",
        "type": "requirement",
        "version": 1,
        "status": "needs_human_review",
        "data": {"title": "Flight Booking"},
        "comments": [],
    }
    with _mock_get(payload):
        result = get_artifact("a1")
    assert result["id"] == "a1"
    assert result["status"] == "needs_human_review"
    assert result["data"]["title"] == "Flight Booking"


def test_get_artifact_raises_on_404():
    with _mock_get({"detail": "Artifact not found"}, status_code=404):
        with pytest.raises(AgentifyAPIError):
            get_artifact("missing")
