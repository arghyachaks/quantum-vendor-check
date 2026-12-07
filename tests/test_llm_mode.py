"""LLM mode against a fake OpenAI-compatible endpoint: answers must keep only verifiable evidence."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from qvc.doc_agent import answer_phase
from qvc.documents import Index, Passage
from qvc.llm import LLM


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.headers["Authorization"] == "Bearer k"
        assert "QUESTIONS" in req["messages"][1]["content"]
        content = json.dumps({"answers": {
            "Q1": {"status": "answered", "answer": "Hybrid ML-KEM is enabled.", "evidence": [{"ref": "P1", "quote": "hybrid ML-KEM"}]},
            "Q2": {"status": "answered", "answer": "Made up", "evidence": [{"ref": "P99", "quote": "invented"}]}}})
        body = json.dumps({"choices": [{"message": {"content": "```json\n" + content + "\n```"}}],
                           "usage": {"prompt_tokens": 10, "completion_tokens": 5}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def test_llm_answers_and_drops_unverifiable_evidence(monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("QVC_LLM_BASE_URL", f"http://127.0.0.1:{srv.server_address[1]}/v1")
    monkeypatch.setenv("QVC_LLM_API_KEY", "k")
    monkeypatch.setenv("QVC_LLM_MODEL", "fake")
    monkeypatch.delenv("QVC_DOC_LLM", raising=False)
    llm = LLM()
    phase = {"name": "T", "questions": [
        {"id": "Q1", "text": "Do you support hybrid?", "keywords": ["hybrid", "ml-kem"]},
        {"id": "Q2", "text": "Firmware?", "keywords": ["firmware"]}]}
    idx = Index([Passage("doc.md", 1, "We enable hybrid ML-KEM key exchange on all APIs.")])
    out = answer_phase(phase, idx, llm)
    srv.shutdown()
    assert out["Q1"]["status"] == "answered" and out["Q1"]["evidence"][0]["ref"] == "doc.md, p.1"
    assert out["Q2"]["status"] == "partial" and out["Q2"]["evidence"] == []  # invented evidence rejected
    assert llm.usage["calls"] == 1
