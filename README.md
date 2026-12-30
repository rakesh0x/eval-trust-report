# eval-trust-report

Can you trust that eval score, or the gap between two?

**[Open the live demo](https://rakesh0x.github.io/eval-trust-report/)**

In HUD's SDK, `job.reward` averages in rollouts whose agent crashed mid-run, and `job.errors` does not list them ([hud-python#836](https://github.com/hud-evals/hud-python/issues/836), reported by ishan-nerlekar). So an outage can look like a worse agent.

The demo runs one scripted agent twice through HUD's real SDK. On the second run the model gateway fails on 10 of 40 tasks:

    Monday:  job.reward = 0.850, len(job.errors) = 0
    Tuesday: job.reward = 0.650, len(job.errors) = 0
    The gap comes from crashed runs. The runs that finished show no clear difference.

Open `examples/report.html` for the full page.

## Use it

    uv venv --python 3.12 && source .venv/bin/activate
    uv pip install -e ".[demo]"
    python examples/demo.py                    # no model, no API key
    eval-trust monday.json tuesday.json --html report.html

    from eval_trust import compare, read, summarize
    summarize(read(job))
    compare(read(job_a), read(job_b)).sentence

`eval-trust` exits 1 when crashes affect the answer, so it can stop a CI job.

## How it decides

- **Crashed** runs are separated from finished ones. A **timeout** counts as the agent's own result.
- The 95% range counts each task once, so repeating a task does not add false confidence.
- Two jobs are compared task by task with a paired sign-flip test, with and without the crashed runs.
- It also shows the score if every crash had been 0, or 1. Dropping crashes can flatter an agent that crashes on hard tasks.

The tests include simulations: the range held the true score at least 95% of the time, and equal agents were called different at most 5% of the time.

## Limits

The demo agent and its outage are scripted. Error causes are guessed from the message text. Ranges need rewards between 0 and 1. Tested on hud 0.6.29, the current release, and on the unreleased 0.7 code (commit `5e6b9a6`), both on 30 December 2026.
