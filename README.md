# Agentify — Multi-Agent STLC Test Automation Framework

Python-first, human-in-the-loop, multi-agent SDLC and test-automation framework.

## Stack

- Frontend: Streamlit
- Backend/API: FastAPI
- Agents: Python modules, LangChain where useful
- Orchestration: LangGraph (optional)
- Jira: Jira MCP and/or Jira REST API
- Schemas: Pydantic
- Browser demonstration: Selenium WebDriver
- Database: PostgreSQL
- Reports: JSON, Markdown, HTML, PDF (ReportLab)

## Getting Started

```bash
# 1. Create and activate virtual environment
py -3.11 -m venv .venv
.venv\Scripts\activate

# 2. Install requirements
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your Jira, database, and LLM values

# 4. Run database migrations (requires PostgreSQL)
alembic upgrade head

# 5. Start backend
uvicorn app.main:app --reload

# 6. Start frontend (in another terminal)
streamlit run frontend/app.py
```

## Project Structure

- `app/` — FastAPI backend (config, logging, database, schemas, agents, services, API)
- `frontend/` — Streamlit UI
- `alembic/` — Database migrations
- `docs/` — Architecture and design documents
- `tests/` — pytest test suite

## Technology Constraints

No Node.js, npm, npx, React, Vite, or TypeScript is used anywhere in this project.
