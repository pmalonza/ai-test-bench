"""Asks every model every question, saves each result at once, and stops at the budget."""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from testbench.checks import mark
from testbench.models import CallFailed, Stop
from testbench.suite import Question


def read_results(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def run(api, models: list[str], questions: list[Question], out: Path, *, budget: float = 1.0,
        workers: int = 4, say: Callable[[str], None] = print, judge=None,
        words: tuple[str, str] = ("right", "wrong")) -> list[dict]:
    """Returns every result, old and new. Finished questions are never asked twice.

    `judge(question, reply)` replaces the normal marking, for tests such as tricks.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["model"], r["id"]) for r in read_results(out) if "error" not in r}
    # Question by question, so that an early stop still leaves models that can be compared.
    todo = [(m, q) for q in questions for m in models if (m, q.id) not in done]
    spent = sum(r.get("cost") or 0 for r in read_results(out))
    lock, stopped = threading.Lock(), set()
    say(f"{len(todo)} questions to ask, {len(done)} already done.")

    def one(job):
        nonlocal spent
        model, q = job
        with lock:
            if model in stopped:
                return
            if spent >= budget:
                stopped.update(models)
                say(f"Stopped: the ${budget:.2f} budget is used up.")
                return
        row = {"model": model, "id": q.id, "topic": q.topic, "when": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        try:
            r = api.ask(model, "", q.prompt())
            right, why = judge(q, r.text) if judge else mark(q.check, q.answer, r.text, q.tolerance)
            row.update(right=right, why=why, reply=r.text, seconds=round(r.seconds, 2),
                       tokens_in=r.tokens_in, tokens_out=r.tokens_out, cost=r.cost)
        except Stop as e:
            with lock:
                if model not in stopped:
                    stopped.add(model)
                    say(f"Stopped asking {model}: {e}")
            return
        except CallFailed as e:
            row["error"] = str(e)
        with lock:
            spent += row.get("cost") or 0
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            say(f"{'error' if 'error' in row else words[0] if row['right'] else words[1]}  {model}  {q.id}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, todo))
    return read_results(out)
