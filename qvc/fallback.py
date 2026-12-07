"""Rule-based conversation when no local model is available. Same event protocol as the agent, so the screen
looks and behaves the same; it understands 'assess <domain>', 'sample', and simple questions."""
from __future__ import annotations

import re
import time
import uuid
from collections.abc import Iterator

from . import assessment as A

DOMAIN = re.compile(r"\b((?:[a-z0-9-]+\.)+[a-z]{2,63})\b", re.I)


def _task(name: str, fn, args: dict, agent: str = "supervisor") -> Iterator[dict]:
    tid = uuid.uuid4().hex[:8]
    yield {"type": "task", "id": tid, "name": name, "args": args, "agent": agent, "status": "running"}
    try:
        out = fn()
        yield {"type": "task", "id": tid, "status": "done", "summary": out[:280]}
    except Exception as exc:  # noqa: BLE001
        yield {"type": "task", "id": tid, "status": "error", "summary": str(exc)[:280]}


def run(thread: dict, prompt: str) -> Iterator[dict]:
    t0 = time.monotonic()
    yield {"type": "run", "id": thread["id"], "model": "rule-based (no local model)", "provider": "built-in", "local": True}
    low = prompt.lower()
    domains = [d.lower() for d in DOMAIN.findall(prompt) if not d.lower().endswith((".pdf", ".docx", ".md", ".txt"))]
    want_sample = any(w in low for w in ("sample", "demo", "northwind", "example", "acme cloud"))
    thread["_sample"] = "acme" if any(w in low for w in ("large", "multi-format", "multiformat", "acme")) else "northwind"
    if want_sample or domains or (thread.get("uploads") and any(w in low for w in ("assess", "check", "review"))):
        yield from _assess(thread, prompt, domains, want_sample)
    else:
        a = thread.get("assessment")
        text = (A.summary(a) + "\n\nFor free-form questions, start Ollama with the model shown at the top; "
                "I am running on built-in rules right now.") if a else (
            "I can assess a vendor's post-quantum readiness. Try: \"Assess cloudflare.com\", attach the vendor's "
            "documents with the paperclip, or say \"Run the sample\".")
        yield {"type": "answer", "text": text}
    yield {"type": "usage", "tokensIn": 0, "tokensOut": 0, "costUsd": 0, "toolCalls": 0, "subagents": 0,
           "ms": int((time.monotonic() - t0) * 1000)}
    yield {"type": "done" if not thread.get("pending") else "paused", "source": "fallback", "run": thread["id"]}


def finish(thread: dict) -> Iterator[dict]:
    """Complete an assessment the agent started but did not finish: only the remaining steps, nothing redone."""
    a = thread["assessment"]
    yield {"type": "run", "id": thread["id"], "model": "built-in rules (finishing)", "provider": "built-in", "local": True}
    plan = ["Review any phase not yet covered", "Compare claims with the scan", "Score and draft the follow-up", "Ask for your approval"]

    def todos(done: int):
        return {"type": "todos", "items": [{"content": c, "status": "completed" if i < done else "in_progress" if i == done else "pending"}
                                           for i, c in enumerate(plan)]}

    yield todos(0)
    if a.get("scan") is None:
        yield from _task("scan_vendor", lambda: A.scan(a), {})
    yield from _task("review_documents", lambda: (A.review_missing(a) or "Remaining phases reviewed."), {"phase": "remaining"})
    yield todos(1)
    yield from _task("compare_claims_with_scan", lambda: A.compare(a), {})
    yield todos(2)
    yield from _task("score_readiness", lambda: A.score(a), {})
    yield {"type": "assessment", "data": A.snapshot(a)}
    yield todos(3)
    thread["pending"] = {"name": "submit_follow_up_email", "args": {}, "count": 1, "fallback": True}
    yield {"type": "approval", "id": "email", "name": "submit_follow_up_email", "args": {},
           "description": "Review the follow-up email to the vendor. Nothing is sent automatically.",
           "allowed": ["approve", "edit", "reject"]}
    yield {"type": "paused", "run": thread["id"]}


def _assess(thread: dict, prompt: str, domains: list[str], sample: bool) -> Iterator[dict]:
    name = "the sample vendor" if sample else (domains[0] if domains else "the vendor")
    yield {"type": "thinking", "text": f"Assess {name} against the 31 official vendor questions: scan, read the "
                                       "documents by phase in parallel, compare claims with the scan, score, then ask you to approve the follow-up."}
    plan = ["Start the assessment", "Scan websites and mail servers", "Review documents by phase",
            "Compare claims with the scan", "Score and draft the follow-up", "Ask for your approval"]

    def todos(done: int):
        return {"type": "todos", "items": [{"content": c, "status": "completed" if i < done else "in_progress" if i == done else "pending"}
                                           for i, c in enumerate(plan)]}

    yield todos(0)
    if sample:
        def start():
            thread["assessment"] = A.sample(thread.pop("_sample", "northwind"))
            return f"Sample assessment started for {thread['assessment']['vendor']['name']}."
        yield from _task("load_sample_vendor", start, {})
    else:
        def start():
            vendor = {"name": domains[0] if domains else "Vendor", "domains": domains[:5],
                      "mail_domain": domains[0] if domains else "", "contact": ""}
            thread["assessment"] = A.new(vendor, list(thread.get("uploads", [])))
            return f"Assessment started. Websites: {', '.join(domains) or 'none'}."
        yield from _task("start_assessment", start, {"websites": " ".join(domains)})
    a = thread["assessment"]
    yield {"type": "assessment", "data": A.snapshot(a)}
    yield todos(1)
    yield from _task("scan_vendor", lambda: A.scan(a), {})
    yield {"type": "assessment", "data": A.snapshot(a)}
    yield todos(2)
    ids = {p: uuid.uuid4().hex[:8] for p in A.PHASES}
    for p in A.PHASES:
        yield {"type": "subagent", "id": ids[p], "kind": "document-analyst", "brief": p, "status": "running"}
    for p in A.PHASES:
        out = A.review(a, p)
        yield {"type": "subagent", "id": ids[p], "status": "done", "summary": out.splitlines()[0]}
        yield {"type": "assessment", "data": A.snapshot(a)}
    yield todos(3)
    yield from _task("compare_claims_with_scan", lambda: A.compare(a), {})
    yield todos(4)
    yield from _task("score_readiness", lambda: A.score(a), {})
    yield {"type": "assessment", "data": A.snapshot(a)}
    yield todos(5)
    thread["pending"] = {"name": "submit_follow_up_email", "args": {}, "count": 1, "fallback": True}
    yield {"type": "approval", "id": "email", "name": "submit_follow_up_email", "args": {},
           "description": "Review the follow-up email to the vendor. Nothing is sent automatically.",
           "allowed": ["approve", "edit", "reject"]}


def decide(thread: dict, decision: str, subject: str, body: str) -> Iterator[dict]:
    a = thread.get("assessment")
    yield {"type": "resume", "model": "rule-based (no local model)", "local": True}
    msg = A.decide_email(a, decision, subject, body)
    thread["pending"] = None
    yield {"type": "assessment", "data": A.snapshot(a)}
    s = a["score"]
    top = "; ".join(f["title"] for f in (a["findings"] or [])[:3])
    yield {"type": "answer", "text": f"{msg}\n\n{a['vendor']['name']} scores {s['score']}/100 (grade {s['grade']}, "
                                     f"{s['label']}). Most important: {top or 'no major gaps'}."}
    yield {"type": "done", "source": "fallback"}
