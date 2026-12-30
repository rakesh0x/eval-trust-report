"""Small, dependency-free statistics that count tasks, not rollouts."""

from __future__ import annotations

import itertools
import math
import random
from collections import defaultdict
from collections.abc import Iterable, Mapping

Z95 = 1.959964


def by_task(pairs: Iterable[tuple[str, float]]) -> dict[str, float]:
    """Mean reward per task. Repeats of one task are not independent evidence."""
    groups: dict[str, list[float]] = defaultdict(list)
    for task, reward in pairs:
        groups[task].append(reward)
    return {task: sum(values) / len(values) for task, values in groups.items()}


def interval(tasks: Mapping[str, float]) -> tuple[float, float] | None:
    """95% Wilson interval with one vote per task. It is wide on purpose when rewards are partial.

    None when there are no tasks or a reward falls outside 0..1, where the formula does not hold.
    """
    n = len(tasks)
    if not n or any(not 0 <= v <= 1 for v in tasks.values()):
        return None
    p = sum(tasks.values()) / n
    centre = (p + Z95**2 / (2 * n)) / (1 + Z95**2 / n)
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n * n)) / (1 + Z95**2 / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def sign_flip_p(differences: Iterable[float], *, draws: int = 20_000, seed: int = 0) -> float:
    """Paired test: if the two runs were equal, each task's difference could have had either sign."""
    values = [d for d in differences if abs(d) > 1e-12]
    if not values:
        return 1.0
    target = abs(sum(values)) - 1e-9
    if len(values) <= 14:
        signs = itertools.product((1, -1), repeat=len(values))
        hits = sum(abs(sum(s * v for s, v in zip(row, values, strict=True))) >= target for row in signs)
        return hits / 2 ** len(values)
    rng = random.Random(seed)
    hits = sum(abs(sum(v if rng.random() < 0.5 else -v for v in values)) >= target for _ in range(draws))
    return (hits + 1) / (draws + 1)
