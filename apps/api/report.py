"""A test's results as a one-page report (HTML → PDF).

Built only from what the person may see (present.experiment: the same numbers as the cards and the
results page), so the report can never say more or less than the app. Rendered to PDF by the same
browser the screenshots use, in its own process:

    python report.py <in.html> <out.pdf>
"""

import html
import sys
from datetime import datetime, timezone

STATE_WORDS = {"too early": "Too early to tell", "no clear difference yet": "No clear difference yet",
               "clearly better": "Clearly better", "clearly worse": "Clearly worse"}
CANNOT_TELL = ["why visitors behaved as they did", "results by device, country or traffic source",
               "anything the site doesn't send as an event", "what will happen with other visitors later"]


def _pct(x, digits=1):
    return "—" if x is None else f"{x * 100:.{digits}f}%"


def _signed(x):
    return "—" if x is None else f"{'+' if x >= 0 else '−'}{abs(x) * 100:.0f}%"


def _per(m, v):
    if v is None:
        return "—"
    return _pct(v) if m.get("kind") == "occurrence" else f"{(m.get('unit') or '')}{v:,.2f}"


def _chance_chart(history: list[dict]) -> str:
    """A small SVG line of the chance the new version is better, with Flagsmith's 95% line."""
    pts = [(h.get("at"), (h.get("metrics") or [{}])[0].get("chance_to_win")) for h in history]
    pts = [(a, c) for a, c in pts if c is not None]
    if len(pts) < 2:
        return ""
    w, h, l, r, t, b = 560, 160, 40, 16, 10, 22
    x = lambda i: l + i * (w - l - r) / (len(pts) - 1)  # noqa: E731
    y = lambda v: t + (1 - v) * (h - t - b)  # noqa: E731
    line = "".join(f"{'M' if i == 0 else 'L'}{x(i):.1f},{y(c):.1f}" for i, (_, c) in enumerate(pts))
    ticks = "".join(f'<text x="{l - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{int(v * 100)}%</text>' for v in (0, 0.5, 1))
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Chance the new version is better over time">'
            f'<line x1="{l}" x2="{w - r}" y1="{y(0.95):.1f}" y2="{y(0.95):.1f}" class="ref"/>'
            f'<text x="{l + 4}" y="{y(0.95) - 4:.1f}" class="ref">Clear winner (95%)</text>{ticks}'
            f'<path d="{line}" class="line"/></svg>')


def build_html(title: str, project: str, exp: dict) -> str:
    """The report page. `exp` is present.experiment(...) for the chat's test."""
    e = html.escape
    r = exp.get("results") or {}
    metrics = r.get("metrics") or []
    rows = "".join(
        f"<tr><th>{e(m.get('label') or '')}{' (main goal)' if m.get('role') == 'goal' else ''}</th>"
        f"<td>{_per(m, (m.get('now') or {}).get('per_visitor'))}</td><td>{_per(m, (m.get('new') or {}).get('per_visitor'))}</td>"
        f"<td>{_signed(m.get('lift'))}</td><td>{_signed(m.get('lift_low'))} to {_signed(m.get('lift_high'))}</td>"
        f"<td>{_pct(m.get('chance_to_win'), 0)}</td><td>{e(STATE_WORDS.get(m.get('reading'), m.get('reading') or '—'))}</td></tr>"
        for m in metrics)
    money = "".join(f"<li>{e(m['label'])}: {e(m['money']['text'])}.</li>" for m in metrics if m.get("money"))
    outlook = (r.get("outlook") or {}).get("text")
    status = {"ready": "Not started", "running": "Running", "shipped": "Finished"}.get(exp.get("status"), exp.get("status") or "")
    now, new = r.get("now") or {}, r.get("new") or {}
    when = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{e(title)}: results</title><style>
body {{ font: 14px/1.5 Georgia, 'Times New Roman', serif; color: #2b1d14; margin: 40px 48px; }}
h1 {{ font-weight: 400; font-size: 26px; margin: 0 0 4px; }}
.meta {{ font: 12px/1.4 Arial, sans-serif; color: #7a6a5c; margin-bottom: 20px; }}
.verdict {{ font-size: 19px; margin: 0 0 6px; }}
p, li {{ margin: 0 0 6px; }}
h2 {{ font: 600 13px Arial, sans-serif; margin: 22px 0 8px; }}
table {{ width: 100%; border-collapse: collapse; font: 12px Arial, sans-serif; }}
th, td {{ text-align: right; padding: 5px 6px; border-top: 1px solid #e4dbd0; }}
th:first-child, tr th {{ text-align: left; font-weight: 600; }}
thead th {{ color: #7a6a5c; font-weight: 400; border-top: 0; }}
svg text {{ font: 10px Arial, sans-serif; fill: #7a6a5c; }} svg .line {{ fill: none; stroke: #eb6834; stroke-width: 2; }}
svg .ref {{ stroke: #b9aa9a; stroke-dasharray: 4 4; }} svg text.ref {{ stroke: none; }}
ul {{ padding-left: 18px; }} .small {{ font: 12px Arial, sans-serif; color: #7a6a5c; }}
</style></head><body>
<h1>{e(title)}</h1>
<div class="meta">{e(project)} · test {e(status.lower())} · report made {when}</div>
<p class="verdict">{e(r.get('sentence') or 'No numbers yet.')}</p>
{f'<p>{e(outlook)}</p>' if outlook else ''}
<p class="small">Visitors so far: {now.get('visitors', 0):,} saw the current version, {new.get('visitors', 0):,} the new one{'' if r.get('split_ok', True) else ' (the split is uneven, so wait before deciding)'}.</p>
<h2>What the test counted</h2>
<table><thead><tr><th>What</th><th>Current</th><th>New version</th><th>Change</th><th>Likely range</th><th>Chance better</th><th>State</th></tr></thead>
<tbody>{rows or '<tr><td colspan="7">No numbers yet.</td></tr>'}</tbody></table>
{f'<h2>Money</h2><ul>{money}</ul>' if money else ''}
{'<h2>Chance the new version is better, over time</h2>' + _chance_chart(exp.get('history') or []) if len(exp.get('history') or []) >= 2 else ''}
<h2>What this test can't tell</h2><ul>{''.join(f'<li>{e(c)}</li>' for c in CANNOT_TELL)}</ul>
<p class="small">Numbers and verdicts come from Flagsmith: “too early” until each version has 50+ visitors (and 5+ conversions
for yes/no metrics); clear once the chance passes 95% (or drops below 5%). Estimates assume the difference and the pace hold.</p>
</body></html>"""


def main() -> None:
    src, out = sys.argv[1], sys.argv[2]
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Exception:
                continue
        if browser is None:
            sys.exit("no browser: install Microsoft Edge or Chrome")
        page = browser.new_page()
        with open(src, encoding="utf-8") as f:
            page.set_content(f.read(), wait_until="load")
        page.pdf(path=out, format="A4", print_background=True, margin={"top": "12mm", "bottom": "12mm", "left": "10mm", "right": "10mm"})
        browser.close()


if __name__ == "__main__":
    main()
