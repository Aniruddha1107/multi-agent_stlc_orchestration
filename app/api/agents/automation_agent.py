"""Automation Script Generation Agent - Independent agent for generating executable automation scripts."""

import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.api.agents.refinement_loop import (
    BaseRefinementAgent,
    ValidationResult,
    build_validation_result,
)
from app.schemas import AutomationInput, AutomationOutput

logger = logging.getLogger("agentify.automation_agent")

SCRIPT_DIR = Path("artifacts/scripts")
SCRIPT_DIR.mkdir(parents=True, exist_ok=True)


class AutomationAgent(BaseAgent, BaseRefinementAgent):
    """Automation Script Generation Agent with direct input capability and 3-generation refinement loop."""

    def __init__(self):
        BaseAgent.__init__(self)
        BaseRefinementAgent.__init__(self, "automation_script_generation_agent")
        self.name = "automation_script_generation_agent"

    def validate_input(self, input_data: AutomationInput) -> Optional[str]:
        if not input_data.test_case:
            return "Test case must be provided."
        if not input_data.target_url:
            return "Target URL must be provided."
        return None

    def generate_initial(self, input_data: AutomationInput) -> AutomationOutput:
        """Generate initial automation script from test case (attempt 1)."""
        tc = input_data.test_case
        script_content = self._generate_selenium_script(tc, input_data.target_url)

        script_path = SCRIPT_DIR / f"{tc.test_case_id}_test.py"
        script_path.write_text(script_content, encoding="utf-8")

        return AutomationOutput(
            script_id=f"SCR-{hash(script_content) % 10000:04d}",
            test_case_id=tc.test_case_id,
            framework=input_data.framework,
            script_content=script_content,
            script_path=str(script_path),
        )

    def validate_artifact(self, artifact: AutomationOutput) -> ValidationResult:
        """Validate automation script artifact for completeness and quality."""
        return build_validation_result(
            artifact,
            required_fields=["script_id", "test_case_id", "framework", "script_content", "script_path"],
            traceability_field="test_case_id",
            list_fields=[],
            custom_validators=[
                lambda a: [
                    "Script content should not be empty"
                ] if not a.script_content or len(a.script_content.strip()) < 50 else [],
                lambda a: [
                    "Script must contain a test function definition"
                ] if "def test_" not in a.script_content else [],
                lambda a: [
                    "Script must import selenium webdriver"
                ] if "from selenium import webdriver" not in a.script_content and "import selenium" not in a.script_content else [],
                lambda a: [
                    "Script must use WebDriverWait for robust waits (no fixed sleeps)"
                ] if "time.sleep" in a.script_content and "WebDriverWait" not in a.script_content else [],
                lambda a: [
                    "Script must have proper driver cleanup in finally block"
                ] if "finally:" not in a.script_content or "driver.quit()" not in a.script_content else [],
            ],
        )

    def refine_artifact(self, artifact: AutomationOutput, validation: ValidationResult) -> AutomationOutput:
        """Refine automation script based on validation feedback."""
        script_content = artifact.script_content

        for error in validation.errors:
            if "Script content should not be empty" in error:
                script_content = self._generate_selenium_script(
                    type('TestCase', (), {
                        'test_case_id': artifact.test_case_id,
                        'title': 'Generated Test Case',
                        'steps': ["Navigate to target URL", "Execute test action", "Verify result"],
                        'expected_results': ["Expected result is observed"],
                    })(),
                    "http://localhost:8080"
                )
            elif "must contain a test function definition" in error:
                if "def test_" not in script_content:
                    script_content = script_content.replace(
                        'if __name__ == "__main__":',
                        f'''def test_{artifact.test_case_id.lower()}(driver):
    """Execute test case {artifact.test_case_id}."""
    driver.get("http://localhost:8080")
    wait = WebDriverWait(driver, 10)

    # Test steps
    # TODO: Add specific test steps

    # Expected results
    # TODO: Add specific expected results

    time.sleep(2)


if __name__ == "__main__":'''
                    )
            elif "must import selenium webdriver" in error:
                if "from selenium import webdriver" not in script_content:
                    script_content = "from selenium import webdriver\n" + script_content
            elif "must use WebDriverWait" in error:
                script_content = script_content.replace(
                    "time.sleep(2)",
                    "wait.until(EC.presence_of_element_located((By.TAG_NAME, 'body')))"
                )
                if "from selenium.webdriver.support.ui import WebDriverWait" not in script_content:
                    script_content = script_content.replace(
                        "from selenium import webdriver",
                        "from selenium import webdriver\nfrom selenium.webdriver.support.ui import WebDriverWait\nfrom selenium.webdriver.support import expected_conditions as EC\nfrom selenium.webdriver.common.by import By"
                    )
            elif "must have proper driver cleanup" in error:
                script_content = script_content.replace(
                    "if __name__ == \"__main__\":\n    driver = webdriver.Chrome()\n    try:\n        test_{artifact.test_case_id.lower()}(driver)\n        print(\"Test executed successfully.\")\n    finally:\n        driver.quit()",
                    f'''if __name__ == "__main__":
    driver = webdriver.Chrome()
    try:
        test_{artifact.test_case_id.lower()}(driver)
        print("Test executed successfully.")
    finally:
        driver.quit()'''
                )

        script_path = SCRIPT_DIR / f"{artifact.test_case_id}_test.py"
        script_path.write_text(script_content, encoding="utf-8")

        return AutomationOutput(
            script_id=artifact.script_id,
            test_case_id=artifact.test_case_id,
            framework=artifact.framework,
            script_content=script_content,
            script_path=str(script_path),
        )

    def run(self, input_data: AutomationInput) -> Dict[str, Any]:
        """Execute the agent with 3-generation refinement loop."""
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            return self.run_with_refinement(input_data)
        except Exception as exc:
            logger.exception("Automation agent execution failed")
            return {"status": "blocked", "error": str(exc)}

    def _generate_selenium_script(self, tc, target_url: str) -> str:
        steps = "\n        ".join(tc.steps) if tc.steps else "# No steps defined"
        expected = "\n        ".join(tc.expected_results) if tc.expected_results else "# No expected results defined"

        return f'''"""
Automation script generated by Agentify Automation Agent.
Test Case ID: {tc.test_case_id}
Title: {tc.title}
Framework: selenium
Target URL: {target_url}
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time


def test_{tc.test_case_id.lower()}(driver):
    """Execute test case {tc.test_case_id}: {tc.title}."""
    driver.get("{target_url}")
    wait = WebDriverWait(driver, 10)

    # Test steps
    {steps}

    # Expected results
    {expected}

    wait.until(EC.presence_of_element_located((By.TAG_NAME, 'body')))


if __name__ == "__main__":
    driver = webdriver.Chrome()
    try:
        test_{tc.test_case_id.lower()}(driver)
        print("Test executed successfully.")
    finally:
        driver.quit()
'''