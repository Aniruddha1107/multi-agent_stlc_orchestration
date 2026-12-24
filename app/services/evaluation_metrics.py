"""Metrics service for evaluating Agentify artifact quality."""
import json
from pathlib import Path
from typing import Any, Dict, List

class EvaluationService:
    def __init__(self, ref_data_dir: str = "app/data/reference"):
        self.ref_data_dir = Path(ref_data_dir)

    def load_reference_dataset(self, artifact_type: str) -> List[Dict[str, Any]]:
        path = self.ref_data_dir / f"{artifact_type}s.json"
        if not path.exists():
            return []
        with open(path, "r") as f:
            return json.load(f)

    def evaluate_requirement(self, artifact: Dict[str, Any], reference: Dict[str, Any]) -> Dict[str, float]:
        """Field-based accuracy and completeness check."""
        score = 0.0
        if artifact.get("title") == reference.get("title"):
            score += 0.5
        if artifact.get("description") == reference.get("description"):
            score += 0.5
        return {"score": score}

    def run_evaluation(self, artifact_type: str, artifact: Dict[str, Any], reference_id: str) -> Dict[str, Any]:
        refs = self.load_reference_dataset(artifact_type)
        ref = next((r for r in refs if r.get("id") == reference_id), None)
        if not ref:
            return {"status": "error", "message": "Reference artifact not found"}

        metrics = self.evaluate_requirement(artifact, ref) if artifact_type == "requirement" else {}
        return {"metrics": metrics, "status": "success"}
