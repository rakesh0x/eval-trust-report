"""One self-contained page that compares two jobs."""

from __future__ import annotations

from html import escape

from .compare import Comparison, Gap
from .summary import Summary

CSS = """:root{--ink:#14181f;--mute:#5d6673;--line:#dde1e7;--bg:#fff;--warn:#b3401b;--soft:#e9ecf1}*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Helvetica Neue",Helvetica,Arial,sans-serif}main{max-width:860px;margin:auto;padding:52px 20px 72px}
h1{font-size:clamp(27px,5vw,40px);line-height:1.13;letter-spacing:-.02em;margin:0 0 14px;text-wrap:balance}h2{font-size:21px;margin:48px 0 10px}p{max-width:66ch;margin:0 0 12px}.mute{color:var(--mute)}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:11px 16px 11px 0;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:14px;color:var(--mute);font-weight:600}.big{font-size:24px;font-weight:650}.warn{color:var(--warn);font-weight:600}
.track{position:relative;height:26px;margin:4px 0 14px;background:var(--soft)}.track i{position:absolute;top:0;bottom:0;background:#9fb3d1}.track b{position:absolute;top:-4px;bottom:-4px;width:3px;background:var(--ink)}.track u{position:absolute;top:-4px;bottom:-4px;width:3px;background:var(--warn)}code{font:14px/1.5 ui-monospace,Menlo,monospace;overflow-wrap:anywhere}"""


def pct(x: float | None) -> str:
    return "none" if x is None else f"{100 * x:.0f}%"


def _track(name: str, s: Summary) -> str:
    if s.clean is None or s.reported is None or s.clean_interval is None:
        return f"<p>{escape(name)}: no interval for this job.</p>"
    low, high = s.clean_interval
    return (
        f"<p style='margin:14px 0 6px'>{escape(name)}</p><div class='track' role='img' aria-label='{escape(name)}: finished runs {pct(s.clean)}, "
        f"range {pct(low)} to {pct(high)}, reported {pct(s.reported)}'><i style='left:{100 * low:.1f}%;width:{100 * (high - low):.1f}%'></i>"
        f"<b style='left:{100 * s.clean:.1f}%'></b><u style='left:{100 * s.reported:.1f}%'></u></div>"
    )


def _gap(name: str, gap: Gap | None) -> str:
    if gap is None:
        return f"<tr><td>{name}</td><td colspan=3>No task finished in both jobs</td></tr>"
    p = "&lt; 0.001" if gap.p < 0.001 else f"{gap.p:.3f}"
    points = f"{100 * gap.difference:+.0f}" if abs(gap.difference) >= 0.005 else "0"
    return f"<tr><td>{name}</td><td>{points} points</td><td>{gap.tasks}</td><td>{p}</td></tr>"


def page(names: tuple[str, str], a: Summary, b: Summary, c: Comparison, note: str = "") -> str:
    def row(name: str, s: Summary) -> str:
        crashed = s.outcomes["crashed"] + s.outcomes["ungraded"]
        worst = "n/a" if s.possible is None else f"{pct(s.possible[0])} to {pct(s.possible[1])}"
        return (
            f"<tr><td>{escape(name)}</td><td class='big'>{pct(s.reported)}</td><td class='big'>{pct(s.clean)}</td>"
            f"<td class='{'warn' if crashed else ''}'>{crashed} of {s.rollouts}</td><td>{worst}</td></tr>"
        )

    broken = [(n, r) for n, s in zip(names, (a, b), strict=True) for r in s.broken]
    errors = "".join(
        f"<tr><td>{escape(n)}</td><td style='white-space:nowrap'>{escape(r.task)}</td><td>{'not graded' if r.reward is None else f'{r.reward:g}'}</td><td>{r.cause}</td><td><code>{escape((r.error or 'no message')[:160])}</code></td></tr>"
        for n, r in broken
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Can you trust this score?</title><style>{CSS}</style><main>
<h1>{escape(c.sentence)}</h1><p class="mute">{escape(note)}</p>
<h2>What HUD reports, and what finished</h2><div class="scroll"><table><tr><th>Job</th><th>Reported score</th><th>Finished runs only</th><th>Crashed</th><th>If crashes were all 0, or all 1</th></tr>{row(names[0], a)}{row(names[1], b)}</table></div>
<h2>How sure is each score?</h2><p class="mute">Blue is the 95% range for finished runs, counting each task once. The black line is their score. The orange line is the reported score.</p>{_track(names[0], a)}{_track(names[1], b)}
<h2>Is the gap real?</h2><div class="scroll"><table><tr><th>Compared on</th><th>Gap</th><th>Shared tasks</th><th>p-value</th></tr>{_gap("Reported scores", c.reported)}{_gap("Finished runs only", c.clean)}</table></div>
<p style="margin-top:14px" class="mute">Tasks are paired. A p-value under 0.05 is treated as a clear gap.</p>
<h2>Runs to look at</h2>{f'<div class="scroll"><table><tr><th>Job</th><th>Task</th><th>Reward counted</th><th>Likely cause</th><th>Error</th></tr>{errors}</table></div>' if broken else '<p>None crashed.</p>'}
<h2>Before you drop the crashed runs</h2><p>Finished runs can flatter an agent if it crashes more often on hard tasks. Causes marked “context” or “unknown” may be the agent's own fault. The “all 0, or all 1” range shows how much that could matter. Re-running the crashed tasks is the real fix.</p>
</main></html>"""
