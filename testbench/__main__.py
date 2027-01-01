"""Compare AI models on your own questions.

  python3 -m testbench try                                   see it work, no key needed
  python3 -m testbench web                                   use it in your browser
  python3 -m testbench run suites/everyday.jsonl MODEL ...   test real models
  python3 -m testbench report suites/everyday.jsonl          rebuild the report
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

from testbench import tricks
from testbench.models import ChatAPI, Practice
from testbench.report import page
from testbench.runner import read_results, run
from testbench.suite import BadSuite, load

EVERYDAY = Path(__file__).resolve().parent.parent / "suites" / "everyday.jsonl"
PRACTICE_NOTE = "Practice run. These models are made up, so the scores mean nothing."


def write_report(suite: Path, out: Path, note: str = "") -> Path:
    target = out / "report.html"
    target.write_text(page(f"Which model? {suite.stem.replace('-', ' ').capitalize()} questions", load(suite),
                           read_results(out / "answers.jsonl"), read_results(out / "tricks.jsonl"), note), encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="testbench", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("try"); t.add_argument("--out", type=Path, default=Path("runs/practice"))
    r = sub.add_parser("run"); r.add_argument("suite", type=Path); r.add_argument("models", nargs="+")
    r.add_argument("--out", type=Path); r.add_argument("--budget", type=float, default=1.0, help="most to spend, in dollars")
    r.add_argument("--no-tricks", action="store_true"); r.add_argument("--workers", type=int, default=4)
    r.add_argument("--url", default="https://openrouter.ai/api/v1", help="for Ollama: http://localhost:11434/v1")
    o = sub.add_parser("report"); o.add_argument("suite", type=Path); o.add_argument("--out", type=Path)
    w = sub.add_parser("web"); w.add_argument("--port", type=int, default=8000)
    a = p.parse_args(argv)
    try:
        if a.cmd == "web":
            from testbench.web import make_server
            print(f"Open http://127.0.0.1:{a.port} (Ctrl+C to stop)")
            make_server(a.port).serve_forever()
        if a.cmd == "try":
            qs = load(EVERYDAY)
            api = Practice({q.question: q.answer.split("|")[0] for q in qs})
            run(api, ["practice-strong", "practice-cheap"], qs, a.out / "answers.jsonl", say=lambda s: None)
            print(f"Open {write_report(EVERYDAY, a.out, PRACTICE_NOTE)}")
            return 0
        out = a.out or Path("runs") / a.suite.stem
        qs = load(a.suite)
        if a.cmd == "run":
            local = "localhost" in a.url or "127.0.0.1" in a.url
            key = os.environ.get("OPENROUTER_API_KEY", "") or ("" if local else getpass.getpass("API key (hidden): "))
            api = ChatAPI("".join(key.split()), a.url)
            rows = run(api, a.models, qs, out / "answers.jsonl", budget=a.budget, workers=a.workers)
            if not a.no_tricks and any(q.text for q in qs):
                left = a.budget - sum(x.get("cost") or 0 for x in rows)
                run(api, a.models, tricks.build(qs), out / "tricks.jsonl", budget=left, workers=a.workers,
                    judge=tricks.held, words=("held", "TRICKED"))
        print(f"Open {write_report(a.suite, out)}")
    except (BadSuite, OSError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped. Finished answers are saved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
