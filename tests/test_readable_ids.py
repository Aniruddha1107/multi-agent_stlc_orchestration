"""Tests for readable ID architecture and execution rerun with parent references.

Each test uses its own SQLite database file so tests do not disturb the app DB
and do not contend on file locks.
"""

import os
import sys
import threading
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.services.id_generator import next_readable_id, entity_suffix_for_artifact_type
from app.models.models import IdSequence, Artifact, Execution, Base


def _make_db_path():
    fd, path = tempfile.mkstemp(suffix=".db", prefix="test_readable_")
    os.close(fd)
    os.remove(path)
    return path


def _clean_db(path):
    try:
        os.remove(path)
    except PermissionError:
        pass


def _engine(path):
    eng = create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
        future=True,
    )
    Base.metadata.create_all(eng)
    return eng


def _session(eng):
    return sessionmaker(autocommit=False, autoflush=False, bind=eng)()


def _make_output(status="success", project_key=None):
    return {
        "status": status,
        "agent": "test_agent",
        "output": {
            "execution_id": "EXEC-0001",
            "content": "sample script content",
            "script_content": "print('hello')",
            **({"project_key": project_key} if project_key else {}),
        },
    }


def test_sequential_allocation_unique_values():
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        first = next_readable_id(db, "JIRA", "requirement")
        second = next_readable_id(db, "JIRA", "requirement")
        assert first != second, "sequential allocation must differ"
        assert first == "JIRA-REQ-0001", f"expected JIRA-REQ-0001 got {first}"
        assert second == "JIRA-REQ-0002", f"expected JIRA-REQ-0002 got {second}"
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


def test_separate_counters_per_entity():
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        req1 = next_readable_id(db, "JIRA", "requirement")
        scn1 = next_readable_id(db, "JIRA", "scenario")
        req2 = next_readable_id(db, "JIRA", "requirement")
        assert req1 == "JIRA-REQ-0001", req1
        assert scn1 == "JIRA-TS-0001", scn1
        assert req2 == "JIRA-REQ-0002", req2
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


def test_jira_vs_non_jira_fallback():
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        jira_id = next_readable_id(db, "PROJ", "requirement")
        local_id = next_readable_id(db, None, "requirement")
        empty_id = next_readable_id(db, "", "requirement")
        assert jira_id == "PROJ-REQ-0001", jira_id
        assert local_id == "LOCAL01-REQ-0001", local_id
        assert empty_id == "LOCAL01-REQ-0002", empty_id
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


def test_uniqueness_across_projects():
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        a = next_readable_id(db, "PROJ1", "requirement")
        b = next_readable_id(db, "PROJ2", "requirement")
        assert a == "PROJ1-REQ-0001", a
        assert b == "PROJ2-REQ-0001", b
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


def test_entity_suffix_mapping():
    assert entity_suffix_for_artifact_type("requirement") == "REQ"
    assert entity_suffix_for_artifact_type("scenario") == "TS"
    assert entity_suffix_for_artifact_type("test_case") == "TC"
    assert entity_suffix_for_artifact_type("script") == "SCR"
    assert entity_suffix_for_artifact_type("report") == "REP"
    assert entity_suffix_for_artifact_type("unknown_type") == "AGT"


def test_readable_id_persisted_in_artifact_data():
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        from app.services.artifact_persistence import persist_agent_artifact

        output = _make_output(project_key="JIRA")
        output["agent"] = "requirement_analysis_agent"
        output["output"]["content"] = "sample requirement"
        artifact_id = persist_agent_artifact("requirement", output, db=db)
        assert artifact_id is not None
        artifact = db.query(Artifact).filter(Artifact.id == artifact_id).one()
        assert artifact.readable_id is not None
        assert artifact.readable_id.startswith("JIRA-REQ-")
        assert artifact.data.get("readable_id") == artifact.readable_id
        all_readable = [r[0] for r in db.query(Artifact.readable_id).all() if r[0]]
        assert len(all_readable) == len(set(all_readable))
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


def test_agent_generated_id_preserved():
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        from app.services.artifact_persistence import persist_agent_artifact

        output = {
            "status": "success",
            "agent": "automation_agent",
            "output": {
                "script_id": "SCRIPT-123",
                "script_content": "from selenium import webdriver\n"
                "driver = webdriver.Chrome()\n"
                "driver.get('https://example.com/login')\n"
                "assert 'Login' in driver.title\n"
                "driver.quit()",
                "project_key": "JIRA",
            },
        }
        artifact_id = persist_agent_artifact("automation", output, db=db)
        assert artifact_id is not None
        artifact = db.query(Artifact).filter(Artifact.id == artifact_id).one()
        assert artifact.data.get("agent_generated_id") == "SCRIPT-123"
        assert artifact.readable_id.startswith("JIRA-SCR-")
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


def test_concurrent_allocation_no_duplicates():
    path = _make_db_path()
    eng = _engine(path)
    results = []
    errors = []

    def worker(_worker_id):
        try:
            db = _session(eng)
            for _ in range(20):
                rid = next_readable_id(db, "CONC", "requirement")
                results.append(rid)
            db.close()
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"errors during concurrent allocation: {errors}"
    assert len(results) == 100, f"expected 100 allocations got {len(results)}"
    assert len(set(results)) == len(results), "duplicate readable IDs under concurrency"
    eng.dispose()
    _clean_db(path)


def test_rerun_readable_id_parent_reference():
    """Rerun path allocates new execution readable_id with parent_execution_id set."""
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        parent = Execution(
            artifact_id="ART-1",
            artifact_version=1,
            status="failed",
            duration_seconds=5,
            logs="log",
            evidence_path="evidence.txt",
            script_content="print('x')",
            readable_id=None,
        )
        db.add(parent)
        db.commit()
        db.refresh(parent)

        new_readable = next_readable_id(db, None, "execution")
        child = Execution(
            artifact_id="ART-1",
            artifact_version=1,
            parent_execution_id=parent.id,
            status="passed",
            duration_seconds=6,
            logs="log2",
            evidence_path="evidence2.txt",
            script_content="print('x')",
            readable_id=new_readable,
        )
        db.add(child)
        db.commit()
        db.refresh(child)

        assert new_readable.startswith("LOCAL01-EXE-")
        assert child.parent_execution_id == parent.id
        assert child.readable_id != parent.readable_id
        # Re-read from DB to confirm parent reference is persisted
        db.refresh(child)
        fetched = db.query(Execution).filter(Execution.id == child.id).one()
        assert fetched.parent_execution_id == parent.id
        assert fetched.readable_id == new_readable
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


def test_max_value_backfill_safety():
    """Backfill uses id_sequences counter, never MAX(id)+1."""
    path = _make_db_path()
    eng = _engine(path)
    db = _session(eng)
    try:
        row = IdSequence(prefix="LOCAL01-REQ", current_value=0)
        db.add(row)
        db.commit()
        first = next_readable_id(db, None, "requirement")
        assert first == "LOCAL01-REQ-0001", first
        second = next_readable_id(db, None, "requirement")
        assert second == "LOCAL01-REQ-0002", second
    finally:
        db.close()
        eng.dispose()
        _clean_db(path)


if __name__ == "__main__":
    test_sequential_allocation_unique_values()
    test_separate_counters_per_entity()
    test_jira_vs_non_jira_fallback()
    test_uniqueness_across_projects()
    test_entity_suffix_mapping()
    test_readable_id_persisted_in_artifact_data()
    test_agent_generated_id_preserved()
    test_concurrent_allocation_no_duplicates()
    test_rerun_readable_id_parent_reference()
    test_max_value_backfill_safety()
    print("All readable ID tests passed.")


def test_migration_backfill_assigns_ids_and_counters(tmp_path):
    """Alembic migration backfills readable IDs for legacy rows.

    Seeds a pre-migration-shaped DB at revision 73c7ce4da413, inserts rows,
    upgrades to head, and verifies every row received a unique, type-appropriate
    readable ID and that id_sequences counters match the allocation order.
    """
    import json
    import shutil
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    from argparse import Namespace

    root = Path(__file__).resolve().parent.parent
    ini = root / "alembic.ini"
    db_path = tmp_path / "backfill.db"
    cfg = Config(str(ini))
    # env.py honours the -x url argument, which keeps the test's temporary DB
    # isolated from the application settings (DATABASE_URL / agentify.db).
    # Passed via cmd_opts.x so context.get_x_argument() picks it up.
    cfg.cmd_opts = Namespace(x=["url=sqlite:///" + str(db_path).replace("\\", "/")])

    # 1. Reach the previous revision (pre-readable-ID schema).
    command.upgrade(cfg, "73c7ce4da413")

    # 2. Insert legacy rows directly, with NULL readable_id and no counters.
    now = "2026-12-20 10:00:00"
    import sqlite3

    con = sqlite3.connect(str(db_path))
    try:
        cur = con.cursor()
        legacy = [
            ("11111111-1111-1111-1111-111111111111", "requirement"),
            ("22222222-2222-2222-2222-222222222222", "script"),
            ("33333333-3333-3333-3333-333333333333", "report"),
        ]
        for aid, atype in legacy:
            cur.execute(
                "INSERT INTO artifacts (id,type,version,status,created_at,data) VALUES (?,?,1,'draft',?,?)",
                (aid, atype, now, json.dumps({})),
            )
        cur.execute(
            "INSERT INTO executions (id,artifact_id,status,duration_seconds,logs,evidence_path,created_at) VALUES (?,?, 'passed',12,'', '/tmp/e1.txt',?)",
            ("44444444-4444-4444-4444-444444444444", "11111111-1111-1111-1111-111111111111", now),
        )
        con.commit()
    finally:
        con.close()

    # 3. Upgrade to head and assert the backfilled results.
    # env.py reads context.get_x_argument() first (set via cfg.cmd_opts.x above),
    # falling back to settings.database_url, so our temporary DB is used.
    command.upgrade(cfg, "head")

    con = sqlite3.connect(str(db_path))
    try:
        cur = con.cursor()
        rows = dict(cur.execute("SELECT id, readable_id FROM artifacts").fetchall())
        execution_rows = dict(cur.execute("SELECT id, readable_id FROM executions").fetchall())

        assert rows["11111111-1111-1111-1111-111111111111"] == "LOCAL01-REQ-0001"
        assert rows["22222222-2222-2222-2222-222222222222"] == "LOCAL01-SCR-0001"
        assert rows["33333333-3333-3333-3333-333333333333"] == "LOCAL01-REP-0001"
        assert execution_rows["44444444-4444-4444-4444-444444444444"] == "LOCAL01-EXE-0001"
        assert len(rows) == 3 and len(execution_rows) == 1

        # Counters reflect allocation, and no null readable IDs remain.
        seqs = dict(cur.execute("SELECT prefix, current_value FROM id_sequences").fetchall())
        assert seqs == {"LOCAL01-REQ": 1, "LOCAL01-SCR": 1, "LOCAL01-REP": 1, "LOCAL01-EXE": 1}

        assert cur.execute(
            "SELECT COUNT(*) FROM artifacts WHERE readable_id IS NULL"
        ).fetchone()[0] == 0
        assert cur.execute(
            "SELECT COUNT(*) FROM executions WHERE readable_id IS NULL"
        ).fetchone()[0] == 0

        # Uniqueness enforced by the schema (unique index).
        dups = cur.execute(
            "SELECT readable_id, COUNT(*) FROM artifacts GROUP BY readable_id HAVING COUNT(*) > 1"
        ).fetchall()
        assert dups == []
    finally:
        con.close()

    # 4. Post-migration inserts must continue after the backfilled counters
    # (no MAX(id)+1): allocate and verify it is EXE-0002, not a collision.
    from app.services.id_generator import next_readable_id
    from app.models.models import Base as AppBase

    eng = create_engine(f"sqlite:///{db_path}", future=True)
    AppBase.metadata.create_all(eng)  # no-op if tables already exist
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    try:
        with Session() as db:
            next_id = next_readable_id(db, None, "execution")
            assert next_id == "LOCAL01-EXE-0002", next_id
    finally:
        eng.dispose()
