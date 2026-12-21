# FastAPI Backend
- Health check at `/health`
- Agent API routes under `app/api/`
- Shared Pydantic schemas in `app/schemas.py`

# Streamlit Frontend
- Located in `frontend/`
- Interacts with FastAPI backend via HTTP

# Database
- PostgreSQL via SQLAlchemy + Alembic migrations
- SQLite can be substituted for local testing

# Logging
- Structured logging with run/correlation IDs
- Console + file output under `logs/`
