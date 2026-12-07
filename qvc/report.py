"""Follow-up email draft, PDF report and .eml export."""
from __future__ import annotations

import io
from email.message import EmailMessage


def draft_email(a: dict) -> dict:
    vendor = a["vendor"]["name"]
    qmap = {q["id"]: q for ph in a["questions"]["phases"] for q in ph["questions"]}
    open_q = [qmap[k] for k, v in a["answers"].items() if v["status"] != "answered"]
    open_q.sort(key=lambda q: (not q.get("critical"), q["id"]))
    contradictions = [f for f in a["findings"] if f["kind"] == "contradiction"]
    lines = [f"Hello {vendor} team,", "",
             "As part of our post-quantum cryptography programme we are reviewing the readiness of our key suppliers, "
             "following the joint NSA, CISA and ASD guidance \"Post-quantum questions to ask your vendors\".", "",
             "Thank you for the information you have published. To complete our assessment, could you please help "
             "with the points below?", ""]
    n = 1
    for f in contradictions:
        lines.append(f"{n}. {f['title']}. {f['detail']} Could you clarify?")
        n += 1
    for q in open_q[:10]:
        lines.append(f"{n}. {q['text']}")
        n += 1
    lines += ["", "Where possible, please share supporting evidence such as a cryptographic bill of materials (CBOM), "
              "product documentation or a dated roadmap.", "", "Kind regards,", "[Your name]", "[Your team]"]
    return {"subject": f"Post-quantum cryptography readiness – follow-up questions for {vendor}",
            "body": "\n".join(lines), "status": "awaiting_approval", "decided_by": None, "decided_at": None}


def eml_bytes(a: dict) -> bytes:
    m = EmailMessage()
    m["Subject"] = a["email"]["subject"]
    m["To"] = a["vendor"].get("contact") or ""
    m["X-Unsent"] = "1"
    m.set_content(a["email"]["body"])
    return bytes(m)


def pdf_bytes(a: dict) -> bytes:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("The PDF report needs the optional package 'reportlab' (pip install reportlab)") from exc
    from xml.sax.saxutils import escape as e
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor("#555555"))
    h = ParagraphStyle("h", parent=ss["Heading2"], fontSize=12, spaceBefore=10)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title=f"PQC readiness – {a['vendor']['name']}")
    sc = a["score"]
    st = [Paragraph(f"Post-quantum readiness: {e(a['vendor']['name'])}", ss["Title"]),
          Paragraph(f"Assessed {a['created'][:10]} · Model: {e(a.get('model') or 'see app')} · Questions: NSA/CISA/ASD "
                    "'Post-quantum questions to ask your vendors'", small), Spacer(1, 6),
          Paragraph(f"<b>Score {sc['score']}/100 · Grade {sc['grade']} · {sc['label']}</b> — "
                    f"documents {sc['documents']}%" + (f", observed {sc['observed']}%" if sc['observed'] is not None else "")
                    + (f", contradiction penalty −{sc['penalty']}" if sc['penalty'] else ""), body)]
    st.append(Paragraph("Key findings", h))
    for f in a["findings"][:12]:
        st.append(Paragraph(f"<b>[{f['severity'].upper()}]</b> {e(f['title'])} — {e(f['detail'])}", body))
    st.append(Paragraph("Live scan", h))
    rows = [["Endpoint", "Type", "TLS", "Post-quantum key exchange", "Certificate"]]
    for ep in a["scan"]["endpoints"]:
        c = ep["certificate"]
        rows.append([ep["host"], ep["kind"], ep.get("tls_version") or "–",
                     ", ".join(ep["pq_groups"]) or ("none" if ep["reachable"] else "not reachable"),
                     f"{c.get('signature_algorithm') or '–'} {c.get('key_type') or ''}".strip()])
    t = Table(rows, colWidths=[52 * mm, 14 * mm, 18 * mm, 48 * mm, 46 * mm])
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7.5), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef0f4")),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    st.append(t)
    st.append(Paragraph("Answers to the official questions", h))
    for ph in a["questions"]["phases"]:
        st.append(Paragraph(f"<b>{e(ph['name'])}</b> — {sc['phases'].get(ph['id'], 0)}%", body))
        for q in ph["questions"]:
            ans = a["answers"].get(q["id"], {})
            mark = {"answered": "✔", "partial": "~", "not_answered": "✘"}.get(ans.get("status"), "✘")
            refs = "; ".join(x["ref"] for x in ans.get("evidence", []))
            st.append(Paragraph(f"{mark} <b>{q['id']}</b> {e(q['text'])}<br/>{e(ans.get('answer', ''))}"
                                + (f" <font color='#666666'>[{e(refs)}]</font>" if refs else ""), small))
    st.append(Paragraph("Method and limits", h))
    st.append(Paragraph("Scan: TLS 1.3 hello probes offering one key-exchange group at a time; only public endpoints "
                        "are observed. Answers come only from documents supplied or published by the vendor. "
                        "This report supports, and does not replace, professional judgement.", small))
    doc.build(st)
    return buf.getvalue()
