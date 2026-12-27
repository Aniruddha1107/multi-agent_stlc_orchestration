"""Quarantine script artifact stubs into artifact_quarantine table.

This script:
1. Creates the artifact_quarantine table if it doesn't exist
2. Identifies title-only stubs ({'title': 'Test Script'}) and SCRIPT-123 stubs
3. Moves them to the quarantine table, preserving their UUIDs and execution references
4. Leaves the real script LOCAL01-SCR-0025 and all execution records untouched
"""

import sqlite3
import json
import sys

DB_PATH = "agentify.db"


def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Create artifact_quarantine table if not exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS artifact_quarantine (
            id VARCHAR(36) PRIMARY KEY,
            original_artifact_id VARCHAR(36) NOT NULL,
            original_readable_id VARCHAR(40) NOT NULL,
            quarantine_reason VARCHAR(200) NOT NULL,
            quarantined_at DATETIME NOT NULL,
            quarantined_by VARCHAR(100),
            restore_count INTEGER DEFAULT 0,
            data_snapshot JSON
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_quarantine_original_artifact_id "
        "ON artifact_quarantine(original_artifact_id)"
    )
    conn.commit()

    # List all script artifacts to quarantine
    cursor.execute(
        "SELECT id, readable_id, data FROM artifacts WHERE type='script' ORDER BY readable_id"
    )
    rows = cursor.fetchall()
    print(f"Total script artifacts: {len(rows)}")

    # Identify which to quarantine
    title_stub_count = 0
    script123_count = 0
    kept_ids = []

    for row in rows:
        row_id, readable_id, data = row
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except Exception:
                pass

        is_title_stub = False
        is_script123_stub = False

        if isinstance(data, dict):
            # Title-only stub: exactly {"title": "Test Script"} with no other fields
            if data.get("title") == "Test Script" and len(data) == 1:
                is_title_stub = True
            # SCRIPT-123 stub: script_id=SCRIPT-123 with content=print('hi')
            if (
                data.get("script_id") == "SCRIPT-123"
                and data.get("content") == "print('hi')"
            ):
                is_script123_stub = True

        if is_title_stub:
            title_stub_count += 1
            # Quarantine: move to artifact_quarantine, remove from artifacts
            cursor.execute(
                """INSERT INTO artifact_quarantine
                   (id, original_artifact_id, original_readable_id,
                    quarantine_reason, quarantined_at, quarantined_by,
                    data_snapshot)
                   VALUES
                   (:id, :original_artifact_id, :original_readable_id,
                    :quarantine_reason, :quarantined_at, :quarantined_by,
                    :data_snapshot)""",
                {
                    "id": row_id,
                    "original_artifact_id": row_id,
                    "original_readable_id": readable_id or "",
                    "quarantine_reason": "Title-only script stub: {'title': 'Test Script'}",
                    "quarantined_at": "2026-12-27T00:00:00+00:00",
                    "quarantined_by": "system",
                    "data_snapshot": json.dumps(data) if isinstance(data, dict) else data,
                },
            )
            # Delete from artifacts
            cursor.execute("DELETE FROM artifacts WHERE id = :id", {"id": row_id})
            print(f"  Quarantined title stub: id={row_id[:8]}... readable_id={readable_id}")

        elif is_script123_stub:
            script123_count += 1
            # Quarantine
            cursor.execute(
                """INSERT INTO artifact_quarantine
                   (id, original_artifact_id, original_readable_id,
                    quarantine_reason, quarantined_at, quarantined_by,
                    data_snapshot)
                   VALUES
                   (:id, :original_artifact_id, :original_readable_id,
                    :quarantine_reason, :quarantined_at, :quarantined_by,
                    :data_snapshot)""",
                {
                    "id": row_id,
                    "original_artifact_id": row_id,
                    "original_readable_id": readable_id or "",
                    "quarantine_reason": "SCRIPT-123 placeholder stub: {'script_id': 'SCRIPT-123', 'content': \"print('hi')\"}",
                    "quarantined_at": "2026-12-27T00:00:00+00:00",
                    "quarantined_by": "system",
                    "data_snapshot": json.dumps(data) if isinstance(data, dict) else data,
                },
            )
            # Delete from artifacts
            cursor.execute("DELETE FROM artifacts WHERE id = :id", {"id": row_id})
            print(f"  Quarantined SCRIPT-123 stub: id={row_id[:8]}... readable_id={readable_id}")

        else:
            # Keep this artifact (the real LOCAL01-SCR-0025 and any others with real content)
            kept_ids.append(row_id)
            print(f"  Kept: id={row_id[:8]}... readable_id={readable_id}")

    conn.commit()

    # Verify
    cursor.execute("SELECT COUNT(*) FROM artifacts WHERE type='script'")
    remaining_scripts = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM artifact_quarantine")
    quarantined_count = cursor.fetchone()[0]

    print(f"\n=== RESULTS ===")
    print(f"Script artifacts remaining in artifacts: {remaining_scripts}")
    print(f"Quarantined artifacts: {quarantined_count}")
    print(f"  - Title stubs quarantined: {title_stub_count}")
    print(f"  - SCRIPT-123 stubs quarantined: {script123_count}")
    print(f"  - Kept (real scripts): {len(kept_ids)}")

    # Verify the real script is still there
    cursor.execute(
        "SELECT readable_id, data FROM artifacts WHERE readable_id='LOCAL01-SCR-0025'"
    )
    real = cursor.fetchone()
    if real:
        print(f"\nReal script LOCAL01-SCR-0025 preserved: readable_id={real[0]}")
        data = real[1]
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except Exception:
                pass
        print(f"  Data preview: {str(data)[:80]}")
    else:
        print("\nWARNING: REAL SCRIPT LOCAL01-SCR-0025 WAS NOT FOUND!")

    # Verify no title-only stubs remain in artifacts
    cursor.execute(
        "SELECT COUNT(*) FROM artifacts WHERE type='script' AND "
        "data LIKE '%Test Script%'"
    )
    remaining_stubs = cursor.fetchone()[0]
    print(f"Title-only stubs remaining in artifacts: {remaining_stubs}")

    conn.close()
    print("\nDone.")


if __name__ == "__main__":
    main()