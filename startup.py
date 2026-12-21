#!/usr/bin/env python
"""Agentify startup procedure.

Usage:
    pip install -r requirements.txt
    cp .env.example .env   # then edit .env with your values
    alembic upgrade head   # create DB schema (once PostgreSQL is running)
    uvicorn app.main:app --reload   # start FastAPI backend
    streamlit run frontend/app.py   # start Streamlit frontend
"""

import subprocess
import sys
from pathlib import Path


def main() -> None:
    print("=== Agentify Startup ===")
    print("1. Copy .env.example to .env and fill in your values.")
    print("2. Start PostgreSQL and run: alembic upgrade head")
    print("3. Start backend: uvicorn app.main:app --reload")
    print("4. Start frontend: streamlit run frontend/app.py")


if __name__ == "__main__":
    main()
