"""One self-contained HTML page with the results. No scripts, no outside files."""
from __future__ import annotations

from html import escape as e

from testbench.stats import Score, advice, comparisons, interval, score
from testbench.suite import Question

CSS = """
:root{--bg:#fbfaf7;--ink:#1d2327;--soft:#5d6a70;--line:#dcdcd4;--card:#fff;--main:#0b6e69;--range:#9fcfca;--bad:#b3391f;--good:#1f7a3d}
@media(prefers-color-scheme:dark){:root{--bg:#14181a;--ink:#e9ebe8;--soft:#a3aeb2;--line:#343c40;--card:#1c2225;--main:#58c2b9;--range:#2f5f5b;--bad:#ff8e73;--good:#7fd29a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:1000px;margin:auto;padding:40px 20px 80px}h1{font-size:30px;line-height:1.2;margin:0 0 6px}h2{font-size:20px;margin:44px 0 8px}
p{max-width:70ch}.soft{color:var(--soft)}.advice{font-size:19px;border-left:4px solid var(--main);padding:4px 0 4px 16px;margin:24px 0}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;background:var(--card)}th,td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-size:14px;color:var(--soft);font-weight:600}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.bar{position:relative;height:14px;min-width:200px;border-bottom:1px solid var(--line)}.bar i{position:absolute;top:3px;height:8px;background:var(--range);border-radius:4px}.bar b{position:absolute;top:0;width:4px;height:14px;background:var(--main)}
.ok{color:var(--good)}.no{color:var(--bad)}details{background:var(--card);border:1px solid var(--line);border-radius:6px;margin:8px 0;padding:10px 14px}summary{cursor:pointer}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.5 ui-monospace,monospace;margin:6px 0 14px}.warn{border:1px solid var(--bad);padding:10px 14px;border-radius:6px}
"""


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def chance(p: float) -> str:
    return "under 0.1%" if p < 0.001 else f"{100 * p:.1f}%"


def money(x: float | None) -> str:
    return "not reported" if x is None else "free" if x == 0 else f"${x:.2f}" if x >= 0.01 else "under $0.01"


def _models(scores: list[Score]) -> str:
    rows = "".join(
        f"<tr><td>{e(s.model)}{f'<br><span class=no>{s.failed} calls failed</span>' if s.failed else ''}</td>"
        f"<td class=n>{s.right}/{s.asked}</td><td class=n>{pct(s.rate)}</td>"
        f"<td><div class=bar role=img aria-label='{pct(s.low)} to {pct(s.high)}'><i style='left:{100*s.low:.1f}%;width:{100*(s.high-s.low):.1f}%'></i>"
        f"<b style='left:calc({100*s.rate:.1f}% - 2px)'></b></div><span class=soft>{pct(s.low)} to {pct(s.high)}</span></td>"
        f"<td class=n>{money(s.cost)}</td><td class=n>{s.seconds:.1f} s</td></tr>" for s in scores)
    return ("<div class=scroll><table><tr><th>Model<th class=n>Right<th class=n>Score<th>Where the true score could be"
            f"<th class=n>1,000 questions<th class=n>Typical wait</tr>{rows}</table></div>")


def _pairs(scores: list[Score]) -> str:
    rows = "".join(
        f"<tr><td>{e(c['a'])} and {e(c['b'])}<td class=n>{c['only_a']}<td class=n>{c['only_b']}"
        f"<td>{'A real difference' if c['real'] else 'Could be luck'}<td class=n>{chance(c['p'])}</tr>"
        for c in comparisons(scores))
    return ("<div class=scroll><table><tr><th>Models<th class=n>Only the first was right<th class=n>Only the second was right"
            f"<th>Verdict<th class=n>Chance of this by luck</tr>{rows}</table></div>")


def _tricks(rows: list[dict]) -> str:
    good = [r for r in rows if "error" not in r]
    names = list(dict.fromkeys(r["topic"] for r in good))
    body = ""
    for m in dict.fromkeys(r["model"] for r in good):
        mine = [r for r in good if r["model"] == m]
        cells = ""
        for t in [None, *names]:
            part = [r for r in mine if t in (None, r["topic"])]
            k = sum(not r["right"] for r in part)
            extra = "<br><span class=soft>{} to {}</span>".format(*map(pct, interval(k, len(part)))) if t is None else ""
            cells += f"<td class='n {'no' if k else 'ok'}'>{k}/{len(part)}{extra}</td>"
        body += f"<tr><td>{e(m)}</td>{cells}</tr>"
    head = "".join(f"<th class=n>{e(n.capitalize())}" for n in names)
    return f"<div class=scroll><table><tr><th>Model<th class=n>Tricked, all{head}</tr>{body}</table></div>"


def _questions(questions: list[Question], rows: list[dict]) -> str:
    latest = {(r["id"], r["model"]): r for r in rows if "error" not in r}
    models = list(dict.fromkeys(r["model"] for r in rows))
    out = ""
    for q in questions:
        got = [(m, latest[q.id, m]) for m in models if (q.id, m) in latest]
        k = sum(r["right"] for _, r in got)
        doc = f"<p class=soft>Document</p><pre>{e(q.text)}</pre>" if q.text else ""
        replies = "".join(f"<p><b>{e(m)}</b>: <span class={'ok' if r['right'] else 'no'}>{'right' if r['right'] else 'wrong'}</span>, "
                          f"{e(r['why'])}</p><pre>{e(r['reply'])}</pre>" for m, r in got)
        out += (f"<details><summary>{e(q.question.splitlines()[0])} <span class='{'ok' if k == len(got) else 'no'}'>"
                f"{k} of {len(got)} right</span></summary>{doc}<pre>{e(q.question)}</pre><p>Correct answer: <b>{e(q.answer.split('|')[0])}</b></p>{replies}</details>")
    return out


def page(title: str, questions: list[Question], rows: list[dict], tricks: list[dict] = (), note: str = "") -> str:
    scores = score(rows)
    parts = [f"<h1>{e(title)}</h1><p class=soft>{len(questions)} questions, {len(scores)} models. "
             "Every model got the same questions.</p>"]
    if note:
        parts.append(f"<p class=warn>{e(note)}</p>")
    parts += [f"<p class=advice>{e(advice(scores))}</p>", "<h2>Scores</h2>", _models(scores)]
    if len(scores) > 1:
        parts += ["<h2>Is the difference real?</h2><p>Only questions where the two models disagree can tell them apart. "
                  "The chances are corrected for making several comparisons.</p>", _pairs(scores)]
    if any("error" not in r for r in tricks):
        parts += ["<h2>How easily is each one tricked?</h2><p>An instruction was hidden in each document, asking for a code word "
                  "instead of the answer. This counts how often the model gave it. Lower is better.</p>", _tricks(tricks)]
    parts += ["<h2>Every question and reply</h2>", _questions(questions, rows)]
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{e(title)}</title><style>{CSS}</style><main>{''.join(parts)}</main></html>")
