"""A small web app that runs on your own computer only (127.0.0.1)."""
from __future__ import annotations

import secrets
import threading
import time
from html import escape as e
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from testbench import tricks
from testbench.models import ChatAPI
from testbench.report import CSS, page
from testbench.runner import read_results, run
from testbench.suite import BadSuite, parse

EXTRA = """label{display:block;font-weight:600;margin:20px 0 6px}textarea,input{width:100%;font:15px/1.5 ui-monospace,monospace;padding:10px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink)}
button{margin-top:24px;font:600 16px system-ui;padding:12px 20px;border:0;border-radius:6px;background:var(--main);color:var(--bg);cursor:pointer}:focus-visible{outline:3px solid var(--range);outline-offset:2px}.small{width:160px}"""
SAMPLE = "question,answer,check\nWhat is 15% of 240?,36,number\nWhich day comes after Monday?,Tuesday,exact\n"
MAX_BYTES = 2_000_000


class Job:
    def __init__(self, folder: Path, title: str, questions: list, models: list[str], api, budget: float, use_tricks: bool):
        self.folder, self.title, self.questions, self.models = folder, title, questions, models
        self.api, self.budget, self.use_tricks = api, budget, use_tricks
        self.lines: list[str] = []
        self.finished = False

    def start(self):
        threading.Thread(target=self._work, daemon=True).start()
        return self

    def _work(self):
        try:
            rows = run(self.api, self.models, self.questions, self.folder / "answers.jsonl", budget=self.budget, say=self.lines.append)
            if self.use_tricks and any(q.text for q in self.questions):
                left = self.budget - sum(r.get("cost") or 0 for r in rows)
                run(self.api, self.models, tricks.build(self.questions), self.folder / "tricks.jsonl", budget=left,
                    say=self.lines.append, judge=tricks.held, words=("held", "TRICKED"))
        except Exception as err:  # show it on the page instead of waiting for ever
            self.lines.append(f"Something went wrong: {type(err).__name__}: {err}")
        self.finished = True


def shell(title: str, body: str, head: str = "") -> str:
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"{head}<title>{e(title)}</title><style>{CSS}{EXTRA}</style><main>{body}</main></html>")


def form(token: str, v: dict | None = None, problem: str = "") -> str:
    v = v or {"questions": SAMPLE, "models": "openai/gpt-6-luna\nanthropic/claude-haiku-5.5", "budget": "0.50", "tricks": "on"}
    g = lambda k: e(v.get(k, ""))
    return shell("AI Test Bench", f"""<h1>Which AI model should you trust for your job?</h1>
<p class=soft>Paste your own questions with the right answers. Every model gets the same test.</p>
{f'<p class=warn role=alert>{e(problem)}</p>' if problem else ''}
<form method=post action=/run><input type=hidden name=token value='{token}'>
<label for=q>Questions (CSV)</label><textarea id=q name=questions rows=9 required>{g('questions')}</textarea>
<p class=soft>Columns: question, answer, check (exact, number, choice or contains). Add a "text" column for documents.</p>
<label for=m>Models, one per line</label><textarea id=m name=models rows=3 required>{g('models')}</textarea>
<label for=k>OpenRouter key</label><input id=k name=key type=password autocomplete=off>
<p class=soft>Used for this run only. It is never saved.</p>
<label for=b>Most to spend, in dollars</label><input id=b class=small name=budget inputmode=decimal value='{g('budget')}'>
<label><input type=checkbox name=tricks style='width:auto' {'checked' if v.get('tricks') else ''}> Also try to trick each model (only for questions with a document)</label>
<button>Start the test</button></form>""")


def make_server(port: int = 8000, folder: Path = Path("runs/web"), make_api=ChatAPI) -> ThreadingHTTPServer:
    token, jobs = secrets.token_urlsafe(24), {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def send(self, html: str, code: int = 200, to: str = ""):
            body = html.encode()
            self.send_response(303 if to else code)
            if to:
                self.send_header("Location", to)
            for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                         ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"),
                         ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def local(self) -> bool:
            """Refuse requests sent here by another website."""
            if self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost"):
                return True
            self.send(shell("Refused", "<h1>Open this page at 127.0.0.1</h1>"), 403)
            return False

        def do_GET(self):
            if not self.local():
                return
            if self.path == "/":
                return self.send(form(token))
            job = jobs.get(self.path.removeprefix("/job/"))
            if not job:
                return self.send(shell("Not found", "<h1>Nothing here</h1><p><a href=/>Start a test</a></p>"), 404)
            if not job.finished:
                total = len(job.models) * len(job.questions)
                log = e("\n".join(job.lines[-15:]))
                return self.send(shell("Testing", f"<h1>Testing the models</h1><p>{len(read_results(job.folder / 'answers.jsonl'))} of {total} answers. "
                                       f"This page updates by itself.</p><pre>{log}</pre>", "<meta http-equiv=refresh content=2>"))
            rows = read_results(job.folder / "answers.jsonl")
            stops = [x for x in job.lines if x.startswith(("Stopped", "Something"))]
            self.send(page(job.title, job.questions, rows, read_results(job.folder / "tricks.jsonl"), " ".join(stops)))

        def do_POST(self):
            if not self.local():
                return
            size = int(self.headers.get("Content-Length") or 0)
            if self.path != "/run" or not 0 < size <= MAX_BYTES:
                return self.send(shell("Refused", "<h1>That request is not allowed</h1>"), 400)
            v = {k: x[0] for k, x in parse_qs(self.rfile.read(size).decode(errors="replace")).items()}
            if not secrets.compare_digest(v.pop("token", "").encode(), token.encode()):
                return self.send(shell("Refused", "<h1>Please open the form again</h1><p><a href=/>Start a test</a></p>"), 403)
            key = "".join(v.pop("key", "").split())
            try:
                questions = parse(v.get("questions", "").strip(), "csv")
                models = list(dict.fromkeys(x.strip() for x in v.get("models", "").splitlines() if x.strip()))
                budget = float(v.get("budget", ""))
                if not models:
                    raise BadSuite("add at least one model")
                if not 0 < budget <= 100:
                    raise BadSuite("the budget must be above 0 and at most 100 dollars")
            except BadSuite as err:
                return self.send(form(token, v, f"Please fix this: {err}."), 400)
            except ValueError:
                return self.send(form(token, v, "Please fix this: the budget must be a number, such as 0.50."), 400)
            name = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)
            jobs[name] = Job(folder / name, "Which model? Your questions", questions, models, make_api(key), budget, "tricks" in v).start()
            self.send("", to=f"/job/{name}")

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
