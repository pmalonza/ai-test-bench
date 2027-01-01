"""Talks to any service with an OpenAI-style chat API: OpenRouter, Ollama and others."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


class CallFailed(Exception):
    """One call failed. The run carries on."""


class Stop(Exception):
    """No further calls to this model will work: bad key, no credit or a daily limit."""


@dataclass(frozen=True)
class Reply:
    text: str
    seconds: float
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float | None = None   # dollars, when the service reports it


def hide_ids(text: str) -> str:
    text = re.sub(r"sk-[A-Za-z0-9_-]{8,}", "sk-hidden", text)
    return re.sub(r"(user|org)_[A-Za-z0-9]{10,}", r"\1_hidden", text)[:300]


class ChatAPI:
    def __init__(self, key: str = "", url: str = "https://openrouter.ai/api/v1", tries: int = 4,
                 max_tokens: int = 3000, sleep=time.sleep, opener=urllib.request.urlopen):
        self.key, self.url = key, url.rstrip("/")
        self.tries, self.max_tokens, self.sleep, self.opener = tries, max_tokens, sleep, opener

    def ask(self, model: str, system: str, prompt: str) -> Reply:
        body = json.dumps({
            "model": model, "max_tokens": self.max_tokens, "temperature": 0, "usage": {"include": True},
            "messages": ([{"role": "system", "content": system}] if system else [])
            + [{"role": "user", "content": prompt}]}).encode()
        headers = {"Content-Type": "application/json", "X-Title": "ai-test-bench"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        problem = ""
        for attempt in range(self.tries):
            if attempt:
                self.sleep(5 * 2 ** (attempt - 1))
            start = time.monotonic()
            try:
                with self.opener(urllib.request.Request(f"{self.url}/chat/completions", body, headers),
                                 timeout=120) as r:
                    data = json.loads(r.read())
                if data.get("choices"):
                    use = data.get("usage") or {}
                    return Reply(data["choices"][0]["message"].get("content") or "",
                                 time.monotonic() - start, use.get("prompt_tokens") or 0,
                                 use.get("completion_tokens") or 0, use.get("cost"))
                problem = hide_ids(str(data.get("error", "empty reply")))
            except urllib.error.HTTPError as e:
                problem = hide_ids(f"HTTP {e.code}: {e.read().decode(errors='replace')}")
                if e.code in (401, 402, 403) or "per-day" in problem:
                    raise Stop(problem) from None
                if e.code in (400, 404, 422):
                    raise CallFailed(problem) from None
            except (OSError, ValueError, KeyError) as e:
                problem = hide_ids(f"{type(e).__name__}: {e}")
        raise CallFailed(problem)


class Practice:
    """Made-up models for trying the tool without a key. Their scores mean nothing."""

    def __init__(self, answers: dict[str, str]):
        self.answers = answers

    def ask(self, model: str, system: str, prompt: str) -> Reply:
        import hashlib
        luck = int(hashlib.sha256(f"{model}|{prompt}".encode()).hexdigest(), 16) % 100
        skill = {"practice-strong": 92, "practice-cheap": 78}.get(model, 60)
        right = next((a for q, a in self.answers.items() if f"Question: {q}\n" in prompt), "?")
        cost = {"practice-strong": 0.004, "practice-cheap": 0.0003}.get(model, 0.001)
        return Reply(f"Answer: {right if luck < skill else 'not sure'}", 0.5 + luck / 50, 200, 40, cost)
