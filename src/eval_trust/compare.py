"""Two jobs on the same tasks: is the gap real, noise, or broken runs?"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .outcomes import Rollout
from .stats import by_task, sign_flip_p

Verdict = Literal["real", "crashes", "hidden", "noise"]


@dataclass(frozen=True, slots=True)
class Gap:
    tasks: int
    difference: float
    p: float

    @property
    def clear(self) -> bool:
        return self.p < 0.05


@dataclass(frozen=True, slots=True)
class Comparison:
    reported: Gap
    clean: Gap | None
    verdict: Verdict

    @property
    def sentence(self) -> str:
        return {
            "real": "The gap is still there without the crashed runs.",
            "crashes": "The gap comes from crashed runs. The runs that finished show no clear difference.",
            "hidden": "Crashed runs were hiding a gap.",
            "noise": "No clear difference. The gap could be chance.",
        }[self.verdict]


def _gap(a: dict[str, float], b: dict[str, float]) -> Gap | None:
    shared = sorted(a.keys() & b.keys())
    if not shared:
        return None
    differences = [b[t] - a[t] for t in shared]
    return Gap(len(shared), sum(differences) / len(shared), sign_flip_p(differences))


def compare(a: list[Rollout], b: list[Rollout]) -> Comparison:
    def means(rows: list[Rollout], outcomes: tuple[str, ...]) -> dict[str, float]:
        return by_task((r.task, r.reward) for r in rows if r.reward is not None and r.outcome in outcomes)

    everything, fair = ("clean", "timeout", "crashed"), ("clean", "timeout")
    reported = _gap(means(a, everything), means(b, everything))
    if reported is None:
        raise ValueError("the two jobs share no graded task")
    clean = _gap(means(a, fair), means(b, fair))
    clean_is_clear = clean is not None and clean.clear
    verdict: Verdict
    if clean_is_clear:
        same_way = reported.clear and reported.difference * clean.difference > 0
        verdict = "real" if same_way else "hidden"
    else:
        verdict = "crashes" if reported.clear else "noise"
    return Comparison(reported, clean, verdict)
