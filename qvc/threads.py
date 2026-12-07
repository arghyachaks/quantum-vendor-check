"""Conversations: messages, the assessment they built, uploads.

A conversation is saved as JSON under ./data/threads; uploaded documents are stored as files under
./data/files/<conversation>/ (never inside the JSON), so large documents do not slow every save.
"""
from __future__ import annotations

import base64
import json
import os
import threading
import uuid
from pathlib import Path

from .assessment import now

BASE = Path(os.environ.get("QVC_DATA", Path(__file__).resolve().parent.parent / "data"))
DATA = BASE / "threads"
FILES = BASE / "files"
_lock = threading.RLock()
_mem: dict[str, dict] = {}


def _path(tid: str) -> Path:
    return DATA / f"{Path(tid).name}.json"


def create() -> dict:
    t = {"id": uuid.uuid4().hex[:12], "created": now(), "title": "New conversation", "messages": [],
         "uploads": [], "assessment": None, "pending": None, "seed_calls": {}}
    save(t)
    return t


def safe_name(name: str) -> str:
    name = Path(name.replace("\\", "/")).name.strip().replace("\x00", "")
    return name[:180] or "document"


def store_upload(t: dict, name: str, data: bytes | None = None, src: Path | None = None) -> dict:
    """Write an uploaded document to disk and register it on the conversation (and on an unfinished assessment)."""
    name = safe_name(name)
    d = FILES / Path(t["id"]).name
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    if src is not None:
        os.replace(src, p)
    else:
        p.write_bytes(data or b"")
    f = {"name": name, "path": str(p), "size": p.stat().st_size}
    t["uploads"] = [u for u in t["uploads"] if u["name"] != name] + [f]
    a = t.get("assessment")
    if a and not a.get("score"):
        a["files"] = [x for x in a["files"] if x["name"] != name] + [dict(f)]
        a["documents"] = [x["name"] for x in a["files"]]
    return f


def _migrate(t: dict) -> None:
    """Older versions kept documents base64-encoded inside the JSON: move them to files."""
    ups = t.get("uploads") or []
    if ups and isinstance(ups[0], (list, tuple)):
        t["uploads"] = []
        for n, b in ups:
            store_upload(t, n, base64.b64decode(b))
    a = t.get("assessment")
    if a and a.get("files") and isinstance(a["files"][0], (list, tuple)):
        by = {u["name"]: u for u in t["uploads"]}
        files = []
        for n, b in a["files"]:
            if n not in by:
                d = FILES / t["id"] / "assessment"
                d.mkdir(parents=True, exist_ok=True)
                (d / safe_name(n)).write_bytes(base64.b64decode(b))
                by[n] = {"name": n, "path": str(d / safe_name(n)), "size": (d / safe_name(n)).stat().st_size}
            files.append(dict(by[n]))
        a["files"] = files


def get(tid: str) -> dict | None:
    with _lock:
        if tid in _mem:
            return _mem[tid]
        p = _path(tid)
        if not p.exists():
            return None
        t = json.loads(p.read_text(encoding="utf-8"))
        _migrate(t)
        t["pending"] = None if t.get("pending") and not t["pending"].get("fallback") else t.get("pending")
        _mem[tid] = t
        return t


def save(t: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    with _lock:
        _mem[t["id"]] = t
        tmp = _path(t["id"]).with_suffix(f".{threading.get_ident()}.tmp")
        for attempt in range(5):  # a background run may be changing the conversation while we write it
            try:
                text = json.dumps(t, default=str)
                break
            except RuntimeError:
                if attempt == 4:
                    raise
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(_path(t["id"]))


def all_ids() -> list[str]:
    return [p.stem for p in DATA.glob("*.json")] if DATA.exists() else []


def listing() -> list[dict]:
    out = []
    if DATA.exists():
        for p in sorted(DATA.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:100]:
            t = _mem.get(p.stem)
            if t is None:
                try:
                    t = json.loads(p.read_text(encoding="utf-8"))
                except Exception:  # noqa: BLE001
                    continue
            sc = (t.get("assessment") or {}).get("score") or {}
            running = bool(t.get("messages") and t["messages"][-1].get("running"))
            out.append({"id": t["id"], "title": t.get("title"), "created": t.get("created"),
                        "score": sc.get("score"), "grade": sc.get("grade"), "running": running})
    return out
