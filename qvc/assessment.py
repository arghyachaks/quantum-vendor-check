"""Assessment state and the operations the agents call (each one deterministic, testable, and logged)."""
from __future__ import annotations

import datetime as dt
import json
import uuid
from pathlib import Path

from . import scanner
from .doc_agent import answer_phase, extract_claims
from .documents import Index, load_document, load_questions
from .gap import find_gaps
from .llm import LLM
from .report import draft_email
from .score import readiness

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "northwind-payments"
PHASES = ["locate", "assess", "triage", "implement", "communicate"]


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def new(vendor: dict, files: list[tuple[str, bytes]], recorded_scan: dict | None = None) -> dict:
    return {"id": uuid.uuid4().hex[:10], "created": now(), "vendor": vendor, "documents": [n for n, _ in files],
            "files": files, "recorded_scan": recorded_scan, "questions": load_questions(),
            "scan": None, "answers": {}, "claims": None, "findings": None, "score": None, "email": None,
            "status": "in_progress"}


def sample() -> dict:
    meta = json.loads((SAMPLE / "vendor.json").read_text(encoding="utf-8"))
    files = [(p.name, p.read_bytes()) for p in sorted((SAMPLE / "documents").iterdir())]
    recorded = json.loads((SAMPLE / "recorded-scan.json").read_text(encoding="utf-8"))
    vendor = {k: meta.get(k, "") for k in ("name", "domains", "mail_domain", "contact")}
    return new(vendor, files, recorded)


def passages(a: dict):
    out = []
    for name, data in a["files"]:
        try:
            out += load_document(name, data)
        except Exception:  # noqa: BLE001 - unreadable file: skip, reported by doc_summary
            pass
    return out


# ---------- operations ----------

def scan(a: dict) -> str:
    if a.get("recorded_scan"):
        a["scan"] = a["recorded_scan"]
        note = " (recorded sample scan)"
    else:
        v = a["vendor"]
        eps = scanner.run_parallel(scanner.scan_web_host, scanner.web_targets(v.get("domains", [])))
        md = v.get("mail_domain")
        if md:
            eps += scanner.run_parallel(scanner.scan_mail_host, scanner.mx_lookup(md)[:2])
        a["scan"] = {"endpoints": eps, "summary": scanner.summarise(eps)}
        note = ""
    s = a["scan"]["summary"]
    lines = [f"Scanned {s['endpoints_scanned']} endpoint(s){note}; {s['endpoints_reachable']} reachable."]
    for e in a["scan"]["endpoints"]:
        state = ("post-quantum: " + ", ".join(e["pq_groups"])) if e["pq_key_exchange"] else (
            "classical key exchange only" if e["reachable"] else "not reachable")
        lines.append(f"- {e['host']} ({e['kind']}, {e.get('tls_version') or 'no TLS'}): {state}")
    return "\n".join(lines)


def review(a: dict, phase_id: str, llm: LLM | None = None) -> str:
    phase = next((p for p in a["questions"]["phases"] if p["id"] == phase_id.strip().lower()), None)
    if not phase:
        return f"Unknown phase '{phase_id}'. Use one of: {', '.join(PHASES)}."
    if not a["files"]:
        ans = {q["id"]: {"status": "not_answered", "answer": "No vendor documents were provided.", "evidence": []}
               for q in phase["questions"]}
    else:
        ans = answer_phase(phase, Index(passages(a)), llm or LLM())
    a["answers"].update(ans)
    rows = []
    for q in phase["questions"]:
        x = ans[q["id"]]
        rows.append(f"{q['id']} [{x['status']}] {x['answer'][:160]}")
    return f"{phase['name']}:\n" + "\n".join(rows)


def review_missing(a: dict, llm: LLM | None = None) -> None:
    done = {qid for qid in a["answers"]}
    for p in a["questions"]["phases"]:
        if any(q["id"] not in done for q in p["questions"]):
            review(a, p["id"], llm)


def compare(a: dict) -> str:
    if a["scan"] is None:
        scan(a)
    review_missing(a)
    a["claims"] = extract_claims(passages(a))
    a["findings"] = find_gaps(a["questions"], a["answers"], a["claims"], a["scan"])
    if not a["findings"]:
        return "No gaps found."
    return "\n".join(f"[{f['severity']}] {f['title']}: {f['detail']}" for f in a["findings"])


def score(a: dict) -> str:
    if a["findings"] is None:
        compare(a)
    a["score"] = readiness(a["questions"], a["answers"], a["scan"], a["findings"])
    a["email"] = draft_email(a)
    s = a["score"]
    return (f"Score {s['score']}/100, grade {s['grade']} ({s['label']}). Documents {s['documents']}%"
            + (f", observed {s['observed']}%" if s["observed"] is not None else "")
            + f". {s['counts']['answered']} answered, {s['counts']['partial']} partial, "
              f"{s['counts']['not_answered']} open. A follow-up email has been drafted.")


def decide_email(a: dict, decision: str, subject: str = "", body: str = "", by: str = "you") -> str:
    if not a.get("email"):
        a["email"] = draft_email(a)
    if subject:
        a["email"]["subject"] = subject
    if body:
        a["email"]["body"] = body
    a["email"].update(status="approved" if decision in ("approve", "edit") else "rejected",
                      decided_by=by, decided_at=now())
    a["status"] = "completed"
    return ("Approved by the reviewer. It was NOT sent automatically; they can download it as .eml."
            if a["email"]["status"] == "approved" else "Rejected by the reviewer. Nothing will be sent.")


def summary(a: dict | None) -> str:
    if not a:
        return "No assessment has been started in this conversation yet."
    v = a["vendor"]
    parts = [f"Vendor: {v['name']} | websites: {', '.join(v.get('domains') or []) or 'none'} | "
             f"documents: {', '.join(a['documents']) or 'none'}"]
    if a["scan"]:
        s = a["scan"]["summary"]
        parts.append(f"Scan: web post-quantum {s['web_pq']}/{s['web_total']}, mail post-quantum {s['mail_pq']}/{s['mail_total']}")
    if a["score"]:
        s = a["score"]
        parts.append(f"Score {s['score']}/100 grade {s['grade']} ({s['label']})")
    if a["findings"]:
        parts.append("Findings: " + "; ".join(f"[{f['severity']}] {f['title']}" for f in a["findings"][:8]))
    if a["email"]:
        parts.append(f"Follow-up email: {a['email']['status']}")
    return "\n".join(parts)


def snapshot(a: dict | None) -> dict | None:
    """What the screen needs (no raw file bytes)."""
    if not a:
        return None
    return {k: v for k, v in a.items() if k not in ("files", "recorded_scan")} | {"recorded": bool(a.get("recorded_scan"))}
