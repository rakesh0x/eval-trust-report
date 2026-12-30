import random

import pytest
from hud.eval.job import Job

try:  # HUD 0.7
    from hud.types.grade import Grade
    from hud.types.trace import SystemStep, Trace

    NEW = True
except ImportError:  # HUD 0.6
    from hud import Grade
    from hud.types import Step, Trace

    NEW = False

from eval_trust import compare, read, summarize
from eval_trust.outcomes import Rollout, cause_of
from eval_trust.stats import by_task, interval, sign_flip_p


def trace(slug, status, reward, error=None):
    """A real HUD trace, in the shape the installed version uses."""
    if NEW:
        steps = [SystemStep(error=error)] if error else []
        return Trace(slug=slug, status=status, grade=None if reward is None else Grade(reward=reward), steps=steps)
    steps = [Step(source="system", error=error)] if error else []
    grade = Grade.ungraded() if reward is None else Grade(reward=reward)
    late = status == "timeout"
    return Trace(slug=slug, status="error" if late else status, stop_reason="timeout" if late else None, grade=grade, steps=steps)


def test_it_shows_the_crashes_that_hud_averages_in():
    job = Job(name="t", traces=[
        trace("a", "completed", 1.0),
        trace("b", "error", 1.0, "[agent loop] APIError: 403 from gateway"),
        trace("c", "error", 0.0, "[agent loop] context length exceeded"),
    ])
    s = summarize(read(job))
    assert job.reward == pytest.approx(2 / 3) and job.errors == []
    assert s.reported == job.reward
    assert (s.clean, s.outcomes["crashed"], s.lucky) == (1.0, 2, 1)
    assert s.causes == {"service": 1, "context": 1}
    assert s.possible == pytest.approx((1 / 3, 1.0))


def test_a_saved_job_reads_the_same_as_a_live_one():
    job = Job(name="t", traces=[trace("a", "completed", 0.5), trace("b", "error", None, "boom")])
    assert read({"traces": [t.model_dump(mode="json") for t in job.traces]}) == read(job)


def test_a_failed_grade_is_not_a_zero():
    job = Job(name="t", traces=[trace("a", "completed", 1.0), trace("b", "error", None, "grader crashed")])
    for source in (job, {"traces": [t.model_dump(mode="json") for t in job.traces]}):
        s = summarize(read(source))
        assert s.reported == job.reward == 1.0
        assert s.outcomes == {"clean": 1, "ungraded": 1}


def test_a_timeout_is_the_agents_own_result():
    s = summarize(read([trace("a", "timeout", 0.0), trace("b", "completed", 1.0)]))
    assert s.clean == 0.5 and not s.broken


def test_an_unfinished_run_is_refused():
    with pytest.raises(ValueError, match="may not be finished"):
        read([trace("a", None, 1.0)])


def test_an_unrecognised_error_is_not_guessed():
    assert cause_of("ValueError: bad json") == cause_of(None) == "unknown"


def rows(rewards, outcome="clean"):
    return [Rollout(f"t{i}", r, outcome) for i, r in enumerate(rewards)]


def test_the_four_verdicts():
    good = rows([1] * 20)
    crashed = rows([1] * 12) + [Rollout(f"t{i}", 0.0, "crashed") for i in range(12, 20)]
    assert compare(good, crashed).verdict == "crashes"
    assert compare(good, rows([1] * 10 + [0] * 10)).verdict == "real"
    assert compare(good, rows([1] * 18 + [0] * 2)).verdict == "noise"
    # Six real wins cancelled by eight crashes.
    a = rows([0] * 6 + [1] * 14)
    b = rows([1] * 12) + [Rollout(f"t{i}", 0.0, "crashed") for i in range(12, 20)]
    assert compare(a, b).verdict == "hidden"


def test_perfect_scores_still_have_doubt_and_odd_rewards_get_no_interval():
    low, high = interval({f"t{i}": 1.0 for i in range(10)})
    assert 0.6 < low < 0.8 and high == pytest.approx(1.0)
    assert interval({"a": 2.5}) is None


def test_the_interval_holds_the_true_score_when_tasks_are_repeated():
    rng, hits, trials = random.Random(1), 0, 1500
    for _ in range(trials):
        rates = [rng.betavariate(1.4, 0.6) for _ in range(30)]
        tasks = by_task((str(i), float(rng.random() < p)) for i, p in enumerate(rates) for _ in range(4))
        low, high = interval(tasks)
        hits += low <= 0.7 <= high
    assert hits / trials >= 0.95


def test_equal_agents_are_rarely_called_different():
    rng, wrong, trials = random.Random(2), 0, 1500
    for _ in range(trials):
        wrong += sign_flip_p(float(rng.random() < 0.6) - float(rng.random() < 0.6) for _ in range(20)) < 0.05
    assert wrong / trials <= 0.05
