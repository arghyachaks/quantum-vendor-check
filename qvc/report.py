"""Follow-up email draft, the PDF report, and .eml export.

The PDF is a consultancy-style report: cover page, contents, numbered sections and sub-sections, charts drawn as
vector graphics (ReportLab), evidence tables, appendices, and on every page a header, page numbers and a notice that
the content is AI-generated and may contain mistakes.
"""
from __future__ import annotations

import datetime as dt
import io
from email.message import EmailMessage
from xml.sax.saxutils import escape

AI_NOTICE = "AI-generated assessment. It can make mistakes: check important information before relying on it."


# =====================================================================  email

def draft_email(a: dict) -> dict:
    vendor = a["vendor"]["name"]
    qmap = {q["id"]: q for ph in a["questions"]["phases"] for q in ph["questions"]}
    open_q = [qmap[k] for k, v in a["answers"].items() if v["status"] != "answered" and k in qmap]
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
    m.set_content(a["email"]["body"] + "\n\n--\nDrafted with the help of AI and reviewed by a person.")
    return bytes(m)


# =====================================================================  PDF report

ORANGE, ORANGE_DARK, ORANGE_SOFT = "#F26A1B", "#C8520C", "#FFF1E8"
INK, GREY, GREY_MID, GREY_LIGHT, RULE = "#2B2F36", "#5B616B", "#8A9099", "#F3F4F6", "#E2E4E8"
GOOD, WARN, BAD = "#2E8B57", "#D99000", "#D23C26"
SEV_COLOR = {"high": BAD, "medium": WARN, "info": GREY_MID}
STATUS_LABEL = {"answered": "Answered", "partial": "Partial", "not_answered": "Open"}
STATUS_COLOR = {"answered": GOOD, "partial": WARN, "not_answered": BAD}
NEXT_STEP = {
    "contradiction": "Ask the vendor to reconcile its published claims with what is observable, with evidence.",
    "exposure": "Agree a dated plan to enable hybrid post-quantum key exchange (e.g. X25519MLKEM768) on these channels.",
    "missing": "Request the missing information formally; treat it as a gap until evidence is supplied.",
    "timeline": "Require a migration timeline that completes for critical services by 2030.",
    "undocumented": "Ask the vendor to document its post-quantum coverage and confirm it beyond the CDN edge.",
}


def _t(text) -> str:
    """Escape for ReportLab paragraphs and keep characters the built-in fonts can draw."""
    s = "" if text is None else str(text)
    s = s.replace("→", "->").replace("✓", "v").replace("✔", "v").replace("✘", "x").replace(" ", " ")
    s = s.encode("cp1252", "replace").decode("cp1252")
    return escape(s)


def _plain(text) -> str:
    """For text drawn straight on the canvas (no markup)."""
    s = "" if text is None else str(text)
    return s.replace("\u2192", "->").encode("cp1252", "replace").decode("cp1252")


def pdf_bytes(a: dict) -> bytes:
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, KeepTogether, NextPageTemplate,
                                        PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
        from reportlab.platypus.tableofcontents import TableOfContents
    except ImportError as exc:
        raise RuntimeError("The PDF report needs the package 'reportlab'") from exc

    C = colors.HexColor
    W, H = A4
    M = 18 * mm
    vendor = a["vendor"]["name"]
    sc = a["score"]
    created = (a.get("created") or "")[:10] or dt.date.today().isoformat()
    phases = a["questions"]["phases"]
    qmap = {q["id"]: q for ph in phases for q in ph["questions"]}
    findings = a.get("findings") or []
    scan = a.get("scan") or {"endpoints": [], "summary": {}}
    eps = scan.get("endpoints") or []
    summ = scan.get("summary") or {}
    answers = a.get("answers") or {}
    docs = a.get("doc_info") or [{"name": n, "kind": n.rsplit(".", 1)[-1].upper(), "units": 0, "unit": "pages",
                                  "passages": 0, "warnings": []} for n in a.get("documents", [])]

    # ---------------- styles
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=C(INK))
    body = ParagraphStyle("body", parent=base, spaceAfter=6)
    small = ParagraphStyle("small", parent=base, fontSize=8, leading=10.5, textColor=C(GREY))
    cell = ParagraphStyle("cell", parent=base, fontSize=8, leading=10.2)
    cell_b = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold")
    cell_h = ParagraphStyle("cellh", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
    h1 = ParagraphStyle("H1", parent=base, fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=C(INK),
                        spaceBefore=4, spaceAfter=10)
    h2 = ParagraphStyle("H2", parent=base, fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=C(ORANGE_DARK),
                        spaceBefore=12, spaceAfter=6)
    h3 = ParagraphStyle("H3", parent=base, fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=C(INK),
                        spaceBefore=8, spaceAfter=4)
    caption = ParagraphStyle("cap", parent=small, alignment=TA_CENTER, spaceBefore=2, spaceAfter=10)
    callout = ParagraphStyle("callout", parent=base, fontSize=9, leading=12.5, textColor=C(INK), backColor=C(ORANGE_SOFT),
                             borderPadding=(7, 9, 7, 9), borderColor=C(ORANGE), borderWidth=0, spaceBefore=6, spaceAfter=10)

    # ---------------- document with TOC hooks
    class Doc(BaseDocTemplate):
        def afterFlowable(self, f):
            if isinstance(f, Paragraph) and f.style.name in ("H1", "H2"):
                level = 0 if f.style.name == "H1" else 1
                text = f.getPlainText()
                key = f"h{id(f)}"
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)
                self.notify("TOCEntry", (level, text, self.page, key))

    buf = io.BytesIO()
    doc = Doc(buf, pagesize=A4, leftMargin=M, rightMargin=M, topMargin=22 * mm, bottomMargin=20 * mm,
              title=f"Post-quantum readiness report – {vendor}", author="Quantum Vendor Check",
              subject="Post-quantum cryptography vendor readiness", creator="Quantum Vendor Check")

    def cover_page(canv, d):
        canv.saveState()
        canv.setFillColor(C(GREY_LIGHT))
        canv.rect(0, 0, W, H, stroke=0, fill=1)
        canv.setFillColor(C(ORANGE))
        canv.rect(0, H - 92 * mm, W, 92 * mm, stroke=0, fill=1)
        canv.setFillColor(C(ORANGE_DARK))
        canv.rect(0, H - 92 * mm, W, 2.2 * mm, stroke=0, fill=1)
        canv.setFillColor(colors.white)
        canv.roundRect(M, H - 30 * mm, 11 * mm, 11 * mm, 2.5 * mm, stroke=0, fill=1)
        canv.setFillColor(C(ORANGE))
        canv.setFont("Helvetica-Bold", 15)
        canv.drawCentredString(M + 5.5 * mm, H - 26.6 * mm, "Q")
        canv.setFillColor(colors.white)
        canv.setFont("Helvetica-Bold", 12)
        canv.drawString(M + 15 * mm, H - 26.2 * mm, "Quantum Vendor Check")
        canv.setFont("Helvetica", 10)
        canv.drawString(M, H - 50 * mm, "POST-QUANTUM CRYPTOGRAPHY")
        canv.setFont("Helvetica-Bold", 26)
        canv.drawString(M, H - 62 * mm, "Vendor readiness report")
        canv.setFont("Helvetica", 15)
        canv.drawString(M, H - 73 * mm, _plain(vendor)[:70])
        # footer block
        canv.setFillColor(C(GREY))
        canv.setFont("Helvetica", 8.5)
        canv.drawString(M, 30 * mm, _plain(f"Assessment {a['id']}  ·  {created}  ·  Model: {(a.get('model') or 'built-in rules')[:60]}"))
        canv.drawString(M, 25 * mm, "Questions: NSA, CISA and ASD, “Post-quantum questions to ask your vendors”")
        canv.setFillColor(C(BAD))
        canv.setFont("Helvetica-Bold", 8.5)
        canv.drawString(M, 17 * mm, AI_NOTICE)
        canv.restoreState()

    def normal_page(canv, d):
        canv.saveState()
        canv.setStrokeColor(C(ORANGE))
        canv.setLineWidth(1.2)
        canv.line(M, H - 13 * mm, W - M, H - 13 * mm)
        canv.setFont("Helvetica-Bold", 8)
        canv.setFillColor(C(ORANGE_DARK))
        canv.drawString(M, H - 11 * mm, "QUANTUM VENDOR CHECK")
        canv.setFont("Helvetica", 8)
        canv.setFillColor(C(GREY))
        canv.drawRightString(W - M, H - 11 * mm, _plain(f"Post-quantum readiness · {vendor}")[:90])
        canv.setStrokeColor(C(RULE))
        canv.setLineWidth(0.5)
        canv.line(M, 13 * mm, W - M, 13 * mm)
        canv.setFont("Helvetica", 7.2)
        canv.setFillColor(C(GREY_MID))
        canv.drawString(M, 9 * mm, AI_NOTICE)
        canv.restoreState()

    class Numbered(__import__("reportlab.pdfgen.canvas", fromlist=["Canvas"]).Canvas):
        """Draws 'Page x of y' once the page count is known."""

        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for st in self._pages:
                self.__dict__.update(st)
                if self._pageNumber > 1:
                    self.setFont("Helvetica", 7.5)
                    self.setFillColor(C(GREY))
                    self.drawRightString(W - M, 9 * mm, f"Page {self._pageNumber} of {total}")
                super().showPage()
            super().save()

    frame = Frame(M, 20 * mm, W - 2 * M, H - 42 * mm, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    cover_frame = Frame(M, 40 * mm, W - 2 * M, H - 140 * mm, id="c", leftPadding=0, rightPadding=0)
    doc.addPageTemplates([PageTemplate("cover", [cover_frame], onPage=cover_page),
                          PageTemplate("normal", [frame], onPage=normal_page)])
    CW = W - 2 * M

    # ---------------- chart helpers
    from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
    from reportlab.graphics.charts.piecharts import Pie
    from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String, Wedge

    def gauge(value: int, grade: str, label: str, size=58 * mm) -> Drawing:
        d = Drawing(size, size * 0.66)
        cx, cy, r = size / 2, size * 0.12, size * 0.44
        d.add(Wedge(cx, cy, r, 0, 180, fillColor=C(RULE), strokeColor=None))
        d.add(Wedge(cx, cy, r, 180 - 1.8 * max(0, min(100, value)), 180, fillColor=C(_grade_color(grade)), strokeColor=None))
        d.add(Wedge(cx, cy, r * 0.68, 0, 180, fillColor=colors.white, strokeColor=None))
        d.add(String(cx, cy + r * 0.25, str(value), fontName="Helvetica-Bold", fontSize=size * 0.2, textAnchor="middle", fillColor=C(INK)))
        d.add(String(cx, cy + r * 0.04, f"/100 · grade {grade}", fontName="Helvetica", fontSize=8, textAnchor="middle", fillColor=C(GREY)))
        d.add(String(cx, cy - 11, label, fontName="Helvetica-Bold", fontSize=9, textAnchor="middle", fillColor=C(_grade_color(grade))))
        return d

    def hbar(labels, values, width=CW, color=ORANGE, max_v=100, fmt="%d%%", target=None) -> Drawing:
        h = 16 + 17 * len(labels)
        d = Drawing(width, h + 14)
        ch = HorizontalBarChart()
        ch.x, ch.y, ch.width, ch.height = 165, 10, width - 200, h
        ch.data = [list(values)]
        ch.categoryAxis.categoryNames = [(str(x)[:37] + "...") if len(str(x)) > 40 else str(x) for x in labels]
        ch.categoryAxis.labels.fontName, ch.categoryAxis.labels.fontSize = "Helvetica", 8
        ch.categoryAxis.labels.fillColor = C(INK)
        ch.categoryAxis.reverseDirection = 1
        ch.categoryAxis.strokeColor = C(RULE)
        ch.valueAxis.valueMin, ch.valueAxis.valueMax = 0, max_v
        ch.valueAxis.valueStep = max(1, max_v // 5)
        ch.valueAxis.labels.fontName, ch.valueAxis.labels.fontSize, ch.valueAxis.labels.fillColor = "Helvetica", 7, C(GREY_MID)
        ch.valueAxis.strokeColor = C(RULE)
        ch.valueAxis.visibleGrid, ch.valueAxis.gridStrokeColor = 1, C(GREY_LIGHT)
        ch.bars[0].fillColor, ch.bars[0].strokeColor = C(color), None
        ch.barWidth = 9
        ch.barLabelFormat = fmt
        ch.barLabels.fontSize, ch.barLabels.fontName, ch.barLabels.fillColor = 7.5, "Helvetica-Bold", C(INK)
        ch.barLabels.nudge = 12
        d.add(ch)
        if target is not None:
            x = ch.x + ch.width * target / max_v
            d.add(Line(x, ch.y, x, ch.y + ch.height, strokeColor=C(GREY), strokeDashArray=[2, 2], strokeWidth=0.8))
            d.add(String(x, ch.y + ch.height + 3, f"target {target}", fontName="Helvetica", fontSize=6.5, fillColor=C(GREY), textAnchor="middle"))
        return d

    def vbar(labels, series, names, fills, width=CW, height=150, stacked=True, max_v=None, step=None) -> Drawing:
        d = Drawing(width, height + 40)
        ch = VerticalBarChart()
        ch.x, ch.y, ch.width, ch.height = 36, 34, width - 60, height
        ch.data = [list(s) for s in series]
        ch.categoryAxis.categoryNames = [str(x)[:16] for x in labels]
        ch.categoryAxis.labels.fontName, ch.categoryAxis.labels.fontSize, ch.categoryAxis.labels.fillColor = "Helvetica", 7.5, C(INK)
        ch.categoryAxis.strokeColor = C(RULE)
        if stacked:
            ch.categoryAxis.style = "stacked"
        top = max_v or max(1, max((sum(col) if stacked else max(col)) for col in zip(*series)) if series and series[0] else 1)
        ch.valueAxis.valueMin, ch.valueAxis.valueMax = 0, top
        ch.valueAxis.valueStep = step or max(1, round(top / 5))
        ch.valueAxis.labels.fontName, ch.valueAxis.labels.fontSize, ch.valueAxis.labels.fillColor = "Helvetica", 7, C(GREY_MID)
        ch.valueAxis.strokeColor = C(RULE)
        ch.valueAxis.visibleGrid, ch.valueAxis.gridStrokeColor = 1, C(GREY_LIGHT)
        ch.barSpacing, ch.groupSpacing = 1, 14
        for i, f in enumerate(fills):
            ch.bars[i].fillColor, ch.bars[i].strokeColor = C(f), None
        d.add(ch)
        _legend(d, names, fills, 36, 6)
        return d

    def donut(values, names, fills, size=46 * mm, center="") -> Drawing:
        d = Drawing(size + 42 * mm, size)
        p = Pie()
        p.x, p.y, p.width, p.height = 4, 4, size - 8, size - 8
        vals = [v for v in values]
        p.data = vals if sum(vals) else [1]
        p.innerRadiusFraction = 0.58
        p.simpleLabels, p.labels = 1, None
        p.slices.strokeColor, p.slices.strokeWidth = colors.white, 1.5
        for i, f in enumerate(fills if sum(vals) else [RULE]):
            p.slices[i].fillColor = C(f)
        d.add(p)
        d.add(String(size / 2, size / 2 - 5, center, fontName="Helvetica-Bold", fontSize=14, textAnchor="middle", fillColor=C(INK)))
        y = size - 18
        for n, v, f in zip(names, values, fills):
            d.add(Rect(size + 6 * mm, y, 8, 8, fillColor=C(f), strokeColor=None))
            pct = f"{round(100 * v / sum(values))}%" if sum(values) else "0%"
            d.add(String(size + 6 * mm + 13, y + 1, f"{n}: {v} ({pct})", fontName="Helvetica", fontSize=8.5, fillColor=C(INK)))
            y -= 15
        return d

    def _legend(d, names, fills, x, y):
        for n, f in zip(names, fills):
            d.add(Rect(x, y, 8, 8, fillColor=C(f), strokeColor=None))
            d.add(String(x + 12, y + 1, n, fontName="Helvetica", fontSize=7.5, fillColor=C(INK)))
            x += 16 + 5.2 * len(n)

    def tiles(items) -> Table:
        cells = []
        for big, small_txt, col in items:
            cells.append([Paragraph(f"<font size=18 color='{col}'><b>{_t(big)}</b></font>", base),
                          Paragraph(_t(small_txt), small)])
        t = Table([[c[0] for c in cells], [c[1] for c in cells]], colWidths=[CW / len(items)] * len(items),
                  rowHeights=[26, None])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(GREY_LIGHT)),
                               ("LINEBEFORE", (1, 0), (-1, -1), 2, colors.white),
                               ("LINEABOVE", (0, 0), (-1, 0), 2.2, C(ORANGE)),
                               ("LEFTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, 0), 8),
                               ("BOTTOMPADDING", (0, -1), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    def table(rows, widths, header=True, zebra=True, style_extra=None) -> Table:
        data = []
        for r_i, r in enumerate(rows):
            data.append([x if not isinstance(x, str) else Paragraph(_t(x), cell_h if (header and r_i == 0) else cell)
                         for x in r])
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0, splitByRow=1)
        st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 5),
              ("RIGHTPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 4),
              ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LINEBELOW", (0, 0), (-1, -1), 0.4, C(RULE))]
        if header:
            st += [("BACKGROUND", (0, 0), (-1, 0), C(INK))]
        if zebra:
            for i in range(1 if header else 0, len(rows)):
                if i % 2 == 0:
                    st.append(("BACKGROUND", (0, i), (-1, i), C(GREY_LIGHT)))
        t.setStyle(TableStyle(st + (style_extra or [])))
        return t

    def pill(text, color) -> Paragraph:
        return Paragraph(f"<font color='{color}'><b>{_t(text)}</b></font>", cell)

    # ---------------- numbers used throughout
    counts = sc["counts"]
    n_q = sum(len(ph["questions"]) for ph in phases)
    web = [e for e in eps if e.get("kind") == "web"]
    mail = [e for e in eps if e.get("kind") == "mail"]
    pq_web = sum(1 for e in web if e.get("pq_key_exchange"))
    reach = [e for e in eps if e.get("reachable")]
    sev = {k: sum(1 for f in findings if f["severity"] == k) for k in ("high", "medium", "info")}

    st: list = []
    # ================= cover
    st += [NextPageTemplate("normal"), Spacer(1, 6 * mm)]
    cover_tbl = Table([[gauge(sc["score"], sc["grade"], sc["label"], 70 * mm),
                        [Paragraph("<b>At a glance</b>", h3),
                         Paragraph(f"Readiness score <b>{sc['score']}/100</b>, grade <b>{sc['grade']}</b> ({_t(sc['label'])}).", body),
                         Paragraph(f"<b>{counts['answered']}</b> of {n_q} official questions answered, "
                                   f"<b>{counts['partial']}</b> partly, <b>{counts['not_answered']}</b> open.", body),
                         Paragraph(f"<b>{pq_web}</b> of {len(web)} web endpoints accept post-quantum key exchange"
                                   + (f"; <b>{sum(1 for e in mail if e.get('pq_key_exchange'))}</b> of {len(mail)} mail servers." if mail else "."), body),
                         Paragraph(f"<b>{sev['high']}</b> high and <b>{sev['medium']}</b> medium findings"
                                   f" ({sum(1 for f in findings if f['kind'] == 'contradiction')} contradictions).", body)]]],
                      colWidths=[78 * mm, CW - 78 * mm])
    cover_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                                   ("BOX", (0, 0), (-1, -1), 0.5, C(RULE)), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                                   ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]))
    st += [cover_tbl, PageBreak()]

    # ================= contents
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("toc1", parent=base, fontName="Helvetica-Bold", fontSize=10, leading=15, leftIndent=0),
                       ParagraphStyle("toc2", parent=base, fontSize=8.5, leading=12, leftIndent=14, textColor=C(GREY))]
    toc.dotsMinLevel = 0
    st += [Paragraph("Contents", ParagraphStyle("ct", parent=h1)),
           Paragraph(f"<b>Important.</b> {AI_NOTICE} Answers are drawn only from the documents supplied and from public "
                     "endpoints that could be reached; every statement carries a reference so it can be verified.", callout),
           toc, PageBreak()]

    # ================= 1 executive summary
    st.append(Paragraph("1  Executive summary", h1))
    st.append(Paragraph("1.1  Overall result", h2))
    st.append(Paragraph(
        f"{_t(vendor)} scores <b>{sc['score']}/100</b> (grade {sc['grade']}, <i>{_t(sc['label'])}</i>) for post-quantum "
        f"readiness. The score combines what the vendor documents ({sc['documents']}%) with what could be observed on "
        "its public endpoints" + (f" ({sc['observed']}%)" if sc.get("observed") is not None else " (nothing observable)")
        + (f", less {sc['penalty']} points for contradictions between the two" if sc.get("penalty") else "") + ".", body))
    st.append(tiles([(f"{sc['score']}", f"Readiness score, grade {sc['grade']}", _grade_color(sc["grade"])),
                     (f"{counts['answered']}/{n_q}", "Official questions fully answered", INK),
                     (f"{pq_web}/{len(web)}", "Web endpoints with post-quantum key exchange", GOOD if web and pq_web == len(web) else WARN),
                     (f"{sev['high']}", "High-severity findings", BAD if sev["high"] else GOOD)]))
    st.append(Spacer(1, 8))
    st.append(Paragraph("1.2  Key findings", h2))
    if findings:
        rows = [["Severity", "Finding", "What it means"]]
        for f in findings[:6]:
            rows.append([pill(f["severity"].upper(), SEV_COLOR[f["severity"]]), Paragraph(f"<b>{_t(f['title'])}</b>", cell),
                         f["detail"]])
        st.append(table(rows, [20 * mm, 62 * mm, CW - 82 * mm]))
    else:
        st.append(Paragraph("No gaps were found.", body))
    st.append(Paragraph("1.3  Recommended next steps", h2))
    seen, steps = set(), []
    for f in findings:
        if f["kind"] not in seen and f["kind"] in NEXT_STEP:
            seen.add(f["kind"])
            steps.append(NEXT_STEP[f["kind"]])
    steps.append("Send the approved follow-up questions (section 7) and re-run this assessment when the vendor replies.")
    for i, s in enumerate(steps, 1):
        st.append(Paragraph(f"<b>{i}.</b> {_t(s)}", body))
    st.append(PageBreak())

    # ================= 2 readiness score
    st.append(Paragraph("2  Readiness score", h1))
    st.append(Paragraph("2.1  How the score is built", h2))
    st.append(Paragraph("Documented answers weigh 60% (priority questions count double), observed evidence 40% "
                        "(web post-quantum key exchange, mail, TLS 1.3 and post-quantum certificates). Each contradiction "
                        "between a claim and the scan removes 5 points, at most 15.", body))
    comp_l = ["Documented answers", "Observed on endpoints", "Contradiction penalty", "Final score"]
    comp_v = [sc["documents"], sc["observed"] or 0, sc.get("penalty") or 0, sc["score"]]
    st.append(hbar(comp_l, comp_v, fmt="%d"))
    st.append(Paragraph("Figure 1. Score components (percent, except penalty and score in points).", caption))
    st.append(Paragraph("2.2  Readiness by phase of the official questions", h2))
    names = [ph["name"] for ph in phases]
    st.append(hbar(names, [sc["phases"].get(ph["id"], 0) for ph in phases], target=80))
    st.append(Paragraph("Figure 2. Share of each phase answered (weighted). A dashed line marks 80%.", caption))
    st.append(CondPageBreak(80 * mm))
    st.append(Paragraph("2.3  Answer coverage", h2))
    by = {k: [sum(1 for q in ph["questions"] if answers.get(q["id"], {}).get("status", "not_answered") == k) for ph in phases]
          for k in ("answered", "partial", "not_answered")}
    pair = Table([[donut([counts["answered"], counts["partial"], counts["not_answered"]], ["Answered", "Partial", "Open"],
                         [GOOD, WARN, BAD], center=f"{n_q}"),
                   vbar([{"implement": "Impl.", "communicate": "Comm."}.get(ph["id"], ph["id"].title()) for ph in phases], [by["answered"], by["partial"], by["not_answered"]],
                        ["Answered", "Partial", "Open"], [GOOD, WARN, BAD], width=CW * 0.52, height=100)]],
                 colWidths=[CW * 0.46, CW * 0.54])
    pair.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    st.append(pair)
    st.append(Paragraph(f"Figure 3. Status of the {n_q} official questions (left) and by phase (right).", caption))
    st.append(PageBreak())

    # ================= 3 scan
    st.append(Paragraph("3  Live technical scan", h1))
    st.append(Paragraph("3.1  Post-quantum coverage", h2))
    if eps:
        st.append(Paragraph(
            f"{len(eps)} endpoint(s) were probed{' (recorded sample scan)' if a.get('recorded') or a.get('recorded_scan') else ''}; "
            f"{len(reach)} answered. An endpoint counts as post-quantum when it accepts a hybrid ML-KEM key-exchange "
            "group in TLS 1.3.", body))
        kinds = [("Web", web), ("Mail", mail)]
        pq = [sum(1 for e in g if e.get("pq_key_exchange")) for _, g in kinds]
        cl = [sum(1 for e in g if e.get("reachable") and not e.get("pq_key_exchange")) for _, g in kinds]
        un = [sum(1 for e in g if not e.get("reachable")) for _, g in kinds]
        st.append(vbar([k for k, _ in kinds], [pq, cl, un], ["Post-quantum", "Classical only", "Not reachable"],
                       [GOOD, BAD, GREY_MID], width=CW * 0.62, height=110))
        st.append(Paragraph("Figure 4. Endpoints by key-exchange result.", caption))
        st.append(Paragraph("3.2  Endpoint detail", h2))
        rows = [["Endpoint", "Type", "TLS", "Post-quantum key exchange", "Certificate"]]
        for e in eps:
            c = e.get("certificate") or {}
            pqtxt = (", ".join(e.get("pq_groups") or []) or "None (classical only)") if e.get("reachable") else "Not reachable"
            rows.append([e["host"], e["kind"].title(), e.get("tls_version") or "-",
                         pill(pqtxt, GOOD if e.get("pq_key_exchange") else (BAD if e.get("reachable") else GREY_MID)),
                         f"{c.get('signature_algorithm') or '-'} {c.get('key_type') or ''}".strip()])
        st.append(table(rows, [50 * mm, 14 * mm, 16 * mm, 52 * mm, CW - 132 * mm]))
        st.append(Paragraph("3.3  TLS versions and certificates", h2))
        tls13 = sum(1 for e in reach if (e.get("tls_version") or "").endswith("1.3"))
        pqc = sum(1 for e in reach if (e.get("certificate") or {}).get("post_quantum"))
        st.append(Paragraph(f"{tls13} of {len(reach)} reachable endpoints negotiate TLS 1.3, which post-quantum key exchange "
                            f"requires. {pqc} present a post-quantum (ML-DSA) certificate; public certificate authorities do "
                            "not issue these yet, so classical certificates are expected today.", body))
        if summ.get("tls12_only"):
            st.append(Paragraph("Without TLS 1.3: " + _t(", ".join(summ["tls12_only"])), body))
    else:
        st.append(Paragraph("No endpoints were scanned.", body))
    st.append(PageBreak())

    # ================= 4 findings
    st.append(Paragraph("4  Findings", h1))
    st.append(Paragraph("4.1  Overview", h2))
    kinds_all = ["contradiction", "exposure", "missing", "timeline", "undocumented"]
    st.append(Table([[vbar(["High", "Medium", "Info"], [[sev["high"], sev["medium"], sev["info"]]], ["Findings"], [ORANGE],
                           width=CW / 2 - 4, height=100, stacked=False),
                      vbar(["Contradict.", "Exposure", "Missing", "Timeline", "Undocum."], [[sum(1 for f in findings if f["kind"] == k) for k in kinds_all]],
                           ["Findings"], [GREY], width=CW / 2 - 4, height=100, stacked=False)]],
                    colWidths=[CW / 2, CW / 2]))
    st.append(Paragraph("Figure 5. Findings by severity (left) and by type (right).", caption))
    for n, (level, title) in enumerate((("high", "High severity"), ("medium", "Medium severity"), ("info", "For information")), 2):
        group = [f for f in findings if f["severity"] == level]
        if not group:
            continue
        st.append(Paragraph(f"4.{n}  {title}", h2))
        for i, f in enumerate(group, 1):
            block = [Paragraph(f"4.{n}.{i}  {_t(f['title'])}", h3),
                     Paragraph(f"<font color='{SEV_COLOR[level]}'><b>{level.upper()}</b></font> · {_t(f['kind'].title())}"
                               + (f" · question {f['question']}" if f.get("question") else ""), small),
                     Paragraph(_t(f["detail"]), body)]
            if f.get("evidence"):
                rows = [["Source", "Evidence"]] + [[x.get("ref", ""), f"“{x.get('quote', '')}”"] for x in f["evidence"][:5]]
                block.append(table(rows, [55 * mm, CW - 55 * mm]))
            if f["kind"] in NEXT_STEP:
                block.append(Paragraph(f"<b>Recommended action.</b> {_t(NEXT_STEP[f['kind']])}", small))
            st.append(KeepTogether(block[:3]))
            st += block[3:]
            st.append(Spacer(1, 4))
    st.append(PageBreak())

    # ================= 5 answers
    st.append(Paragraph("5  Answers to the official questions", h1))
    st.append(Paragraph("Each answer is taken only from the vendor's documents, with the document and page, slide or "
                        "sheet it came from. <b>Partial</b> means vague, incomplete or only planned; <b>Open</b> means "
                        "no relevant statement was found.", body))
    for n, ph in enumerate(phases, 1):
        st.append(CondPageBreak(40 * mm))
        st.append(Paragraph(f"5.{n}  {_t(ph['name'])}  ({sc['phases'].get(ph['id'], 0)}%)", h2))
        rows = [["ID", "Question", "Status", "Answer and evidence"]]
        for q in ph["questions"]:
            x = answers.get(q["id"], {"status": "not_answered", "answer": "", "evidence": []})
            ev = "".join(f"<br/><font color='{GREY}' size=7>[{_t(e.get('ref'))}] “{_t(e.get('quote'))[:220]}”</font>"
                         for e in x.get("evidence", [])[:2])
            rows.append([Paragraph(f"<b>{q['id']}</b>" + ("<br/><font color='#C8520C' size=6.5>PRIORITY</font>" if q.get("critical") else ""), cell),
                         q["text"], pill(STATUS_LABEL.get(x["status"], "Open"), STATUS_COLOR.get(x["status"], BAD)),
                         Paragraph(_t(x.get("answer") or "-") + ev, cell)])
        st.append(table(rows, [13 * mm, 58 * mm, 17 * mm, CW - 88 * mm]))
    st.append(PageBreak())

    # ================= 6 documents
    st.append(Paragraph("6  Documents reviewed", h1))
    st.append(Paragraph("6.1  Inventory", h2))
    if docs:
        rows = [["Document", "Type", "Size", "Read", "Passages", "Notes"]]
        for d in docs:
            notes = [("Sheets: " + ", ".join(d.get("sheets", [])[:8])) if d.get("sheets") else ""] + d.get("warnings", [])[:2]
            read = f"{d.get('units', 0):,} {d.get('unit', '')}" + (f", {d['rows']:,} rows" if d.get("rows") else "")
            rows.append([d["name"], d.get("kind", ""), _size(d.get("size", 0)), read,
                         f"{d.get('passages', 0):,}", "; ".join(n for n in notes if n) or "-"])
        st.append(table(rows, [50 * mm, 18 * mm, 16 * mm, 26 * mm, 17 * mm, CW - 127 * mm]))
        cites: dict[str, int] = {d["name"]: 0 for d in docs}
        for x in answers.values():
            for e in x.get("evidence", []):
                name = (e.get("ref") or "").split(", ")[0]
                if name in cites:
                    cites[name] += 1
        st.append(Paragraph("6.2  Evidence by document", h2))
        top = sorted(cites.items(), key=lambda kv: -kv[1])[:12]
        st.append(hbar([k for k, _ in top], [v for _, v in top], color=GREY, max_v=max(5, max((v for _, v in top), default=0) + 1), fmt="%d"))
        st.append(Paragraph("Figure 6. Number of answers citing each document.", caption))
    else:
        st.append(Paragraph("No documents were supplied: every documentary question is open.", body))

    # ================= 7 email
    st.append(Paragraph("7  Follow-up to the vendor", h1))
    em = a.get("email") or {}
    status = {"approved": "Approved by the reviewer (not sent automatically)", "rejected": "Rejected by the reviewer",
              "awaiting_approval": "Awaiting the reviewer's decision"}.get(em.get("status"), "Not drafted")
    st.append(Paragraph(f"<b>Status:</b> {_t(status)}" + (f" · {_t(em.get('decided_at'))[:16].replace('T', ' ')}" if em.get("decided_at") else ""), body))
    if em:
        st.append(Paragraph(f"<b>Subject:</b> {_t(em.get('subject'))}", body))
        st.append(Paragraph(_t(em.get("body", "")).replace("\n", "<br/>"),
                            ParagraphStyle("mail", parent=cell, fontSize=8.5, leading=11.5, backColor=C(GREY_LIGHT),
                                           borderPadding=8, spaceBefore=4, spaceAfter=8)))
    st.append(PageBreak())

    # ================= appendices
    st.append(Paragraph("Appendix A  Method", h1))
    st.append(Paragraph("A.1  Live scan", h2))
    st.append(Paragraph("For each endpoint the scanner sends TLS 1.3 ClientHello messages that offer exactly one key-exchange "
                        "group and no key share. A server supporting that group replies with a HelloRetryRequest naming it; "
                        "otherwise it replies with an alert. Groups probed: X25519MLKEM768, SecP256r1MLKEM768, "
                        "SecP384r1MLKEM1024 and X25519Kyber768Draft00, with x25519 and secp256r1 as classical controls. "
                        "Mail servers are probed the same way after SMTP STARTTLS. No data is sent and no handshake completes.", body))
    st.append(Paragraph("A.2  Document review", h2))
    st.append(Paragraph("Documents (PDF, Word, PowerPoint, Excel with every sheet, CSV, text, HTML) are split into passages "
                        "with their page, slide or sheet-and-row location and indexed with BM25. For each official question "
                        "the most relevant passages are given to the AI model, which must answer only from them and quote its "
                        "evidence; an answer without a verifiable quote cannot count as fully answered. Without a model, "
                        "rules make the same judgement from the retrieved passages.", body))
    st.append(Paragraph("A.3  Scoring", h2))
    st.append(table([["Component", "Weight", "Measure"],
                     ["Documented answers", "60%", "Answered 1, partial 0.5, open 0; priority questions count double"],
                     ["Web key exchange", "40% x 50%", "Share of reachable web endpoints accepting a post-quantum group"],
                     ["Mail key exchange", "40% x 25%", "Share of mail servers accepting a post-quantum group"],
                     ["TLS 1.3", "40% x 15%", "Share of reachable endpoints negotiating TLS 1.3"],
                     ["Post-quantum certificates", "40% x 10%", "Any ML-DSA certificate observed"],
                     ["Contradictions", "-5 each", "Claim contradicted by the scan, at most -15"],
                     ["Grades", "", "A 80+ Ready · B 65+ Progressing well · C 50+ Progressing · D 35+ Early stage · E below 35"]],
                    [42 * mm, 24 * mm, CW - 66 * mm]))
    st.append(Paragraph("Appendix B  Limits and use of AI", h1))
    for s in ("Only public endpoints are observed; internal systems, firmware and hardware security modules are assessed "
              "from documents alone.",
              "Answers are only as good as the documents supplied and the AI model used. "
              + AI_NOTICE,
              "Quotes and references are given so that every statement can be checked against its source before it is "
              "relied upon or shared with the vendor.",
              "This report supports, and does not replace, professional judgement. Nothing is sent to the vendor "
              "automatically: a person approves the follow-up.",
              "Source of the questions: Australian Signals Directorate, with NSA and CISA, “Post-quantum questions to ask "
              "your vendors” (2026)."):
        st.append(Paragraph("• " + _t(s), body))

    doc.multiBuild(st, canvasmaker=Numbered)
    return buf.getvalue()


def _grade_color(g: str) -> str:
    return {"A": GOOD, "B": GOOD, "C": WARN, "D": ORANGE, "E": BAD}.get(g, GREY)


def _size(n: int) -> str:
    n = n or 0
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"
