"""HTTP server (Python standard library): conversation API with NDJSON streaming, and the web app."""
from __future__ import annotations

import json
import mimetypes
import os
import re
import traceback
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import __version__
from . import assessment as A
from . import fallback, threads
from .report import eml_bytes, pdf_bytes

ROOT = Path(__file__).resolve().parent.parent
DIST = Path(os.environ.get("QVC_WEB", ROOT / "web" / "dist"))
MAX_UPLOAD = 25 * 1024 * 1024
DOMAIN = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
DOC_EXT = (".pdf", ".docx", ".txt", ".md", ".html", ".htm")


def clean_domains(raw: str) -> list[str]:
    out = []
    for d in re.split(r"[,\s]+", raw or ""):
        d = d.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        if d and DOMAIN.match(d):
            out.append(d)
    return list(dict.fromkeys(out))[:5]


def engine() -> dict:
    from . import agent, models
    pub = models.public()
    st = models.status()
    da = agent.deepagents_available()
    reason = st["reason"] if not st["ready"] else ("" if da else "agent libraries are not installed")
    return {"provider": pub["provider"], "label": pub["label"], "model": pub["model"], "local": pub["local"],
            "ready": st["ready"], "deepagents": da, "reason": reason,
            "mode": "agent" if (st["ready"] and da) else "fallback"}


class Handler(BaseHTTPRequestHandler):
    server_version = f"QuantumVendorCheck/{__version__}"

    def log_message(self, fmt, *args):
        if os.environ.get("QVC_DEBUG"):
            super().log_message(fmt, *args)

    def _send(self, code, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, default=str).encode(), "application/json")

    def _err(self, code, msg):
        self._json({"error": msg}, code)

    def _body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            raise ValueError("upload too large (max 25 MB)")
        return self.rfile.read(n)

    def _thread(self, tid):
        t = threads.get(tid)
        if not t:
            self._err(404, "conversation not found")
        return t

    # ---------------- GET ----------------
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/status":
            return self._json({"version": __version__, **engine()})
        if path == "/api/settings":
            from . import models
            return self._json(models.public())
        if path == "/api/threads":
            return self._json(threads.listing())
        m = re.match(r"^/api/threads/([\w-]+)(/[\w.]+)?$", path)
        if m:
            t = self._thread(m.group(1))
            if not t:
                return
            sub = m.group(2) or ""
            a = t.get("assessment")
            if sub == "":
                return self._json({"id": t["id"], "title": t["title"], "messages": t["messages"],
                                   "uploads": [n for n, _ in t["uploads"]], "assessment": A.snapshot(a),
                                   "pending": t.get("pending")})
            if sub == "/report.pdf":
                if not a or not a.get("score"):
                    return self._err(409, "the report is not ready yet")
                try:
                    return self._send(200, pdf_bytes(a), "application/pdf",
                                      {"Content-Disposition": f'attachment; filename="pqc-readiness-{a["id"]}.pdf"'})
                except RuntimeError as exc:
                    return self._err(501, str(exc))
            if sub == "/email.eml":
                if not a or not a.get("email") or a["email"]["status"] != "approved":
                    return self._err(409, "the email must be approved first")
                return self._send(200, eml_bytes(a), "message/rfc822",
                                  {"Content-Disposition": f'attachment; filename="pqc-follow-up-{a["id"]}.eml"'})
            return self._err(404, "not found")
        if path.startswith("/api/"):
            return self._err(404, "not found")
        return self._static(path)

    # ---------------- POST ----------------
    def do_POST(self):
        path = urlparse(self.path).path
        try:
            if path == "/api/threads":
                t = threads.create()
                return self._json({"id": t["id"]}, 201)
            if path in ("/api/settings", "/api/settings/test"):
                from . import models
                data = json.loads(self._body() or b"{}")
                if path == "/api/settings":
                    return self._json(models.save(data))
                s = {**models.current(), **{k: v for k, v in data.items() if v not in (None, "")}}
                if data.get("provider") and data["provider"] != models.current()["provider"] and not data.get("api_key"):
                    s["api_key"] = ""
                try:
                    return self._json({"ok": True, "reply": models.test(s)})
                except ImportError as exc:
                    return self._json({"ok": False, "error": f"provider library missing: {exc}"})
                except Exception as exc:  # noqa: BLE001 - show the provider's message to the person
                    return self._json({"ok": False, "error": f"{exc.__class__.__name__}: {str(exc)[:300]}"})
            m = re.match(r"^/api/threads/([\w-]+)/(uploads|chat|decide)$", path)
            if not m:
                return self._err(404, "not found")
            t = self._thread(m.group(1))
            if not t:
                return
            if m.group(2) == "uploads":
                return self._uploads(t)
            data = json.loads(self._body() or b"{}")
            if m.group(2) == "chat":
                prompt = str(data.get("prompt", "")).strip()[:4000]
                if not prompt:
                    raise ValueError("empty message")
                if t.get("pending"):
                    raise ValueError("an approval is waiting: approve, edit or reject the email first")
                return self._stream(t, prompt=prompt)
            decision = data.get("decision")
            if decision not in ("approve", "edit", "reject"):
                raise ValueError("decision must be approve, edit or reject")
            if not t.get("pending"):
                raise ValueError("nothing is waiting for a decision")
            return self._stream(t, decision=data)
        except ValueError as exc:
            return self._err(400, str(exc))

    def _uploads(self, t):
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            raise ValueError("expected multipart/form-data")
        msg = BytesParser(policy=HTTP).parsebytes(b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + self._body())
        added = []
        for part in msg.iter_parts():
            fname = part.get_filename()
            if fname and Path(fname).suffix.lower() in DOC_EXT:
                name = Path(fname).name
                data = part.get_payload(decode=True) or b""
                t["uploads"] = [u for u in t["uploads"] if u[0] != name] + [(name, data)]
                a = t.get("assessment")
                if a and not a.get("score"):
                    a["files"] = [f for f in a["files"] if f[0] != name] + [(name, data)]
                    a["documents"] = [f[0] for f in a["files"]]
                added.append(name)
        threads.save(t)
        return self._json({"added": added, "uploads": [n for n, _ in t["uploads"]]})

    def _stream(self, t: dict, prompt: str | None = None, decision: dict | None = None):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        events: list[dict] = []

        def emit(ev: dict):
            if ev.get("type") != "token":
                events.append(ev)
            self.wfile.write((json.dumps(ev, default=str) + "\n").encode())
            self.wfile.flush()

        if prompt is not None:
            t["messages"].append({"role": "user", "text": prompt})
            if t["title"] == "New conversation":
                t["title"] = prompt[:70]
        else:
            emit({"type": "decision", "decision": decision["decision"], "by": "you", "comment": decision.get("comment")})
        try:
            for ev in self._events(t, prompt, decision):
                emit(ev)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            try:
                emit({"type": "error", "message": f"{exc.__class__.__name__}: {exc}"})
            except (BrokenPipeError, ConnectionResetError):
                pass
        answer = next((e["text"] for e in reversed(events) if e["type"] == "answer"), "")
        run_ev = next((e for e in events if e["type"] in ("run", "resume")), None)
        if t.get("assessment") and run_ev:
            t["assessment"]["model"] = run_ev.get("model", "")
        if prompt is not None:
            t["messages"].append({"role": "assistant", "text": answer, "events": events})
        elif t["messages"]:
            last = t["messages"][-1]
            last["events"] = last.get("events", []) + events
            last["text"] = answer or last.get("text", "")
        threads.save(t)

    def _events(self, t, prompt, decision):
        eng = engine()
        use_agent = eng["mode"] == "agent" and not (t.get("pending") or {}).get("fallback")
        if decision is not None:
            if decision["decision"] == "reject" and t.get("assessment"):
                A.decide_email(t["assessment"], "reject")
            if use_agent:
                from . import agent
                inputs = agent.resume_input(t, decision["decision"], decision.get("subject", ""),
                                            decision.get("body", ""), decision.get("comment", ""))
                yield from agent.run(t, inputs)
            else:
                yield from fallback.decide(t, decision["decision"], decision.get("subject", ""), decision.get("body", ""))
            return
        if use_agent:
            from . import agent
            got_answer = False
            try:
                for ev in agent.run(t, {"messages": [{"role": "user", "content": prompt}]}):
                    got_answer = got_answer or ev["type"] in ("answer", "paused")
                    yield ev
                return
            except Exception as exc:  # noqa: BLE001 - fall back so the person still gets a result
                traceback.print_exc()
                yield {"type": "error", "message": f"The agent stopped ({exc.__class__.__name__}: {str(exc)[:200]}). "
                                                   "Continuing with built-in rules."}
                if got_answer:
                    return
                a = t.get("assessment")
                if a and (a.get("score") is None or (a.get("email") or {}).get("status") == "awaiting_approval"):
                    yield from fallback.finish(t)
                    return
        yield from fallback.run(t, prompt)

    def _static(self, path: str):
        rel = path.lstrip("/") or "index.html"
        p = (DIST / rel).resolve()
        if DIST.resolve() not in p.parents or not p.is_file():
            p = DIST / "index.html"  # single-page app
            if not p.is_file():
                return self._send(200, b"<h1>Web app not built</h1><p>Run: cd frontend && npm install && npm run build</p>",
                                  "text/html; charset=utf-8")
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        cache = {"Cache-Control": "public, max-age=31536000, immutable"} if "/assets/" in str(p) else {}
        self._send(200, p.read_bytes(), ctype + ("; charset=utf-8" if ctype.startswith("text") or "javascript" in ctype else ""), cache)


def serve(host: str = "127.0.0.1", port: int = 8090) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    e = engine()
    print(f"Quantum Vendor Check {__version__}\n  open   http://localhost:{port}\n"
          f"  agent  {'Deep Agent on ' + e['label'] + ' / ' + e['model'] if e['mode'] == 'agent' else 'built-in rules (' + e['reason'] + ')'}\n"
          "  stop   Ctrl+C")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
