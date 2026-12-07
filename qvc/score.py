"""Readiness score (0-100): 60% documented answers, 40% observed by scan, minus contradictions."""
from __future__ import annotations

STATUS = {"answered": 1.0, "partial": 0.5, "not_answered": 0.0}


def readiness(questions: dict, answers: dict, scan: dict, findings: list[dict]) -> dict:
    total = got = 0.0
    phases = {}
    for ph in questions["phases"]:
        pt = pg = 0.0
        for q in ph["questions"]:
            w = 2.0 if q.get("critical") else 1.0
            v = STATUS.get(answers.get(q["id"], {}).get("status", "not_answered"), 0.0)
            pt, pg = pt + w, pg + w * v
        phases[ph["id"]] = round(100 * pg / pt) if pt else 0
        total, got = total + pt, got + pg
    doc = got / total if total else 0.0

    s = scan.get("summary") or {}
    scanned = s.get("endpoints_reachable", 0) > 0
    if scanned:
        web = s["web_pq"] / s["web_total"] if s.get("web_total") else 0.0
        mail = s["mail_pq"] / s["mail_total"] if s.get("mail_total") else web
        tls13 = 1.0 - len(s.get("tls12_only", [])) / max(s["endpoints_reachable"], 1)
        certs = 1.0 if s.get("pq_certificates") else 0.0
        obs = 0.5 * web + 0.25 * mail + 0.15 * tls13 + 0.10 * certs
        value = 60 * doc + 40 * obs
    else:
        obs = None
        value = 100 * doc  # nothing observable: score documents only
    penalty = min(15, 5 * sum(1 for f in findings if f["kind"] == "contradiction"))
    value = max(0, round(value - penalty))
    grade = "A" if value >= 80 else "B" if value >= 65 else "C" if value >= 50 else "D" if value >= 35 else "E"
    label = {"A": "Ready", "B": "Progressing well", "C": "Progressing", "D": "Early stage", "E": "Not ready"}[grade]
    return {"score": value, "grade": grade, "label": label, "documents": round(100 * doc),
            "observed": None if obs is None else round(100 * obs), "penalty": penalty, "phases": phases,
            "counts": {k: sum(1 for a in answers.values() if a.get("status") == k) for k in STATUS}}
