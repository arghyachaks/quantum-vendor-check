"""Conversations: messages, the assessment they built, uploads. Saved as JSON under ./data/threads."""
from __future__ import annotations

import base64
import json
import os
import threading
import uuid
from pathlib import Path

from .assessment import now

DATA = Path(os.environ.get("QVC_DATA", Path(__file__).resolve().parent.parent / "data")) / "threads"
_lock = threading.Lock()
_mem: dict[str, dict] = {}


def _path(tid: str) -> Path:
    return DATA / f"{Path(tid).name}.json"


def create() -> dict:
    t = {"id": uuid.uuid4().hex[:12], "created": now(), "title": "New conversation", "messages": [],
         "uploads": [], "assessment": None, "pending": None, "seed_calls": {}}
    save(t)
    return t


def get(tid: str) -> dict | None:
    if tid in _mem:
        return _mem[tid]
    p = _path(tid)
    if not p.exists():
        return None
    t = json.loads(p.read_text(encoding="utf-8"))
    t["uploads"] = [(n, base64.b64decode(b)) for n, b in t.get("uploads", [])]
    a = t.get("assessment")
    if a:
        a["files"] = [(n, base64.b64decode(b)) for n, b in a.get("files", [])]
    t["pending"] = None if t.get("pending") and not t["pending"].get("fallback") else t.get("pending")
    _mem[tid] = t
    return t


def save(t: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    with _lock:
        _mem[t["id"]] = t
        d = dict(t)
        d["uploads"] = [(n, base64.b64encode(b).decode()) for n, b in t.get("uploads", [])]
        if t.get("assessment"):
            a = dict(t["assessment"])
            a["files"] = [(n, base64.b64encode(b).decode()) for n, b in a.get("files", [])]
            d["assessment"] = a
        tmp = _path(t["id"]).with_suffix(".tmp")
        tmp.write_text(json.dumps(d, default=str), encoding="utf-8")
        tmp.replace(_path(t["id"]))


def listing() -> list[dict]:
    out = []
    if DATA.exists():
        for p in sorted(DATA.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:50]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            sc = (d.get("assessment") or {}).get("score") or {}
            out.append({"id": d["id"], "title": d.get("title"), "created": d.get("created"),
                        "score": sc.get("score"), "grade": sc.get("grade")})
    return out
