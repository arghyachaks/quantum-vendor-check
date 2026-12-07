"""Any-LLM client through the OpenAI-compatible chat API (OpenAI, Azure, Anthropic, Gemini, Ollama, vLLM).

Without configuration the tool runs in 'offline' mode: rule-based agents, no model calls.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request


class LLM:
    """Document analysis model. Uses the configured provider through LangChain when it is installed (all providers);
    otherwise falls back to a plain OpenAI-compatible HTTP call (Ollama / local servers), e.g. in tests."""

    def __init__(self):
        ollama = os.environ.get("QVC_OLLAMA_URL", "").rstrip("/")
        self.base_url = (os.environ.get("QVC_LLM_BASE_URL") or (ollama + "/v1" if ollama else "")).rstrip("/")
        self.api_key = os.environ.get("QVC_LLM_API_KEY", "")
        self.model = os.environ.get("QVC_LLM_MODEL") or (os.environ.get("QVC_MODEL", "") if ollama else "")
        self.lc = None
        if not os.environ.get("QVC_LLM_BASE_URL"):
            try:
                from . import models
                st = models.current()
                if models.status(st)["ready"]:
                    import langchain.chat_models  # noqa: F401
                    self.lc, self.model, self.base_url = st, st["model"], st["provider"]
            except ImportError:
                pass
        if os.environ.get("QVC_DOC_LLM", "1") == "0":
            self.base_url, self.lc = "", None
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.model)

    def describe(self) -> str:
        return f"{self.model} @ {self.base_url}" if self.enabled else "offline (rule-based agents, no LLM)"

    def chat_json(self, system: str, user: str, timeout: float | None = None) -> dict:
        """One JSON answer, retried with back-off: long runs survive rate limits, restarts of Ollama and bad JSON."""
        tries = max(1, int(os.environ.get("QVC_LLM_RETRIES", "4")))
        timeout = timeout or float(os.environ.get("QVC_LLM_TIMEOUT", "600"))
        for n in range(tries):
            try:
                return self._chat_json(system, user, timeout)
            except Exception:  # noqa: BLE001
                if n == tries - 1:
                    raise
                time.sleep(min(60, 2 ** (n + 1)))
        raise RuntimeError("unreachable")

    def _chat_json(self, system: str, user: str, timeout: float) -> dict:
        if self.lc is not None:
            from . import models
            out = models.chat_model(self.lc).invoke([("system", system), ("user", user)])
            u = getattr(out, "usage_metadata", None) or {}
            self.usage["calls"] += 1
            self.usage["prompt_tokens"] += u.get("input_tokens", 0)
            self.usage["completion_tokens"] += u.get("output_tokens", 0)
            text = out.content if isinstance(out.content, str) else "".join(
                p.get("text", "") if isinstance(p, dict) else str(p) for p in out.content)
            return parse_json(text)
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
            headers["api-key"] = self.api_key  # Azure OpenAI
        req = urllib.request.Request(f"{self.base_url}/chat/completions", json.dumps(body).encode(), headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        u = data.get("usage") or {}
        self.usage["calls"] += 1
        self.usage["prompt_tokens"] += u.get("prompt_tokens", 0)
        self.usage["completion_tokens"] += u.get("completion_tokens", 0)
        return parse_json(data["choices"][0]["message"]["content"])


def parse_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start = text.find("{")
    end = text.rfind("}")
    return json.loads(text[start:end + 1])
