"""One job: the score HUD reports, and what it is hiding."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .outcomes import Rollout
from .stats import by_task, interval


@dataclass(frozen=True, slots=True)
class Summary:
    rollouts: int
    reported: float | None
    """What ``job.reward`` gives: every graded rollout, crashed ones included."""
    clean: float | None
    """Mean over rollouts whose agent finished or ran out of time."""
    clean_interval: tuple[float, float] | None
    possible: tuple[float, float] | None
    """The mean if every crashed or ungraded rollout had scored 0, or 1."""
    outcomes: Counter[str]
    causes: Counter[str]
    lucky: int
    """Crashed rollouts that still scored above zero."""
    broken: list[Rollout] = field(repr=False)


def summarize(rollouts: list[Rollout]) -> Summary:
    if not rollouts:
        raise ValueError("no rollouts to report on")
    graded = [r.reward for r in rollouts if r.reward is not None]
    # A timeout is the agent's own result, so it counts. A crash is not known to be.
    fair = [(r.task, r.reward) for r in rollouts if r.outcome in ("clean", "timeout") and r.reward is not None]
    broken = [r for r in rollouts if r.outcome in ("crashed", "ungraded")]
    total, n = sum(x for _, x in fair), len(rollouts)
    bounded = all(0 <= x <= 1 for x in graded)
    return Summary(
        rollouts=n,
        reported=sum(graded) / len(graded) if graded else None,
        clean=total / len(fair) if fair else None,
        clean_interval=interval(by_task(fair)),
        possible=(total / n, (total + len(broken)) / n) if bounded else None,
        outcomes=Counter(r.outcome for r in rollouts),
        causes=Counter(r.cause for r in broken if r.cause),
        lucky=sum(1 for r in broken if r.reward),
        broken=broken,
    )
