"""Runs one scripted agent twice through HUD's real SDK. The second run hits gateway errors.

No model and no API key. The agent, the tasks and its wrong answers are identical in both runs.
"""

import asyncio
import json
import logging
import os
from pathlib import Path

os.environ["HUD_TELEMETRY_ENABLED"] = "false"

from hud import Environment, Run, Taskset  # noqa: E402
from hud.eval.job import Job  # noqa: E402

try:  # HUD 0.7
    from hud import Agent
    from hud.runtimes import LocalRuntime
except ImportError:  # HUD 0.6
    from hud.agents.base import Agent
    from hud.runtime import LocalRuntime

from eval_trust import compare, read, summarize  # noqa: E402
from eval_trust.html import page  # noqa: E402

HERE = Path(__file__).parent
TASKS = 40
WRONG = {4, 11, 18, 25, 32, 39}
OUTAGE = {2, 6, 9, 13, 17, 21, 26, 30, 35, 37}
LATE = {9, 26}  # Answered first, then crashed, so HUD still gives them full marks.

env = Environment("sums")


@env.template()
async def add(a: int, b: int):
    answer = yield f"{a}+{b}"
    yield 1.0 if answer == str(a + b) else 0.0


def asked(run: Run) -> str:
    """The task's prompt, from the first user step."""
    return next(step for step in run.trace.steps if step.source == "user").messages[0].content.text


class Adder(Agent):
    def __init__(self, outage: bool) -> None:
        super().__init__()
        self.outage = outage

    async def __call__(self, run: Run) -> None:
        a, b = (int(x) for x in asked(run).split("+"))
        down = self.outage and a in OUTAGE
        if down and a not in LATE:
            raise ConnectionError("403 from model gateway")
        run.trace.content = str(a + b + (a in WRONG))
        if down:
            raise ConnectionError("429 rate limit from model gateway")


async def play(name: str, outage: bool) -> Job:
    tasks = [add(a=i, b=7).model_copy(update={"slug": f"sum-{i:02d}"}) for i in range(TASKS)]
    return await Taskset(name, tasks).run(Adder(outage), runtime=LocalRuntime(env))


async def main() -> None:
    logging.disable(logging.WARNING)
    names = ("Monday", "Tuesday")
    jobs = [await play(names[0], False), await play(names[1], True)]
    for name, job in zip(names, jobs, strict=True):
        rows = [t.model_dump(mode="json", include={"slug", "status", "grade", "steps"}) for t in job.traces]
        for row in rows:
            row["steps"] = [{"source": s["source"], "error": s.get("error")} for s in row["steps"]]
        (HERE / f"{name.lower()}.json").write_text(json.dumps({"traces": rows}, indent=1) + "\n")
        print(f"{name}: job.reward = {job.reward:.3f}, len(job.errors) = {len(job.errors)}")
    a, b = (read(job) for job in jobs)
    result = compare(a, b)
    print(result.sentence)
    note = "One scripted agent, run twice on the same 40 tasks with HUD's SDK. On Tuesday the model gateway failed on 10 of them. Nothing else changed."
    (HERE / "report.html").write_text(page(names, summarize(a), summarize(b), result, note))


asyncio.run(main())
