"""Tests for the Locator Repair Agent (secondary capability per CLAUDE.md §12 #1)."""

import pytest

from app.api.agents.locator_repair_agent import LocatorRepairAgent
from app.schemas import LocatorRepairInput


@pytest.fixture
def agent():
    return LocatorRepairAgent()


def test_locator_repair_valid_input_generates_proposals(agent):
    """A valid broken locator should produce at least one proposed replacement."""
    result = agent.run(LocatorRepairInput(
        broken_locator="#submit-btn",
        locator_type="css",
        target_url="https://example.com/login",
        test_case_id="TC-0001",
    ))
    assert result["status"] in ("success", "needs_human_review")
    output = result["output"]
    assert output is not None
    assert output["original_locator"] == "#submit-btn"
    assert output["original_locator_type"] == "css"
    assert len(output["proposed_locators"]) >= 1
    assert output["repair_id"].startswith("LR-")
    assert output["status"] == "pending_review"


def test_locator_repair_missing_locator_blocked(agent):
    """Missing broken locator should be blocked."""
    result = agent.run(LocatorRepairInput(
        broken_locator="",
        locator_type="css",
        target_url="https://example.com",
    ))
    assert result["status"] == "blocked"
    assert "locator" in result["error"].lower()


def test_locator_repair_missing_target_url_blocked(agent):
    """Missing target URL should be blocked."""
    result = agent.run(LocatorRepairInput(
        broken_locator="#submit-btn",
        locator_type="css",
        target_url="",
    ))
    assert result["status"] == "blocked"
    assert "target url" in result["error"].lower()


def test_locator_repair_proposals_differ_from_original(agent):
    """Proposed locators should not include the original locator."""
    result = agent.run(LocatorRepairInput(
        broken_locator=".btn",
        locator_type="css",
        target_url="https://example.com",
    ))
    output = result["output"]
    assert output["original_locator"] not in output["proposed_locators"]


def test_locator_repair_refinement_loop_attempts_recorded(agent):
    """The refinement loop should record attempts and final validation status."""
    result = agent.run(LocatorRepairInput(
        broken_locator="#login",
        locator_type="css",
        target_url="https://example.com",
    ))
    assert "refinement_history" in result
    assert "attempts_used" in result
    assert result["attempts_used"] >= 1
    assert len(result["refinement_history"]) == result["attempts_used"]


def test_locator_repair_independent_direct_input(agent):
    """The agent must work independently without prior agents having run."""
    result = agent.run(LocatorRepairInput(
        broken_locator="input[name='username']",
        locator_type="css",
        target_url="https://example.com/signup",
        failed_script_id="SCR-0001",
        test_case_id="TC-0002",
    ))
    assert result["status"] in ("success", "needs_human_review")
    output = result["output"]
    assert output["source_script_id"] == "SCR-0001"
    assert output["test_case_id"] == "TC-0002"
