"""Unit tests for Autonomous Multi-Agent Automation Script Self-Correction and Quality Validation."""

import pytest
from app.api.agents.automation_agent import AutomationAgent
from app.schemas import TestCaseOutput, AutomationInput, AutomationOutput
from app.api.agents.refinement_loop import ValidationResult


def test_automation_quality_validator_detects_missing_assertions():
    agent = AutomationAgent()
    tc = TestCaseOutput(
        test_case_id="TC-AUTH-001",
        scenario_id="SCN-01",
        title="Test Navigation Only",
        steps=["Navigate to URL"],
        expected_results=["Page opens"]
    )

    # Script without assertions
    bad_script = """
import pytest
from playwright.sync_api import sync_playwright

def test_tc_auth_001(playwright):
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context()
    page = context.new_page()
    try:
        page.goto("http://localhost:8080")
    finally:
        context.close()
        browser.close()
"""
    output = AutomationOutput(
        script_id="SCR-9999",
        test_case_id="TC-AUTH-001",
        framework="playwright",
        script_content=bad_script,
        script_path="artifacts/scripts/TC-AUTH-001_test.py"
    )

    validation = agent.validate_artifact(output)
    assert not validation.is_valid
    assert any("assertions" in err.lower() for err in validation.errors)


def test_automation_quality_validator_accepts_valid_script():
    agent = AutomationAgent()
    tc = TestCaseOutput(
        test_case_id="TC-AUTH-002",
        scenario_id="SCN-02",
        title="Test Valid Script",
        steps=["Navigate to URL", "Verify Title"],
        expected_results=["Title matches"]
    )

    good_script = """
import pytest
from playwright.sync_api import sync_playwright, expect

def test_tc_auth_002(playwright):
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context()
    page = context.new_page()
    try:
        page.goto("http://localhost:8080")
        expect(page).to_have_url("http://localhost:8080")
    finally:
        context.close()
        browser.close()
"""
    output = AutomationOutput(
        script_id="SCR-8888",
        test_case_id="TC-AUTH-002",
        framework="playwright",
        script_content=good_script,
        script_path="artifacts/scripts/TC-AUTH-002_test.py"
    )

    validation = agent.validate_artifact(output)
    assert validation.is_valid
    assert len(validation.errors) == 0


def test_automation_refinement_fixes_missing_assertions():
    agent = AutomationAgent()
    tc = TestCaseOutput(
        test_case_id="TC-AUTH-003",
        scenario_id="SCN-03",
        title="Test Refinement",
        steps=["Navigate to URL"],
        expected_results=["Verified"]
    )

    bad_script = """
import pytest
from playwright.sync_api import sync_playwright

def test_tc_auth_003(playwright):
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context()
    page = context.new_page()
    try:
        page.goto("http://localhost:8080")
        # TODO: application-specific assertions must be added once
    finally:
        context.close()
        browser.close()
"""
    output = AutomationOutput(
        script_id="SCR-7777",
        test_case_id="TC-AUTH-003",
        framework="playwright",
        script_content=bad_script,
        script_path="artifacts/scripts/TC-AUTH-003_test.py"
    )

    validation = agent.validate_artifact(output)
    assert not validation.is_valid

    refined = agent.refine_artifact(output, validation)
    validation_after = agent.validate_artifact(refined)
    assert validation_after.is_valid
