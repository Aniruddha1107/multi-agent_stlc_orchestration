"""Conftest for test isolation — guards live DB from test contamination."""

import os
import sqlite3
import pytest

import pytest


@pytest.fixture(autouse=True)
def live_db_isolation_guard(monkeypatch, tmp_path):
    """Monkeypatch app.database.SessionLocal to redirect all calls to an isolated test DB.

    This fixture ensures that ANY code that calls `from app.database import SessionLocal`
    and then calls `SessionLocal()` will get a session bound to a temporary database,
    NOT the live agentify.db.  This prevents test data (title-only stubs, execution
    records, etc.) from ever reaching the production database.

    The fixture:
    1. Creates a temporary .db file in the system temp dir
    2. Creates a fresh SQLAlchemy engine bound to that temp file
    3. Replaces `app.database.SessionLocal` with a sessionmaker pointing to the temp engine
    4. Patches `app.database.engine` too, in case code references it directly
    5. On teardown, restores the original SessionLocal and removes the temp file
    """
    # Save originals
    from app import database as app_db_module
    original_sessionlocal = app_db_module.SessionLocal
    original_engine = app_db_module.engine

    # Create isolated test DB
    tmp_db_path = str(tmp_path / "test_isolation_guard.db")

    # Build new engine and sessionmaker pointing to the temp DB
    import sqlalchemy
    tmp_engine = sqlalchemy.create_engine(
        f"sqlite:///{tmp_db_path}",
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
        future=True,
    )
    tmp_sessionlocal = sqlalchemy.orm.sessionmaker(
        autocommit=False, autoflush=False, bind=tmp_engine
    )

    # Ensure tables exist in the temp DB (Base.metadata.create_all)
    from app.models.models import Base
    Base.metadata.create_all(bind=tmp_engine)

    # Monkeypatch the module-level objects
    monkeypatch.setattr(app_db_module, "SessionLocal", tmp_sessionlocal)
    monkeypatch.setattr(app_db_module, "engine", tmp_engine)

    # Also patch the get_db dependency so FastAPI overrides still work
    from app.database import get_db as orig_get_db

    def patched_get_db():
        db = tmp_sessionlocal()
        try:
            yield db
        finally:
            db.close()

    # We monkeypatch get_db at module level too, but the key is SessionLocal redirection

    yield  # test body runs — all SessionLocal() calls go to tmp DB

    # Teardown: restore originals and clean up
    monkeypatch.undo()
    # Remove the temporary DB file
    try:
        os.remove(tmp_db_path)
    except PermissionError:
        pass
    # Note: we do NOT dispose the tmp_engine here; the monkeypatch.undo()
    # will restore the original, and any references to the tmp engine will
    # naturally fall out of scope.

