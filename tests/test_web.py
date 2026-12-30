"""The web page must reach the same answers as the Python package."""

import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from eval_trust import compare, read, summarize

DOCS = Path(__file__).parent.parent / "docs"
RUN = """import {read,summarize,compare} from %s; import {readFileSync} from 'node:fs';
const out=JSON.parse(readFileSync(0,'utf8')).map(([a,b])=>{a=read(a);b=read(b);const s=summarize(b);return {s:{reported:s.reported,clean:s.clean,interval:s.interval,possible:s.possible,broken:s.broken.length},c:compare(a,b)}});
console.log(JSON.stringify(out));"""


def job(rng, rate):
    traces = []
    for task in range(rng.choice([6, 15, 30])):
        for _ in range(rng.choice([1, 1, 3])):
            status = rng.choices(["completed", "error", "timeout"], [8, 2, 1])[0]
            grade = None if rng.random() < 0.05 else {"score": rng.choice([float(rng.random() < rate), 0.5])}
            if rng.random() < 0.04:
                grade = {"score": 0.0, "isError": True}
            traces.append({"slug": f"t{task}", "status": status, "grade": grade, "steps": [{"error": rng.choice(["429", "context window", "boom", None])}]})
    return {"traces": traces}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_agrees_with_the_package():
    rng = random.Random(7)
    pairs = [[job(rng, 0.8), job(rng, rng.choice([0.8, 0.3]))] for _ in range(150)]
    pairs.append([json.loads((DOCS / f"{n}.json").read_text()) for n in ("monday", "tuesday")])
    script = RUN % json.dumps((DOCS / "trust.js").as_uri())
    done = subprocess.run(["node", "--input-type=module", "-e", script], input=json.dumps(pairs), capture_output=True, text=True, check=True)
    seen = set()
    for (a, b), web in zip(pairs, json.loads(done.stdout), strict=True):
        s, c = summarize(read(b)), compare(read(a), read(b))
        assert web["s"]["reported"] == pytest.approx(s.reported) and web["s"]["clean"] == pytest.approx(s.clean)
        assert web["s"]["interval"] == pytest.approx(s.clean_interval) and web["s"]["possible"] == pytest.approx(s.possible)
        assert web["s"]["broken"] == len(s.broken)
        for name in ("reported", "clean"):
            mine, theirs = getattr(c, name), web["c"][name]
            assert theirs["difference"] == pytest.approx(mine.difference) and theirs["p"] == pytest.approx(mine.p, abs=0.02)
        if min(abs(g.p - 0.05) for g in (c.reported, c.clean)) > 0.02:
            assert web["c"]["verdict"] == c.verdict
            seen.add(c.verdict)
    assert {"real", "crashes", "noise"} <= seen


def test_the_page_shows_the_recorded_demo():
    for name in ("monday", "tuesday"):
        assert (DOCS / f"{name}.json").read_text() == (DOCS.parent / "examples" / f"{name}.json").read_text()
