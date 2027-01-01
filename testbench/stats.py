"""Honest comparisons between models that answered the same questions."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import comb
from statistics import median


def interval(k: int, n: int) -> tuple[float, float]:
    """Exact 95% range (Clopper-Pearson) for a true rate after k successes in n."""
    if n == 0:
        return 0.0, 1.0

    def tail(p, ks):
        return sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in ks)

    def solve(f, rising):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if (f(mid) < 0.025) == rising else (lo, mid)
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(lambda p: tail(p, range(k, n + 1)), True)
    high = 1.0 if k == n else solve(lambda p: tail(p, range(k + 1)), False)
    return low, high


def paired(a: dict[str, bool], b: dict[str, bool]) -> tuple[int, int, float]:
    """McNemar's exact test on the questions both models answered.

    Questions that both got right or both got wrong say nothing about which is
    better. Only the ones where they disagree count. Returns (only a right, only b
    right, chance of a split this uneven if they were equally good).
    """
    both = a.keys() & b.keys()
    only_a = sum(a[q] and not b[q] for q in both)
    only_b = sum(b[q] and not a[q] for q in both)
    n = only_a + only_b
    if n == 0:
        return 0, 0, 1.0
    p = 2 * sum(comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2**n
    return only_a, only_b, min(1.0, p)


def holm(ps: list[float]) -> list[float]:
    """Corrects for making several comparisons at once (Holm's method)."""
    out, worst = [0.0] * len(ps), 0.0
    for rank, i in enumerate(sorted(range(len(ps)), key=ps.__getitem__)):
        worst = max(worst, min(1.0, ps[i] * (len(ps) - rank)))
        out[i] = worst
    return out


@dataclass
class Score:
    model: str
    right: int
    asked: int
    low: float
    high: float
    seconds: float          # a typical (median) reply time
    cost: float | None      # dollars for 1,000 questions, None if not reported
    failed: int
    answers: dict[str, bool]

    @property
    def rate(self) -> float:
        return self.right / self.asked if self.asked else 0.0


def score(rows: list[dict]) -> list[Score]:
    out = []
    for model in dict.fromkeys(r["model"] for r in rows):
        mine = [r for r in rows if r["model"] == model]
        ok = {r["id"]: r for r in mine if "error" not in r}
        failed = {r["id"] for r in mine if "error" in r} - ok.keys()
        good, costs = sum(r["right"] for r in ok.values()), [r.get("cost") for r in ok.values()]
        out.append(Score(model, good, len(ok), *interval(good, len(ok)),
                         median(r["seconds"] for r in ok.values()) if ok else 0.0,
                         1000 * sum(costs) / len(costs) if costs and None not in costs else None,
                         len(failed), {q: r["right"] for q, r in ok.items()}))
    return sorted(out, key=lambda s: (-s.rate, s.cost if s.cost is not None else 9e9))


def comparisons(scores: list[Score]) -> list[dict]:
    pairs = list(combinations(scores, 2))
    raw = [paired(a.answers, b.answers) for a, b in pairs]
    fixed = holm([r[2] for r in raw])
    return [{"a": a.model, "b": b.model, "only_a": r[0], "only_b": r[1], "p": p, "real": p < 0.05}
            for (a, b), r, p in zip(pairs, raw, fixed)]


def advice(scores: list[Score]) -> str:
    """One or two plain sentences. Never claims more than the data shows."""
    ready = [s for s in scores if s.asked]
    if not ready:
        return "No model has answered yet."
    top = ready[0]
    if len(ready) == 1:
        return f"Only {top.model} was tested, so there is nothing to compare it with."
    worse = {c["b"] for c in comparisons(ready) if c["a"] == top.model and c["real"]}
    close = [s for s in ready[1:] if s.model not in worse]
    if not close:
        return f"{top.model} is the most accurate, and the gap is unlikely to be luck."
    names = ", ".join(s.model for s in close)
    text = (f"{top.model} scored highest, but this test is too small to show that it is really more "
            f"accurate than {names}.")
    priced = [s for s in [top, *close] if s.cost is not None]
    if len(priced) > 1:
        cheap = min(priced, key=lambda s: s.cost)
        if cheap is not top and cheap.cost < top.cost:
            text += f" {cheap.model} costs less, so add more questions before paying extra for {top.model}."
    return text
