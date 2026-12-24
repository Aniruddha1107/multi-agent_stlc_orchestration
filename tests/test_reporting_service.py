import pytest
from app.services.reporting_service import ReportingService
from app.database import SessionLocal
from app.models.models import Execution, Artifact
import uuid

def test_reporting_service_gather_data():
    db = SessionLocal()
    try:
        # Create dummy data
        art_id = str(uuid.uuid4())
        art = Artifact(id=art_id, type="script", data={"title": "Test Script"})
        db.add(art)

        exe_id = str(uuid.uuid4())
        exe = Execution(id=exe_id, artifact_id=art_id, status="passed", duration_seconds=10)
        db.add(exe)
        db.commit()

        service = ReportingService(db)
        data = service.gather_report_data([exe_id])

        assert len(data['executions']) == 1
        assert data['executions'][0]['execution_id'] == exe_id
        assert data['summary']['passed'] == 1
    finally:
        db.close()
