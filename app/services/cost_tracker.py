"""Cost and latency tracking for agent invocations."""

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import List


@dataclass
class InvocationRecord:
    agent: str
    duration_seconds: float
    status: str
    error: str = ""


@dataclass
class CostTracker:
    records: List[InvocationRecord] = field(default_factory=list)

    @contextmanager
    def track(self, agent: str):
        start = time.perf_counter()
        status = "success"
        error = ""
        try:
            yield
        except Exception as exc:
            status = "failed"
            error = str(exc)
            raise
        finally:
            duration = time.perf_counter() - start
            self.records.append(InvocationRecord(agent=agent, duration_seconds=round(duration, 4), status=status, error=error))

    def summary(self) -> dict:
        total = sum(r.duration_seconds for r in self.records)
        by_agent = {}
        for r in self.records:
            by_agent.setdefault(r.agent, {"count": 0, "duration": 0.0})
            by_agent[r.agent]["count"] += 1
            by_agent[r.agent]["duration"] += r.duration_seconds
        return {"total_duration_seconds": round(total, 4), "invocations": len(self.records), "by_agent": by_agent}

    def reset(self):
        self.records.clear()


tracker = CostTracker()
