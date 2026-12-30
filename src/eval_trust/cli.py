"""eval-trust A.json [B.json] [--html report.html]"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .compare import compare
from .html import page, pct
from .outcomes import read
from .summary import Summary, summarize


def describe(name: str, s: Summary) -> str:
    broken = s.outcomes["crashed"] + s.outcomes["ungraded"]
    lines = [f"{name}: reported {pct(s.reported)}, finished runs {pct(s.clean)}"]
    if s.clean_interval:
        lines.append(f"  95% range for finished runs: {pct(s.clean_interval[0])} to {pct(s.clean_interval[1])}")
    if broken:
        causes = ", ".join(f"{n} {cause}" for cause, n in s.causes.most_common())
        lines.append(f"  {broken} of {s.rollouts} runs crashed ({causes}); {s.lucky} of them still scored")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Can you trust this HUD score?")
    parser.add_argument("jobs", nargs="+", type=Path, help="one or two saved jobs")
    parser.add_argument("--html", type=Path, help="write a page (needs two jobs)")
    args = parser.parse_args(argv)
    if len(args.jobs) > 2 or (args.html and len(args.jobs) != 2):
        parser.error("give one job, or two to compare; --html needs two")
    rows = [read(json.loads(path.read_text())) for path in args.jobs]
    names = [path.stem for path in args.jobs]
    summaries = [summarize(r) for r in rows]
    print("\n".join(describe(n, s) for n, s in zip(names, summaries, strict=True)))
    if len(rows) == 1:
        return 1 if summaries[0].broken else 0
    result = compare(*rows)
    print(result.sentence)
    if args.html:
        args.html.write_text(page((names[0], names[1]), *summaries, result))
    return 1 if result.verdict in ("crashes", "hidden") else 0


if __name__ == "__main__":
    sys.exit(main())
