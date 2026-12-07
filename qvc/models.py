"""Model providers for the agent harness: Ollama (local), OpenAI, Azure OpenAI, Anthropic, Google Gemini and any
OpenAI-compatible server. One setting picks the provider and model; the supervisor, the sub-agents and the document
analysis all use the same model. Settings come from the screen (saved to data/settings.json on this machine) or
from environment variables."""
from __future__ import annotations

import json
import os
import threading
import urllib.request
from pathlib import Path

DATA = Path(os.environ.get("QVC_DATA", Path(__file__).resolve().parent.parent / "data"))
FILE = DATA / "settings.json"

PROVIDERS = {
    "ollama": {"label": "Ollama (local, private)", "model": "gemma4:e4b-it-qat", "key_env": None,
               "base_url": "http://localhost:11434", "local": True},
    "openai": {"label": "OpenAI", "model": "gpt-4.1-mini", "key_env": "OPENAI_API_KEY", "base_url": "", "local": False},
    "azure_openai": {"label": "Azure OpenAI", "model": "", "key_env": "AZURE_OPENAI_API_KEY", "base_url": "",
                     "local": False},
    "anthropic": {"label": "Anthropic Claude", "model": "claude-sonnet-5-5", "key_env": "ANTHROPIC_API_KEY",
                  "base_url": "", "local": False},
    "google_genai": {"label": "Google Gemini", "model": "gemini-2.5-flash", "key_env": "GOOGLE_API_KEY",
                     "base_url": "", "local": False},
    "openai_compatible": {"label": "OpenAI-compatible server (vLLM, LM Studio…)", "model": "", "key_env": None,
                          "base_url": "http://localhost:8000/v1", "local": True},
}
_lock = threading.Lock()


def _env_default() -> dict:
    provider = os.environ.get("QVC_PROVIDER", "ollama")
    p = PROVIDERS.get(provider, PROVIDERS["ollama"])
    base = os.environ.get("QVC_BASE_URL") or (os.environ.get("QVC_OLLAMA_URL") if provider == "ollama" else "") or p["base_url"]
    return {"provider": provider, "model": os.environ.get("QVC_MODEL") or p["model"], "base_url": base,
            "api_version": os.environ.get("OPENAI_API_VERSION", "2024-10-21"), "api_key": ""}


def current() -> dict:
    s = _env_default()
    if FILE.exists():
        try:
            s.update({k: v for k, v in json.loads(FILE.read_text(encoding="utf-8")).items() if k in s})
        except (OSError, ValueError):
            pass
    return s


def api_key(s: dict) -> str:
    env = PROVIDERS.get(s["provider"], {}).get("key_env")
    return s.get("api_key") or (os.environ.get(env, "") if env else "")


def public(s: dict | None = None) -> dict:
    s = s or current()
    p = PROVIDERS.get(s["provider"], PROVIDERS["ollama"])
    return {"provider": s["provider"], "label": p["label"], "model": s["model"], "base_url": s["base_url"],
            "api_version": s["api_version"], "has_key": bool(api_key(s)), "local": p["local"],
            "providers": {k: {"label": v["label"], "model": v["model"], "base_url": v["base_url"],
                              "needs_key": bool(v["key_env"]), "local": v["local"]} for k, v in PROVIDERS.items()}}


def save(update: dict) -> dict:
    s = current()
    if update.get("provider") not in PROVIDERS:
        raise ValueError("unknown provider")
    if update["provider"] != s["provider"]:
        s["api_key"] = ""  # never carry a key or an endpoint across providers
        s["base_url"] = PROVIDERS[update["provider"]]["base_url"]
    for k in ("provider", "model", "base_url", "api_version"):
        if k in update and update[k] is not None:
            s[k] = str(update[k]).strip()
    if update.get("api_key"):
        s["api_key"] = str(update["api_key"]).strip()
    if not s["model"]:
        raise ValueError("model is required (for Azure OpenAI: your deployment name)")
    if s["provider"] == "azure_openai" and not s["base_url"]:
        raise ValueError("Azure OpenAI needs the endpoint, e.g. https://<resource>.openai.azure.com")
    with _lock:
        DATA.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(s), encoding="utf-8")
        try:
            os.chmod(FILE, 0o600)
        except OSError:
            pass
    return public(s)


def status(s: dict | None = None) -> dict:
    """Is the configured model usable? Ollama is pinged; hosted providers need a key (no paid call here)."""
    s = s or current()
    p = PROVIDERS.get(s["provider"], PROVIDERS["ollama"])
    if s["provider"] == "ollama":
        try:
            with urllib.request.urlopen(f"{s['base_url'].rstrip('/')}/api/tags", timeout=2) as r:
                names = [m.get("name", "") for m in json.load(r).get("models", [])]
            ok = any(n == s["model"] or n.startswith(s["model"]) for n in names)
            return {"ready": ok, "reason": "" if ok else f"model {s['model']} is not pulled (ollama pull {s['model']})"}
        except Exception:  # noqa: BLE001
            return {"ready": False, "reason": f"Ollama is not reachable at {s['base_url']}"}
    if p["key_env"] and not api_key(s):
        return {"ready": False, "reason": f"no API key for {p['label']}"}
    if s["provider"] in ("azure_openai", "openai_compatible") and not s["base_url"]:
        return {"ready": False, "reason": "endpoint URL missing"}
    return {"ready": True, "reason": ""}


def chat_model(s: dict | None = None, temperature: float = 0):
    """The LangChain chat model for the configured provider (lazy imports: only the chosen SDK is needed)."""
    from langchain.chat_models import init_chat_model

    s = s or current()
    prov, key = s["provider"], api_key(s)
    # Newer hosted models (Claude 5.x, OpenAI reasoning models) reject a custom temperature: keep their default.
    kw: dict = {"temperature": temperature} if prov in ("ollama", "openai_compatible", "google_genai") else {}
    # Long runs: generous timeouts and automatic retries on rate limits / transient errors (hosted providers)
    timeout = float(os.environ.get("QVC_LLM_TIMEOUT", "600"))
    retries = int(os.environ.get("QVC_LLM_RETRIES", "6"))
    if prov in ("openai", "azure_openai", "openai_compatible", "anthropic"):
        kw.update(timeout=timeout, max_retries=retries)
    elif prov == "google_genai":
        kw.update(timeout=timeout, max_retries=retries)
    if prov == "ollama":
        kw["base_url"] = s["base_url"]
        kw["client_kwargs"] = {"timeout": timeout}
        kw["keep_alive"] = os.environ.get("QVC_OLLAMA_KEEP_ALIVE", "30m")
    elif prov == "azure_openai":
        kw.update(azure_endpoint=s["base_url"], azure_deployment=s["model"], api_version=s["api_version"], api_key=key)
    elif prov == "google_genai":
        kw["google_api_key"] = key
    elif prov == "openai_compatible":
        kw.update(base_url=s["base_url"], api_key=key or "not-needed")
        prov = "openai"
    else:
        kw["api_key"] = key
        if s.get("base_url"):
            kw["base_url"] = s["base_url"]
    return init_chat_model(s["model"], model_provider=prov, **kw)


def test(s: dict | None = None) -> str:
    """One tiny call to prove the settings work."""
    m = chat_model(s)
    out = m.invoke("Reply with the single word: OK")
    text = out.content if isinstance(out.content, str) else str(out.content)
    return text.strip()[:80]
