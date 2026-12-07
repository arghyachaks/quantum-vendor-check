"""Long-running harness: a run continues without its browser, can be re-attached and replayed, and stopped."""
import json
import os
import tempfile
import threading
import time
import urllib.request

os.environ.setdefault("QVC_DATA", tempfile.mkdtemp())
os.environ["QVC_OLLAMA_URL"] = "http://127.0.0.1:9"
os.environ["QVC_DOC_LLM"] = "0"

from http.server import ThreadingHTTPServer  # noqa: E402

from qvc import runs, threads  # noqa: E402
from qvc.server import Handler  # noqa: E402


def _slow_work(n, delay):
    def work(run):
        for i in range(n):
            time.sleep(delay)
            yield {"type": "thinking", "text": f"step {i}"}
        yield {"type": "answer", "text": "finished"}
    return work


def test_run_survives_disconnect_and_replays():
    t = threads.create()
    seen = []
    r = runs.start(t, "chat", _slow_work(5, 0.05), lambda run, ev: seen.append(ev["type"]), lambda run, st: None)
    first = next(r.follow(0))          # a client attaches, reads one event, and goes away
    assert first["seq"] == 0
    while r.active:
        time.sleep(0.02)
    assert r.status == "done" and seen[-1] == "answer"
    replay = list(r.follow(3))         # a second client re-attaches from event 3
    assert [e["seq"] for e in replay] == [3, 4, 5] and replay[-1]["text"] == "finished"
    assert [e["seq"] for e in runs.replay(r.id, 4)] == [4, 5]   # from the log on disk (after a restart)


def test_stop_and_one_run_per_conversation():
    t = threads.create()
    r = runs.start(t, "chat", _slow_work(200, 0.02), lambda run, ev: None, lambda run, st: None)
    try:
        runs.start(t, "chat", _slow_work(1, 0), lambda run, ev: None, lambda run, st: None)
        raise AssertionError("second run must be refused")
    except ValueError:
        pass
    time.sleep(0.1)
    assert runs.stop(t["id"])
    while r.active:
        time.sleep(0.02)
    assert r.status == "cancelled" and r.events[-1]["type"] == "error"


def test_heartbeat_while_idle(monkeypatch):
    monkeypatch.setattr(runs, "HEARTBEAT", 0.05)
    t = threads.create()
    r = runs.start(t, "chat", _slow_work(1, 0.3), lambda run, ev: None, lambda run, st: None)
    evs = list(r.follow(0))
    assert any(e["type"] == "heartbeat" for e in evs) and evs[-1]["type"] == "answer"


def test_http_reattach_and_recover_after_restart():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        tid = json.loads(urllib.request.urlopen(urllib.request.Request(base + "/api/threads", b"{}", method="POST")).read())["id"]
        req = urllib.request.Request(f"{base}/api/threads/{tid}/chat", json.dumps({"prompt": "Run the sample assessment"}).encode(),
                                     {"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req) as r:
            r.readline()               # attached, then hang up immediately
        for _ in range(200):
            t = json.loads(urllib.request.urlopen(f"{base}/api/threads/{tid}").read())
            if not t["run"]:
                break
            time.sleep(0.05)
        msg = t["messages"][-1]
        assert msg["running"] is False and t["assessment"]["score"] is not None   # finished without the browser
        raw = urllib.request.urlopen(f"{base}/api/threads/{tid}/runs/{msg['run']}/events?after=0").read().decode()
        assert any(json.loads(x)["type"] == "paused" for x in raw.splitlines())
        # simulate a restart in the middle of a turn
        tt = threads.get(tid)
        tt["messages"][-1]["running"] = True
        threads.save(tt)
        assert runs.recover() >= 1 and threads.get(tid)["messages"][-1]["interrupted"]
    finally:
        httpd.shutdown()


def test_nudge_names_the_next_concrete_step():
    from qvc import agent, assessment as A
    t = {"assessment": A.sample()}
    assert 'phase="locate"' in agent._next_nudge(t)
    A.review(t["assessment"], "locate")
    assert 'phase="assess"' in agent._next_nudge(t)
    for p in ("assess", "triage", "implement", "communicate"):
        A.review(t["assessment"], p)
    assert "compare_claims_with_scan" in agent._next_nudge(t)
    A.score(t["assessment"])
    assert "submit_follow_up_email" in agent._next_nudge(t)


def test_model_label_credits_model_and_rules():
    from qvc.server import model_label
    assert model_label("", "gemma4:e4b-it-qat") == "gemma4:e4b-it-qat"
    assert model_label("gemma4:e4b-it-qat", "built-in rules (finishing)") == "gemma4:e4b-it-qat + built-in rules"
    assert model_label("gemma4:e4b-it-qat + built-in rules", "rule-based (no local model)") == "gemma4:e4b-it-qat + built-in rules"
    assert model_label("", "rule-based (no local model)") == "rule-based (no local model)"
