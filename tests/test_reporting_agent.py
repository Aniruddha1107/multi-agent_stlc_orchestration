import pytest
from app.api.agents.reporting_agent import ReportingAgent
from app.schemas import ReportInput

def test_reporting_agent_generates_markdown():
    agent = ReportingAgent()
    input_data = ReportInput(execution_ids=[], format="markdown")
    result = agent.run(input_data)
    assert result['status'] == 'success'
    assert 'markdown' in result['output']['file_path']
