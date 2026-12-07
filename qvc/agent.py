"""The conversational agent: a LangChain Deep Agent on the configured model (Ollama, OpenAI, Azure OpenAI, Anthropic, Gemini).

Supervisor: talks with the person, plans (share_thinking / write_todos), runs the assessment tools, and starts one
`document-analyst` sub-agent per phase of the official questions. Sending the follow-up email is gated by a
human-in-the-loop interrupt: the graph pauses, the person approves, edits or rejects, and only then does it continue.
"""
from __future__ import annotations

import os
import time
import urllib.request
from collections.abc import Iterator
from typing import Any

from . import assessment as A
from . import models
from .stream import Mapper, line, plan_first, share_thinking, subagent_cap

MAX_STEPS = int(os.environ.get("QVC_MAX_STEPS", "1000"))   # graph steps per turn (long runs need many)
NUDGES = int(os.environ.get("QVC_MAX_NUDGES", "8"))

PROMPT = """You are Quantum Vendor Check, an assistant that assesses a vendor's post-quantum cryptography (PQC)
readiness against the 31 official NSA / CISA / ASD vendor questions. The person sees every step you take.

To assess a vendor:
1. Call share_thinking first with a short summary and a plan (do not list share_thinking itself in the plan).
2. start_assessment with the vendor name and websites (or load_sample_vendor if they ask for the sample/demo;
   use sample="acme" when they ask for the large or multi-format sample).
3. scan_vendor to probe the vendor's websites and mail servers live.
4. Start one `document-analyst` sub-agent for EACH phase: locate, assess, triage, implement, communicate.
   Give each one only its phase id. They run in parallel.
5. compare_claims_with_scan, then score_readiness.
6. submit_follow_up_email. A person reviews it before anything happens; never claim it was sent.
7. Finish with a short plain-English summary: score, the two or three most important findings, next step.

For other questions, answer briefly using get_assessment_summary, list_documents or search_documents (which
searches every attached document, including large PDFs, slide decks and spreadsheets, and returns quotes with
page, slide or sheet references). If the person says "continue", call get_assessment_summary and carry on from the
first unfinished step. Never invent scan results, answers or scores: only report what the tools returned.
Do not use file tools. Use plain text, no markdown headings."""

ANALYST = """You review a vendor's documents for ONE phase of the official post-quantum vendor questions.
Call review_documents once with the phase id you were given, then reply with a 2-3 line summary of what is
answered, what is only a plan, and what is missing. Report only what the tool returned."""


def deepagents_available() -> bool:
    try:
        import deepagents  # noqa: F401
        return True
    except ImportError:
        return False


_SAVER = None


def _saver():
    """Durable checkpoints (SQLite under ./data) so a long run's conversation survives a restart; in-memory otherwise."""
    global _SAVER
    if _SAVER is None:
        try:
            import sqlite3

            from langgraph.checkpoint.sqlite import SqliteSaver
            from .threads import BASE
            BASE.mkdir(parents=True, exist_ok=True)
            _SAVER = SqliteSaver(sqlite3.connect(str(BASE / "checkpoints.sqlite"), check_same_thread=False))
        except ImportError:
            from langgraph.checkpoint.memory import InMemorySaver
            _SAVER = InMemorySaver()
    return _SAVER


def tools_for(thread: dict, run=None) -> tuple[list, list]:
    """Tools bound to one conversation. Returns (supervisor tools, analyst tools)."""

    def progress(text: str) -> None:
        if run is not None:
            run.emit({"type": "progress", "text": text})

    def current() -> dict:
        a = thread.get("assessment")
        if not a:
            raise ValueError("No assessment yet: call start_assessment or load_sample_vendor first.")
        return a

    def start_assessment(vendor_name: str, websites: str = "", mail_domain: str = "") -> str:
        """Start a new assessment. websites: up to 5 domains separated by spaces or commas (e.g. "acme.com api.acme.com").
        mail_domain: the vendor's email domain (defaults to the first website). Uses the documents the person attached."""
        from .server import clean_domains
        domains = clean_domains(websites)
        mail = clean_domains(mail_domain)
        vendor = {"name": vendor_name.strip()[:120] or "Vendor", "domains": domains,
                  "mail_domain": (mail or domains or [""])[0], "contact": ""}
        thread["assessment"] = A.new(vendor, list(thread.get("uploads", [])))
        a = thread["assessment"]
        return (f"Assessment started for {vendor['name']}. Websites: {', '.join(domains) or 'none'}. "
                f"Documents: {', '.join(a['documents']) or 'none attached'}.")

    def load_sample_vendor(sample: str = "northwind") -> str:
        """Start a built-in sample assessment with a recorded scan. sample: "northwind" (fictional payments vendor,
        two short documents) or "acme" (large multi-format sample: 400-page PDF, PowerPoint deck, 3-sheet Excel CBOM)."""
        thread["assessment"] = A.sample("acme" if "acme" in sample.lower() or "large" in sample.lower() else "northwind")
        a = thread["assessment"]
        return f"Sample assessment started for {a['vendor']['name']} with documents: {', '.join(a['documents'])}."

    def scan_vendor() -> str:
        """Probe the vendor's websites and mail servers live for post-quantum key exchange, TLS version and certificates."""
        return A.scan(current())

    def review_documents(phase: str) -> str:
        """Answer the official questions of ONE phase from the vendor's documents, with quoted evidence.
        phase: one of locate, assess, triage, implement, communicate."""
        return A.review(current(), phase, progress=progress)

    def compare_claims_with_scan() -> str:
        """Compare what the vendor's documents claim with what the scan observed; list contradictions and gaps."""
        return A.compare(current())

    def score_readiness() -> str:
        """Score readiness 0-100 (documents 60%, observed 40%, minus contradictions) and draft the follow-up email."""
        return A.score(current())

    def submit_follow_up_email(note: str = "", subject: str = "", body: str = "") -> str:
        """Submit the drafted follow-up email to the vendor for the reviewer's decision. A person must approve it;
        approval only marks it ready to download, nothing is sent automatically. note: one line for the reviewer."""
        a = current()
        if a.get("email") is None:
            A.score(a)
        return A.decide_email(a, "edit" if (subject or body) else "approve", subject, body)

    def get_assessment_summary() -> str:
        """The current assessment's vendor, scan, score, findings and email status."""
        return A.summary(thread.get("assessment"))

    def list_documents() -> str:
        """The vendor documents attached: type, pages / slides / sheets, size, and any reading problems."""
        a = thread.get("assessment")
        if a is None:
            return "Attached: " + (", ".join(u["name"] for u in thread.get("uploads", [])) or "none")
        return A.documents_overview(a)

    def search_documents(query: str, limit: int = 6) -> str:
        """Search all attached vendor documents (PDF, Word, PowerPoint, Excel sheets, CSV, text). Returns the best
        matching passages with document and page / slide / sheet-and-row references. Quote these when answering."""
        a = thread.get("assessment")
        if a is None:
            return "Start an assessment first so the attached documents are indexed."
        hits = A.index(a, progress).search(query, [query.lower()], k=max(1, min(int(limit), 12)))
        if not hits:
            return "No matching passage."
        return "\n\n".join(f"[{p.ref()}]\n{p.text[:700]}" for _, p in hits)

    sup = [share_thinking, start_assessment, load_sample_vendor, scan_vendor, review_documents,
           compare_claims_with_scan, score_readiness, submit_follow_up_email, get_assessment_summary,
           list_documents, search_documents]
    return sup, [review_documents]


def build(thread: dict, run=None) -> Any:
    from deepagents import create_deep_agent

    sup, analyst = tools_for(thread, run)
    model = models.chat_model()
    return create_deep_agent(
        model=model,
        tools=sup,
        system_prompt=PROMPT,
        subagents=[{"name": "document-analyst", "description": "Reviews the vendor documents for ONE phase of the "
                    "official questions. Give it the phase id: locate, assess, triage, implement or communicate.",
                    "system_prompt": ANALYST, "tools": analyst}],
        interrupt_on={"submit_follow_up_email": {"allowed_decisions": ["approve", "edit", "reject"]}},
        middleware=[subagent_cap(5), plan_first()],
        checkpointer=_saver(),
        name="quantum-vendor-check",
    )


NUDGES_DEFAULT = NUDGES


def _next_nudge(thread: dict) -> str | None:
    """One concrete next step for a model that stopped without an answer (small local models sometimes do).
    Naming the exact tool and argument works far better than a generic 'continue' on long runs."""
    a = thread.get("assessment")
    if not a:
        return "Please answer the person's last message briefly."
    done = set(a.get("answers") or {})
    for ph in a["questions"]["phases"]:
        if any(q["id"] not in done for q in ph["questions"]):
            return (f"Continue the assessment. Next step: call review_documents with phase=\"{ph['id']}\" "
                    "(or start a document-analyst sub-agent with that phase). Do not repeat finished steps.")
    if a.get("findings") is None:
        return "Continue the assessment. Next step: call compare_claims_with_scan."
    if a.get("score") is None:
        return "Continue the assessment. Next step: call score_readiness."
    if (a.get("email") or {}).get("status") == "awaiting_approval":
        return "Continue the assessment. Next step: call submit_follow_up_email."
    return "Give the person your short summary of the assessment now: score, the most important findings, next step."


def run(thread: dict, inputs: Any, bg_run=None) -> Iterator[dict]:
    """Stream harness events for one turn (a new message, or a Command(resume=...) after a decision).
    If the model stops without answering, nudge it to carry on (QVC_MAX_NUDGES times) before giving up."""
    t0 = time.monotonic()
    mapper = Mapper()
    mapper.call_names.update(thread.get("seed_calls", {}))
    mapper.seen_calls.update(thread.get("seed_calls", {}))
    agent = build(thread, bg_run)
    st = models.public()
    yield {"type": "run", "id": thread["id"], "model": st["model"], "provider": st["label"], "local": st["local"]}
    cfg = {"recursion_limit": MAX_STEPS, "configurable": {"thread_id": thread["id"]}}
    for attempt in range(NUDGES + 1):
        for ns, mode, data in agent.stream(inputs, cfg, stream_mode=["updates", "messages"], subgraphs=True):
            for ev in mapper.feed(tuple(ns), mode, data):
                yield ev
                if ev["type"] in ("task", "subagent") and ev.get("status") in ("done", "error"):
                    yield {"type": "assessment", "data": A.snapshot(thread.get("assessment"))}
        if mapper.interrupted is not None or mapper.answer:
            break
        nudge = _next_nudge(thread)
        yield {"type": "thinking", "text": "The model paused without an answer; asking it to continue: " + nudge.split("Next step: ")[-1]}
        inputs = {"messages": [{"role": "user", "content": nudge}]}
    usage = {"type": "usage", "tokensIn": mapper.tokens_in, "tokensOut": mapper.tokens_out, "costUsd": 0,
             "toolCalls": mapper.tool_calls, "subagents": mapper.subagents, "ms": int((time.monotonic() - t0) * 1000)}
    if mapper.interrupted is not None:
        thread["pending"] = mapper.interrupted
        args = mapper.interrupted.get("args") or {}
        a = thread.get("assessment")
        if a is not None and (args.get("subject") or args.get("body")):  # show the model's own draft for review
            if a.get("email") is None:
                A.score(a)
            a["email"]["subject"] = str(args.get("subject") or a["email"]["subject"])[:300]
            a["email"]["body"] = str(args.get("body") or a["email"]["body"])[:8000]
        thread["seed_calls"] = {k: v for k, v in mapper.call_names.items() if k not in mapper.done_calls}
        yield {"type": "assessment", "data": A.snapshot(thread.get("assessment"))}
        yield usage
        yield {"type": "paused", "run": thread["id"]}
        return
    thread["pending"] = None
    thread["seed_calls"] = {}
    if not mapper.answer:
        raise RuntimeError("the agent finished without an answer")
    if re.match(r"^\s*(share_thinking|write_todos|task|start_assessment|scan_vendor|review_documents)\s*[:(]", mapper.answer):
        raise RuntimeError("the model wrote a tool call as text instead of calling it")
    yield {"type": "answer", "text": mapper.answer}
    yield usage
    yield {"type": "done", "source": "agent"}


def resume_input(thread: dict, decision: str, subject: str, body: str, comment: str) -> Any:
    from langgraph.types import Command
    pending = thread.get("pending") or {}
    if decision == "approve":
        d: dict = {"type": "approve"}
    elif decision == "edit":
        args = {**(pending.get("args") or {}), "subject": subject, "body": body}
        d = {"type": "edit", "edited_action": {"name": "submit_follow_up_email", "args": args}}
    else:
        d = {"type": "reject", "message": comment or "The reviewer rejected the email. Do not send it."}
    held = max(0, int(pending.get("count", 1)) - 1)
    return Command(resume={"decisions": [d] + [{"type": "reject", "message": "One at a time."}] * held})


import re  # noqa: E402  (used above; kept at the end to keep the public functions first)

__all__ = ["run", "resume_input", "deepagents_available", "line"]
