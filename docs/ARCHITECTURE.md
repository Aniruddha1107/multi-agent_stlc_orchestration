# ARCHITECTURE

Agentify is a Python-first, modular multi-agent SDLC and test-automation framework.

## Architecture Principles
- **Modular Monolith:** Components are organized as independent Python modules, supporting both independent agent execution and optional end-to-end orchestration via LangGraph.
- **Frontend:** Python Streamlit.
- **Backend:** Python FastAPI.
- **Data Persistence:** PostgreSQL.
- **Independent Agents:** Specialist agents (Jira, Requirements, Scenarios, Test Cases, Automation, Execution, Reporting) communicate via defined Pydantic schemas.
- **Human-in-the-loop:** Mandatory approval checkpoints before critical downstream steps.
- **Automation:** Selenium WebDriver for browser interaction.
