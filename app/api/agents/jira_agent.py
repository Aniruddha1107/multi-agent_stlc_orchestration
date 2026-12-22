"""Jira Integration Agent - Independent agent for Jira story retrieval."""

import logging
from typing import Any, Dict, Optional

from app.api.agents.base_agent import BaseAgent
from app.services.jira_service import JiraService
from app.schemas import JiraStoryInput, JiraStoryOutput

logger = logging.getLogger("agentify.jira_agent")


class JiraAgent(BaseAgent):
    """Jira Integration Agent with direct input capability."""

    def __init__(self, jira_service: JiraService = None):
        self.jira_service = jira_service or JiraService()
        self.name = "jira_integration_agent"

    def validate_input(self, input_data: JiraStoryInput) -> Optional[str]:
        if not input_data.issue_key and not input_data.jql:
            return "Either issue_key or jql must be provided."
        return None

    def run(self, input_data: JiraStoryInput) -> Dict[str, Any]:
        """Execute the Jira integration agent independently.

        Accepts direct user input (issue key or JQL) and returns normalized story data.
        """
        validation_error = self.validate_input(input_data)
        if validation_error:
            return {"status": "blocked", "error": validation_error}

        try:
            if input_data.issue_key:
                issue = self.jira_service.get_issue(input_data.issue_key)
            elif input_data.jql:
                issues = self.jira_service.get_project_issues(input_data.jql)
                if not issues:
                    return {"status": "blocked", "error": "No issues found matching JQL."}
                issue = issues[0]

            output = JiraStoryOutput(
                issue_key=getattr(issue, "key", ""),
                summary=getattr(issue.fields, "summary", ""),
                description=getattr(issue.fields, "description", "") or "",
                acceptance_criteria=getattr(issue.fields, "customfield_10000", None) or "",
                project_key=getattr(issue.fields, "project", None) and issue.fields.project.key,
                issue_type=getattr(issue.fields, "issuetype", None) and issue.fields.issuetype.name,
                status=getattr(issue.fields, "status", None) and issue.fields.status.name,
                raw={},
            )
            return {
                "status": "success",
                "agent": self.name,
                "output": output.dict(),
            }
        except Exception as exc:
            logger.exception("Jira agent execution failed")
            return {"status": "blocked", "error": str(exc)}
