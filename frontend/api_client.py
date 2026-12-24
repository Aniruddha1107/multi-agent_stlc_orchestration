"""Centralized API client for the Agentify FastAPI backend.

All backend communication flows through this module. The UI layer never
calls ``requests`` directly, which keeps error handling, timeouts, and
the base URL in one place.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import requests

BASE_URL = "http://localhost:8000/api"
TIMEOUT = 30


class AgentifyAPIError(Exception):
    """Raised when the backend API returns an error response."""


def _handle_response(response: requests.Response) -> Any:
    """Centralized response handling: raise on HTTP errors, return JSON."""
    try:
        response.raise_for_status()
    except (requests.HTTPError, Exception) as exc:
        # Check if it has status_code or response attribute (like requests.HTTPError or mock errors)
        status_code = getattr(getattr(exc, "response", None), "status_code", getattr(exc, "status_code", 400))
        detail = ""
        try:
            if hasattr(response, "json") and callable(response.json):
                detail = response.json().get("detail", str(exc))
        except (ValueError, AttributeError):
            detail = str(exc)
        raise AgentifyAPIError(
            f"API error ({status_code}): {detail or str(exc)}"
        ) from exc
    if response.status_code == 204 or not response.text.strip():
        return None
    return response.json()


# ---------------------------------------------------------------------------
# Artifact endpoints
# ---------------------------------------------------------------------------

def list_artifacts() -> List[Dict[str, Any]]:
    """List all artifacts with type, version, and status."""
    resp = requests.get(f"{BASE_URL}/artifacts/", timeout=TIMEOUT)
    return _handle_response(resp)


def get_artifact(artifact_id: str) -> Dict[str, Any]:
    """Get a single artifact by ID, including content, status, comments."""
    resp = requests.get(f"{BASE_URL}/artifacts/{artifact_id}", timeout=TIMEOUT)
    return _handle_response(resp)


def edit_artifact(
    artifact_id: str,
    data: Dict[str, Any],
    change_description: Optional[str] = None,
    reviewer_info: Optional[str] = None,
) -> Dict[str, Any]:
    """Edit artifact content. Creates a new version and resets status to draft."""
    payload: Dict[str, Any] = {"data": data}
    if change_description:
        payload["change_description"] = change_description
    if reviewer_info:
        payload["reviewer_info"] = reviewer_info
    resp = requests.patch(
        f"{BASE_URL}/artifacts/{artifact_id}", json=payload, timeout=TIMEOUT
    )
    return _handle_response(resp)


def review_artifact(
    artifact_id: str,
    action: str,
    comment: Optional[str] = None,
    reviewer_info: Optional[str] = None,
) -> Dict[str, Any]:
    """Approve, reject, or request regeneration for an artifact."""
    payload: Dict[str, Any] = {"action": action}
    if comment:
        payload["comment"] = comment
    if reviewer_info:
        payload["reviewer_info"] = reviewer_info
    resp = requests.post(
        f"{BASE_URL}/artifacts/{artifact_id}/review", json=payload, timeout=TIMEOUT
    )
    return _handle_response(resp)


def get_versions(artifact_id: str) -> Dict[str, Any]:
    """Get full version history for an artifact."""
    resp = requests.get(
        f"{BASE_URL}/artifacts/{artifact_id}/versions", timeout=TIMEOUT
    )
    return _handle_response(resp)


def compare_versions(artifact_id: str, target_version: int) -> Dict[str, Any]:
    """Compare current artifact data with a specific past version."""
    resp = requests.get(
        f"{BASE_URL}/artifacts/{artifact_id}/diff/{target_version}", timeout=TIMEOUT
    )
    return _handle_response(resp)


# ---------------------------------------------------------------------------
# Orchestration endpoints
# ---------------------------------------------------------------------------

def start_workflow(
    text: Optional[str] = None,
    issue_key: Optional[str] = None,
    jql: Optional[str] = None,
    target_url: str = "",
    environment: str = "qa",
    browser: str = "chrome",
    report_format: str = "json",
) -> Dict[str, Any]:
    payload = {
        "text": text,
        "issue_key": issue_key,
        "jql": jql,
        "target_url": target_url,
        "environment": environment,
        "browser": browser,
        "report_format": report_format,
    }
    resp = requests.post(f"{BASE_URL}/orchestration/start", json=payload, timeout=TIMEOUT)
    return _handle_response(resp)


def get_workflow(workflow_id: str) -> Dict[str, Any]:
    resp = requests.get(f"{BASE_URL}/orchestration/{workflow_id}", timeout=TIMEOUT)
    return _handle_response(resp)


def advance_workflow(workflow_id: str, approved: bool = True) -> Dict[str, Any]:
    resp = requests.post(
        f"{BASE_URL}/orchestration/{workflow_id}/advance",
        json={"approved": approved},
        timeout=TIMEOUT,
    )
    return _handle_response(resp)


def cancel_workflow(workflow_id: str) -> Dict[str, Any]:
    resp = requests.post(f"{BASE_URL}/orchestration/{workflow_id}/cancel", timeout=TIMEOUT)
    return _handle_response(resp)


# ---------------------------------------------------------------------------
# Copilot endpoints
# ---------------------------------------------------------------------------

def explain_artifact(artifact_id: str, query: str = "") -> Dict[str, Any]:
    payload = {"artifact_id": artifact_id, "query": query}
    resp = requests.post(f"{BASE_URL}/copilot/explain", json=payload, timeout=TIMEOUT)
    return _handle_response(resp)


def propose_edit(artifact_id: str, instruction: str) -> Dict[str, Any]:
    payload = {"artifact_id": artifact_id, "instruction": instruction}
    resp = requests.post(f"{BASE_URL}/copilot/propose-edit", json=payload, timeout=TIMEOUT)
    return _handle_response(resp)


# ---------------------------------------------------------------------------
# Execution / rerun endpoints
# ---------------------------------------------------------------------------


def list_executions() -> List[Dict[str, Any]]:
    """List all execution records for independent rerun selection."""
    resp = requests.get(f"{BASE_URL}/executions", timeout=TIMEOUT)
    return _handle_response(resp)


def rerun_execution(execution_id: str, environment: str = "qa", browser: str = "chrome") -> Dict[str, Any]:
    """Rerun a previous execution independently; creates a new immutable run record."""
    payload = {"environment": environment, "browser": browser}
    resp = requests.post(
        f"{BASE_URL}/executions/{execution_id}/rerun", json=payload, timeout=TIMEOUT
    )
    return _handle_response(resp)

