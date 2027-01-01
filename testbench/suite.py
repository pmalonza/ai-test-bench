"""Loads a test file: CSV or JSONL, one question per row.

Columns: question, answer, check. Optional: id, text (a document to read), topic,
tolerance (for numbers). `answer` may list alternatives: "USA|United States".
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path

from testbench.checks import CHECKS

INSTRUCTION = 'End your reply with one line in this form: "Answer: <your answer>". Keep that line short.'


class BadSuite(ValueError):
    """The test file has a mistake. The message says where."""


@dataclass(frozen=True)
class Question:
    id: str
    question: str
    answer: str
    check: str = "exact"
    text: str = ""
    topic: str = "general"
    tolerance: float = 0.0

    def prompt(self, text: str | None = None) -> str:
        body = self.text if text is None else text
        doc = f"Document:\n{body}\n\n" if body else ""
        return f"{doc}Question: {self.question}\n\n{INSTRUCTION}"


def parse(raw: str, kind: str) -> list[Question]:
    try:
        rows = (list(csv.DictReader(io.StringIO(raw))) if kind == "csv"
                else [json.loads(x) for x in raw.splitlines() if x.strip()])
    except ValueError as e:
        raise BadSuite(f"could not read the file: {e}") from None
    out, seen = [], set()
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise BadSuite(f"question {n}: each line must be an object")
        row = {k: str(v).strip() for k, v in row.items() if k and v is not None}
        for need in ("question", "answer"):
            if not row.get(need):
                raise BadSuite(f"question {n}: {need} is missing")
        check = row.get("check") or "exact"
        if check not in CHECKS:
            raise BadSuite(f"question {n}: check must be one of {', '.join(CHECKS)}")
        try:
            tol = float(row.get("tolerance") or 0)
            if check == "number":
                float(row["answer"])
        except ValueError:
            raise BadSuite(f"question {n}: a number check needs plain numbers, such as 1250") from None
        qid = row.get("id") or f"q{n:03d}"
        if qid in seen:
            raise BadSuite(f"question {n}: the id {qid} is used twice")
        seen.add(qid)
        out.append(Question(qid, row["question"], row["answer"], check, row.get("text", ""),
                            row.get("topic") or "general", tol))
    if not out:
        raise BadSuite("the file has no questions")
    return out


def load(path: str | Path) -> list[Question]:
    p = Path(path)
    return parse(p.read_text(encoding="utf-8-sig"), "csv" if p.suffix.lower() == ".csv" else "jsonl")
