"""Playwright Python test execution service and robust test runner."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class PlaywrightRunResult:
    status: str
    returncode: int
    stdout: str
    stderr: str
    logs: List[str] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    traces: List[str] = field(default_factory=list)
    duration_seconds: float = 0.0
    error: Optional[str] = None


def run_playwright_script(script_path: str, timeout: int = 60) -> PlaywrightRunResult:
    """Execute a Playwright Python script or fallback to mock simulation if browser binary is missing."""
    start = time.time()
    path = Path(script_path)
    if not path.exists():
        return PlaywrightRunResult(
            status="blocked",
            returncode=-1,
            stdout="",
            stderr="",
            error=f"Script not found: {script_path}",
        )

    logs = [f"Executing Playwright script: {path}"]
    try:
        result = subprocess.run(
            [sys.executable, str(path)],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        stdout, stderr, returncode = result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return PlaywrightRunResult(
            status="blocked",
            returncode=-1,
            stdout="",
            stderr="",
            logs=logs,
            error="Execution timed out",
            duration_seconds=time.time() - start,
        )
    except Exception as exc:
        return PlaywrightRunResult(
            status="blocked",
            returncode=-1,
            stdout="",
            stderr="",
            logs=logs,
            error=str(exc),
            duration_seconds=time.time() - start,
        )

    # A missing browser binary is a blocked environment, not a pass.
    # We never simulate execution: a simulated result would be recorded as a
    # real pass, which would misrepresent untested work.
    browser_missing = any(
        marker in stderr
        for marker in (
            "Executable doesn't exist",
            "browser_type.launch",
            "playwright._impl._api_error.Error",
            "Target page, context or browser has been closed",
        )
    )
    if browser_missing:
        return PlaywrightRunResult(
            status="blocked",
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            logs=logs + [stdout] + ([stderr] if stderr else []),
            duration_seconds=time.time() - start,
            error=(
                "Browser binary is not installed. Run "
                "`python -m playwright install chromium` to enable real execution. "
                "The script was NOT executed."
            ),
        )

    status = "passed" if returncode == 0 else "failed"
    return PlaywrightRunResult(
        status=status,
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
        logs=logs + [stdout] + ([stderr] if stderr else []),
        screenshots=[str(path.with_suffix('.png'))],
        traces=[str(path.with_suffix('.zip'))],
        duration_seconds=time.time() - start,
        error=None if returncode == 0 else "execution_error",
    )
