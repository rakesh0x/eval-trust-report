"""Sort each rollout by how it ended, not only by its reward."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

Outcome = Literal["clean", "crashed", "timeout", "ungraded"]
Cause = Literal["service", "context", "unknown"]

_CONTEXT = re.compile(r"context.{0,20}(length|window|overflow|limit)|too many tokens|prompt is too long", re.I)
_SERVICE = re.compile(
    r"\b(401|403|408|429|5\d\d)\b|rate.?limit|overloaded|gateway|connection|connect(ion)?error|unavailable|dns|ssl", re.I
)


@dataclass(frozen=True, slots=True)
class Rollout:
    task: str
    reward: float | None
    outcome: Outcome
    error: str | None = None
    cause: Cause | None = None


def _get(item: Any, name: str) -> Any:
    return item.get(name) if isinstance(item, dict) else getattr(item, name, None)


def _reward(trace: Any) -> float | None:
    grade = _get(trace, "grade")
    # HUD 0.6 marks a failed grade with a flag (and a 0.0 reward); 0.7 has no grade at all.
    if grade is None or _get(grade, "is_error") or _get(grade, "isError"):
        return None
    # HUD writes the reward as "score" when it saves a trace.
    value = _get(grade, "reward")
    value = _get(grade, "score") if value is None else value
    return None if value is None else float(value)


def cause_of(error: str | None) -> Cause:
    if error and _CONTEXT.search(error):
        return "context"
    if error and _SERVICE.search(error):
        return "service"
    return "unknown"


def read(job: Any) -> list[Rollout]:
    """Accepts a HUD ``Job``, a saved job, or a list of either kind of trace."""
    traces = job if isinstance(job, list) else _get(job, "traces")
    if traces is None:
        raise ValueError("expected a HUD job or a list of traces")
    out = []
    for index, trace in enumerate(traces):
        status, reward = _get(trace, "status"), _reward(trace)
        errors = [e for step in (_get(trace, "steps") or []) if (e := _get(step, "error"))]
        error = errors[-1] if errors else None
        outcome: Outcome
        if reward is None:
            outcome = "ungraded"
        elif status == "timeout" or (status == "error" and _get(trace, "stop_reason") == "timeout"):
            outcome = "timeout"
        elif status in ("error", "cancelled"):
            outcome = "crashed"
        elif status == "completed":
            outcome = "clean"
        else:
            raise ValueError(f"trace {index} has status {status!r}; the run may not be finished")
        cause = cause_of(error) if outcome in ("crashed", "ungraded") else None
        out.append(Rollout(_get(trace, "slug") or f"task-{index}", reward, outcome, error, cause))
    return out
