"""Jira service for interacting with the Jira API."""

import logging
from jira import JIRA

from app.config import settings
from app.logging import logger

class JiraService:
    def __init__(self):
        self.jira = JIRA(
            server=settings.jira_base_url,
            basic_auth=(settings.jira_email, settings.jira_api_token)
        )

    def get_issue(self, issue_key: str):
        try:
            issue = self.jira.issue(issue_key)
            return issue
        except Exception as e:
            logger.error(f"Error fetching issue {issue_key}: {e}", extra={"run_id": "jira-service"})
            raise

    def get_project_issues(self, jql: str):
        try:
            issues = self.jira.search_issues(jql)
            return issues
        except Exception as e:
            logger.error(f"Error fetching issues with JQL {jql}: {e}", extra={"run_id": "jira-service"})
            raise
