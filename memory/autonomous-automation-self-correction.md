---
name: autonomous-automation-self-correction
description: Implement autonomous script validation and correction loop
metadata:
  type: project
---

# Autonomous Automation Self-Correction

The project must implement a multi-agent self-correction loop for automation scripts.
This requires:
1.  **Validator**: A quality-check service (within `AutomationAgent`) that inspects scripts for requirement coverage, functional correctness (assertions, waits), and locator validity.
2.  **Loop**: A 3-iteration generation-validation-refinement loop.
3.  **Traceability**: Extending schemas to store requirements-to-assertions mapping.
4.  **Diagnostics**: Execution Agent returning failure types (e.g., "locator_not_found", "assertion_error").
5.  **Regeneration**: Automation Agent using these diagnostics to propose targeted fixes.

**Why:** To reduce manual intervention in automation failures and improve script reliability.
**How to apply:**
1.  Extend `AutomationAgent.validate_artifact` with the new quality checks.
2.  Add error-handling logic to `ExecutionAgent` to classify failures.
3.  Implement `refine_artifact` logic that processes failure diagnostics.
4.  Ensure adherence to the 3-attempt limit.

Related: [[automation-agent]], [[execution-agent]], [[refinement-loop]]
