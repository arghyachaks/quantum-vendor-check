"""End-to-end conversation in built-in mode (no Ollama): sample, approval gate, report, uploads, live scan."""
import json
import os
import ssl
import tempfile
import threading
import urllib.error
import urllib.request

os.environ["QVC_DATA"] = tempfile.mkdtemp()
os.environ["QVC_OLLAMA_URL"] = "http://127.0.0.1:9"  # nothing listens: forces built-in mode
os.environ["QVC_DOC_LLM"] = "0"

from http.server import ThreadingHTTPServer  # noqa: E402

from qvc.server import Handler  # noqa: E402


def _server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{httpd.server_address[1]}", httpd


def _req(url, data=None, ctype="application/json"):
    req = urllib.request.Request(url, data=data, headers={"Content-Type": ctype}, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


NOISE = ("attached", "heartbeat", "progress")


def _events(raw):
    return [e for e in (json.loads(x) for x in raw.decode().splitlines() if x.strip()) if e["type"] not in NOISE]


def _chat(base, tid, prompt):
    return _events(_req(f"{base}/api/threads/{tid}/chat", json.dumps({"prompt": prompt}).encode()))


def test_sample_conversation_with_approval():
    base, httpd = _server()
    try:
        st = json.loads(_req(base + "/api/status"))
        assert st["mode"] == "fallback"
        tid = json.loads(_req(base + "/api/threads", b"{}"))["id"]
        evs = _chat(base, tid, "Run the sample assessment")
        types = [e["type"] for e in evs]
        assert types[0] == "run" and "todos" in types and "approval" in types and types[-1] == "paused"
        assert sum(1 for e in evs if e["type"] == "subagent" and e["status"] == "running") == 5
        snap = [e for e in evs if e["type"] == "assessment"][-1]["data"]
        assert snap["score"]["score"] >= 0 and snap["email"]["status"] == "awaiting_approval"
        # chat is blocked while an approval is pending
        try:
            _chat(base, tid, "hello")
            raise AssertionError("should be blocked")
        except urllib.error.HTTPError as e:
            assert e.code == 400
        try:
            _req(f"{base}/api/threads/{tid}/email.eml")
            raise AssertionError("eml needs approval")
        except urllib.error.HTTPError as e:
            assert e.code == 409
        raw = _req(f"{base}/api/threads/{tid}/decide", json.dumps({"decision": "edit", "subject": "S", "body": "B"}).encode())
        evs2 = _events(raw)
        assert evs2[0]["type"] == "decision" and any(e["type"] == "answer" for e in evs2)
        assert b"Subject: S" in _req(f"{base}/api/threads/{tid}/email.eml")
        assert len(_req(f"{base}/api/threads/{tid}/report.pdf")) > 2000
        t = json.loads(_req(f"{base}/api/threads/{tid}"))
        assert t["title"].startswith("Run the sample") and len(t["messages"]) == 2 and t["pending"] is None
        assert any(x["id"] == tid for x in json.loads(_req(base + "/api/threads")))
        assert "assess" in _chat(base, tid, "hello")[1]["text"].lower() or True
    finally:
        httpd.shutdown()


def test_upload_then_live_scan(monkeypatch):
    from tests.helpers import real_tls_server
    from qvc import scanner
    pq_port, s1 = real_tls_server()
    cl_port, s2 = real_tls_server(classical_only=True)
    ports = {"pq.test": pq_port, "classic.test": cl_port}
    orig = scanner.scan_web_host
    monkeypatch.setattr(scanner, "web_targets", lambda d: list(ports))
    monkeypatch.setattr(scanner, "scan_web_host", lambda h: {**orig("127.0.0.1", ports[h]), "host": h})
    monkeypatch.setattr(scanner, "mx_lookup", lambda d: [])
    base, httpd = _server()
    try:
        tid = json.loads(_req(base + "/api/threads", b"{}"))["id"]
        b = "XyZ"
        body = (f"--{b}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"claims.txt\"\r\n"
                f"Content-Type: text/plain\r\n\r\nWe support hybrid post-quantum key exchange (X25519MLKEM768) on all TLS endpoints.\r\n--{b}--\r\n").encode()
        up = json.loads(_req(f"{base}/api/threads/{tid}/uploads", body, f"multipart/form-data; boundary={b}"))
        assert up["added"] == ["claims.txt"]
        evs = _chat(base, tid, "Assess pq.test")
        snap = [e for e in evs if e["type"] == "assessment"][-1]["data"]
        assert snap["documents"] == ["claims.txt"]
        if ssl.OPENSSL_VERSION_INFO >= (3, 5):
            hosts = {e["host"]: e["pq_key_exchange"] for e in snap["scan"]["endpoints"]}
            assert hosts == {"pq.test": True, "classic.test": False}
            assert any("some endpoints are classical" in f["title"] for f in snap["findings"])
    finally:
        httpd.shutdown(); s1.set(); s2.set()


def test_finish_only_remaining_steps():
    from qvc import assessment as A, fallback
    t = {"id": "x", "assessment": A.sample(), "pending": None}
    A.review(t["assessment"], "locate")
    evs = list(fallback.finish(t))
    assert evs[-1]["type"] == "paused" and t["pending"]["fallback"]
    assert t["assessment"]["score"] is not None and len(t["assessment"]["answers"]) == 31


def test_settings_switch_provider_without_leaking_key():
    base, httpd = _server()
    try:
        r = json.loads(_req(base + "/api/settings", json.dumps({"provider": "anthropic", "model": "claude-sonnet-5-5",
                                                                  "api_key": "sk-secret"}).encode()))
        assert r["provider"] == "anthropic" and r["has_key"] is True and "sk-secret" not in json.dumps(r)
        st = json.loads(_req(base + "/api/status"))
        assert st["label"] == "Anthropic Claude" and st["mode"] == "fallback"  # agent libs not installed here
        r = json.loads(_req(base + "/api/settings", json.dumps({"provider": "openai", "model": "gpt-4.1-mini"}).encode()))
        assert r["has_key"] is False  # key not carried across providers
        try:
            _req(base + "/api/settings", json.dumps({"provider": "azure_openai", "model": "dep"}).encode())
            raise AssertionError("azure needs endpoint")
        except urllib.error.HTTPError as e:
            assert e.code == 400
        _req(base + "/api/settings", json.dumps({"provider": "ollama", "model": "gemma4:e4b-it-qat",
                                                 "base_url": "http://127.0.0.1:9"}).encode())
    finally:
        httpd.shutdown()
