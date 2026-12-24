---
name: evaluation-benchmarking
description: Evaluation & Benchmarking Metrics implementation (CLAUDE.md §12 #7)
metadata:
  type: project
---

Implemented Evaluation & Benchmarking Metrics as a secondary capability:
- `app/services/evaluation_metrics.py`: ReferenceDataset service with deterministic, non-LLM-based measurable metrics (field accuracy, completeness, traceability preservation, exact match, pass/fail rate, duration).
- Reviewed reference datasets stored as JSON under `app/data/reference/` (requirement, scenario, test_case, automation).
- API endpoints: POST /evaluation/run, GET /evaluation/results/{id}, GET /evaluation/datasets.
- Tests in `tests/test_evaluation_metrics.py`.
- CI workflow updated to `--ignore=artifacts` (avoids collecting non-test script).
- No Node.js; no model self-evaluation alone (deterministic comparison vs reviewed reference data).
- Related: [[cost-tracking]], [[refinement-loop]], [[hitl-states]].
