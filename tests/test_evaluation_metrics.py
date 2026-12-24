"""Tests for Evaluation & Benchmarking Metrics."""
import pytest
from app.services.evaluation_metrics import EvaluationService

def test_evaluation_service_load_reference():
    service = EvaluationService()
    refs = service.load_reference_dataset("requirement")
    assert len(refs) > 0
    assert refs[0]["id"] == "REQ-REF-001"

def test_evaluation_service_run_eval():
    service = EvaluationService()
    artifact = {
        "title": "Search Flight",
        "description": "User shall search for flights by origin, destination, and date."
    }
    result = service.run_evaluation("requirement", artifact, "REQ-REF-001")
    assert result["status"] == "success"
    assert result["metrics"]["score"] == 1.0
