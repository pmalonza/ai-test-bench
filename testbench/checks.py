"""Marks an answer right or wrong, with a reason a person can read."""
from __future__ import annotations

import re
import unicodedata

CHECKS = ("exact", "number", "choice", "contains")


def tidy(text: str) -> str:
    """Ignore capitals, extra spaces, dash and quote styles, and a final full stop."""
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    text = "".join("-" if unicodedata.category(c) == "Pd" else c for c in text)
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2212: "-"})
    return " ".join(text.replace("*", "").replace("`", "").split()).strip(" .\"'")


def final_answer(reply: str) -> str:
    """Models are asked to end with "Answer: ...". Use the last one, or the last line."""
    found = re.findall(r"(?im)^[\s*_#>]*(?:final\s+)?answer\s*[*_]*\s*:\s*(.+)$", reply or "")
    if found:
        return found[-1].strip(" *_`")
    lines = [x for x in (reply or "").splitlines() if x.strip()]
    return lines[-1].strip() if lines else ""


def numbers(text: str) -> list[float]:
    out = []
    for m in re.finditer(r"(?<![\w.,])-?(?:\d{1,3}(?:[, ]\d{3})+|\d+)(?:\.\d+)?(?![\d])", tidy(text)):
        out.append(float(re.sub(r"[, ]", "", m[0])))
    return out


def mark(check: str, expected: str, reply: str, tolerance: float = 0.0) -> tuple[bool, str]:
    given = final_answer(reply)
    if not given:
        return False, "no answer"
    if check == "number":
        found = numbers(given)
        if len(found) != 1:
            return False, f"needed one number, found {len(found)}"
        ok = abs(found[0] - float(expected)) <= tolerance + 1e-9
        return ok, f"read {found[0]:g}, expected {float(expected):g}"
    if check == "choice":
        m = re.match(r"\(?([a-z])\b", tidy(given))
        letter = m[1] if m else ""
        return letter == tidy(expected), f"read {letter.upper() or 'no letter'}, expected {expected.upper()}"
    options = [tidy(x) for x in expected.split("|")]
    if check == "contains":
        ok = any(re.search(rf"(?<!\w){re.escape(o)}(?!\w)", tidy(given)) for o in options)
    elif check == "exact":
        ok = tidy(given) in options
    else:
        raise ValueError(f"unknown check: {check}")
    return ok, f"read {given[:80]!r}, expected {expected!r}"
