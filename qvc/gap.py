"""Gap agent: compare what the vendor claims with what the live scan shows, and with the questions left open."""
from __future__ import annotations


def find_gaps(questions: dict, answers: dict, claims: dict, scan: dict) -> list[dict]:
    f: list[dict] = []
    s = scan.get("summary") or {}
    eps = [e for e in scan.get("endpoints", []) if e.get("reachable")]
    web = [e for e in eps if e["kind"] == "web"]
    mail = [e for e in eps if e["kind"] == "mail"]
    ev = claims.get("evidence", {})

    def add(severity, kind, title, detail, evidence=None, question=None):
        f.append({"severity": severity, "kind": kind, "title": title, "detail": detail,
                  "evidence": evidence or [], "question": question})

    # 1. Claims contradicted by the scan
    if claims.get("hybrid_tls") and web and not any(e["pq_key_exchange"] for e in web):
        add("high", "contradiction", "Claims post-quantum TLS, but the scan found none",
            f"The documents say hybrid post-quantum key exchange is supported, but none of the {len(web)} "
            "reachable web endpoints accepted a post-quantum group.",
            [ev.get("hybrid_tls")] + [{"ref": e["host"], "quote": "scan: no post-quantum group accepted"} for e in web[:3]], "T3")
    elif claims.get("hybrid_tls") and web and not all(e["pq_key_exchange"] for e in web):
        missing = [e for e in web if not e["pq_key_exchange"]]
        add("high", "contradiction", "Post-quantum TLS claimed everywhere, but some endpoints are classical only",
            "The documents claim hybrid post-quantum key exchange, but these reachable endpoints accepted only "
            "classical key exchange: " + ", ".join(e["host"] for e in missing) + ".",
            [ev.get("hybrid_tls")] + [{"ref": e["host"], "quote": "scan: no post-quantum group accepted"} for e in missing[:3]], "T3")
    if claims.get("email_pq") and mail and not any(e["pq_key_exchange"] for e in mail):
        add("high", "contradiction", "Claims post-quantum email transport, but mail servers do not support it",
            "Mail servers accepted only classical key exchange over STARTTLS.", [ev.get("email_pq")], "A1")
    if claims.get("pq_certificates") and eps and not any(e["certificate"].get("post_quantum") for e in eps):
        add("medium", "contradiction", "Claims post-quantum certificates, but public endpoints use classical ones",
            "All observed certificates are RSA or elliptic-curve. Public post-quantum certificates are not yet "
            "issued by public CAs, so ask where ML-DSA certificates are actually used.", [ev.get("pq_certificates")], "I1")

    # 2. Scan facts the documents do not mention
    if web and any(e["pq_key_exchange"] for e in web) and not claims.get("hybrid_tls"):
        hosts = ", ".join(e["host"] for e in web if e["pq_key_exchange"])
        add("info", "undocumented", "Post-quantum TLS is live but not documented",
            f"The scan found post-quantum key exchange on {hosts}, often through a CDN, but the vendor's documents do "
            "not mention it. Ask whether it covers all customer data flows, not just the edge.", question="I2")
    if web and mail and any(e["pq_key_exchange"] for e in web) and not any(e["pq_key_exchange"] for e in mail):
        add("medium", "exposure", "Email is not protected like the website",
            "Web endpoints support post-quantum key exchange, but mail servers do not. Email carrying customer data "
            "remains exposed to 'harvest now, decrypt later'.", question="A1")
    if web and not any(e["pq_key_exchange"] for e in web):
        add("medium", "exposure", "No post-quantum key exchange on public web endpoints",
            "Data sent to this vendor over the internet today can be recorded and decrypted later "
            "('harvest now, decrypt later').", question="T3")
    if s.get("tls12_only"):
        add("high", "exposure", "Endpoints without TLS 1.3",
            "Post-quantum key exchange requires TLS 1.3; these endpoints cannot support it: " + ", ".join(s["tls12_only"]),
            question="A5")

    # 3. Critical questions left open
    qmap = {q["id"]: q for ph in questions["phases"] for q in ph["questions"]}
    for qid, q in qmap.items():
        a = answers.get(qid, {})
        if q.get("critical") and a.get("status") == "not_answered":
            add("high", "missing", f"No answer: {q['text']}", "This is a priority question in the official guidance.",
                question=qid)
    if claims.get("target_year") and claims["target_year"] > 2030:
        add("medium", "timeline", f"Transition target is {claims['target_year']}, after 2030",
            "Government guidance expects critical systems to move by the end of 2030.", [ev.get("target_year")], "T1")
    if claims.get("cbom") is not True and answers.get("L1", {}).get("status") != "answered":
        add("medium", "missing", "No cryptographic bill of materials (CBOM) evidenced",
            "Without a CBOM the vendor cannot show where vulnerable cryptography sits.", question="L1")

    for x in f:
        x["evidence"] = [e for e in x["evidence"] if e]
    order = {"high": 0, "medium": 1, "info": 2}
    return sorted(f, key=lambda x: order[x["severity"]])
