"""Document agent: answers the official vendor questions from vendor documents, with cited evidence."""
from __future__ import annotations

import json
import os
import re

from .documents import Index, Passage, best_sentence
from .llm import LLM

NEGATION = re.compile(r"\b(no|not|never|without|do not|does not|don't|doesn't|cannot|isn't|aren't|planned|plan to|"
                      r"will|roadmap|future|building|not yet|working towards?|intend|aim)\b", re.I)

SYSTEM = """You are a post-quantum cryptography assessor reviewing a vendor's own documents.
Answer each question ONLY from the passages provided. Never invent facts.
For each question return:
  status: "answered" (clear, specific answer), "partial" (vague, incomplete or only a plan), or "not_answered"
  answer: one or two plain-English sentences
  evidence: list of {"ref": passage id like "P3", "quote": exact short quote from that passage}
Return JSON: {"answers": {"<question id>": {...}}}"""


BUDGET = int(os.environ.get("QVC_LLM_CONTEXT_CHARS", "24000"))  # passage text per model call


def answer_phase(phase: dict, index: Index, llm: LLM, progress=None) -> dict:
    """Answer all questions of one phase. Returns {qid: answer}.
    Large documents: retrieval keeps only the best passages per question, and questions are sent to the model in
    batches that fit the context budget, so the cost per call stays flat however long the documents are."""
    k = 6 if len(index.passages) > 2000 else 4
    retrieved = {q["id"]: index.search(q["text"], q["keywords"], k=k) for q in phase["questions"]}
    if not llm.enabled:
        return _answer_offline(phase, retrieved)
    out: dict = {}
    batches = _batches(phase["questions"], retrieved)
    for n, qs in enumerate(batches, 1):
        sub = {**phase, "questions": qs}
        try:
            out.update(_answer_with_llm(sub, retrieved, llm))
        except Exception as exc:  # noqa: BLE001 - fall back so the assessment still completes
            off = _answer_offline(sub, retrieved)
            for a in off.values():
                a["note"] = f"Model unavailable ({exc.__class__.__name__}); rule-based answer"
            out.update(off)
        if progress and len(batches) > 1:
            progress(f"{phase['name']}: {n} of {len(batches)} question batches answered")
    return out


def _batches(questions: list, retrieved: dict) -> list[list]:
    out, cur, used, seen = [], [], 0, set()
    for q in questions:
        need = sum(len(p.text) + 40 for _, p in retrieved[q["id"]] if id(p) not in seen)
        if cur and used + need > BUDGET:
            out.append(cur)
            cur, used, seen = [], 0, set()
        cur.append(q)
        used += need
        seen.update(id(p) for _, p in retrieved[q["id"]])
    if cur:
        out.append(cur)
    return out


def _answer_offline(phase: dict, retrieved: dict) -> dict:
    out = {}
    for q in phase["questions"]:
        hits = retrieved[q["id"]]
        strong = [(s, p) for s, p in hits if s >= 3.0 and _keyword_hits(p.text, q["keywords"]) >= 1]
        if not strong:
            out[q["id"]] = {"status": "not_answered", "answer": "No relevant statement found in the vendor documents.",
                            "evidence": []}
            continue
        ev = [{"ref": p.ref(), "quote": best_sentence(p.text, q["keywords"])} for _, p in strong[:2]]
        top = strong[0]
        specific = _keyword_hits(top[1].text, q["keywords"]) >= 2 and top[0] >= 6
        hedged = bool(NEGATION.search(ev[0]["quote"]))
        status = "answered" if specific and not hedged else "partial"
        out[q["id"]] = {"status": status, "answer": ev[0]["quote"], "evidence": ev}
    return out


def _answer_with_llm(phase: dict, retrieved: dict, llm: LLM) -> dict:
    ids: dict[str, Passage] = {}
    blocks = []
    for q in phase["questions"]:
        lines = []
        for _, p in retrieved[q["id"]]:
            pid = next((k for k, v in ids.items() if v is p), None)
            if pid is None:
                pid = f"P{len(ids) + 1}"
                ids[pid] = p
            lines.append(pid)
        blocks.append(f'{q["id"]}: {q["text"]}\n  relevant passages: {", ".join(lines) or "none"}')
    passages = "\n\n".join(f"[{k}] ({v.ref()})\n{v.text}" for k, v in ids.items())
    user = f"PHASE: {phase['name']}\n\nQUESTIONS:\n" + "\n".join(blocks) + f"\n\nPASSAGES:\n{passages or '(none)'}"
    data = llm.chat_json(SYSTEM, user)
    out = {}
    for q in phase["questions"]:
        a = (data.get("answers") or {}).get(q["id"]) or {}
        ev = []
        for e in a.get("evidence") or []:
            p = ids.get(str(e.get("ref", "")).strip("[]"))
            if p and e.get("quote"):
                ev.append({"ref": p.ref(), "quote": str(e["quote"])[:300]})
        status = a.get("status") if a.get("status") in ("answered", "partial", "not_answered") else "not_answered"
        if status != "not_answered" and not ev:
            status = "partial"  # no verifiable evidence -> cannot count as fully answered
        out[q["id"]] = {"status": status, "answer": a.get("answer") or "", "evidence": ev}
    return out


# ---------- claims the vendor makes (used by the gap agent) ----------

def extract_claims(passages: list[Passage]) -> dict:
    claims = {"hybrid_tls": None, "pq_algorithms": [], "production": None, "pq_certificates": None,
              "cbom": None, "target_year": None, "email_pq": None, "evidence": {}}
    alg_patterns = {"ML-KEM": r"ml-?kem|kyber|fips\s*203", "ML-DSA": r"ml-?dsa|dilithium|fips\s*204",
                    "SLH-DSA": r"slh-?dsa|sphincs|fips\s*205", "LMS/XMSS": r"\blms\b|xmss"}
    years = []
    for p in passages:
        low = p.text.lower()
        for sent in re.split(r"(?<=[.!?])\s+|\n", p.text):
            s = sent.lower()
            pos = not NEGATION.search(s)
            if re.search(r"hybrid|x25519mlkem768|post-quantum key exchange|pq key exchange", s) and re.search(r"tls|https|connection|api|endpoint", s):
                _set(claims, "hybrid_tls", pos, p, sent)
            if re.search(r"post-quantum|ml-dsa", s) and re.search(r"certificate", s):
                _set(claims, "pq_certificates", pos, p, sent)
            if re.search(r"generally available|in production|enabled by default|available today|live", s) and re.search(r"quantum|ml-kem|pqc|hybrid", s):
                _set(claims, "production", pos, p, sent)
            if re.search(r"cbom|cryptographic bill of materials|cryptographic inventory", s):
                _set(claims, "cbom", pos, p, sent)
            if re.search(r"e-?mail|smtp|mail", s) and re.search(r"quantum|ml-kem|hybrid|pqc", s):
                _set(claims, "email_pq", pos, p, sent)
            if re.search(r"quantum|pqc|ml-kem|ml-dsa|migrat|transition", s):
                years += [int(y) for y in re.findall(r"(?<![\w\-/.])(20[2-4]\d)(?![\w\-/])", s) if int(y) <= 2045]
        for name, pat in alg_patterns.items():
            if re.search(pat, low) and name not in claims["pq_algorithms"]:
                claims["pq_algorithms"].append(name)
    future = [y for y in years if y >= 2026]
    claims["target_year"] = max(future) if future else None
    return claims


def _set(claims: dict, key: str, positive: bool, p: Passage, sent: str) -> None:
    if claims[key] is True:
        return
    claims[key] = positive
    claims["evidence"][key] = {"ref": p.ref(), "quote": sent.strip()[:300]}


def to_json(obj) -> str:
    return json.dumps(obj, indent=1)


def _keyword_hits(text: str, keywords: list[str]) -> int:
    low = text.lower()
    return sum(1 for k in keywords if k in low)
