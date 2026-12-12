"""Builds the branded PDF report of Quantum Vendor Atlas.

    python atlas/report.py      ->  docs/atlas/quantum-vendor-atlas-report.pdf

Run automatically after every monthly scan (atlas/check.py). Needs reportlab.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle,
                                PageBreak, KeepTogether, NextPageTemplate, CondPageBreak)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "docs/atlas/quantum-vendor-atlas-report.pdf"
DATA = json.loads((ROOT / "docs/atlas/tools.json").read_text(encoding="utf-8"))

AUTHOR = "Arghya Chakraborty"
STAR = '<font color="#C8520C"><b>[author]</b></font>'
BRAND = "Quantum Vendor Atlas"
PARENT = "Quantum Vendor Check"
SITE = "arghyachaks.github.io/quantum-vendor-check/atlas"
REPO = "github.com/arghyachaks/quantum-vendor-check"
LINKEDIN = "linkedin.com/in/arghya-chakraborty-a8022680"

O, O2, SOFT, SOFT2 = "#F26A1B", "#C8520C", "#FFF0E6", "#FFD9C2"
INK, GREY, MUTE, LINE, BG = "#23272E", "#5B616B", "#8A9099", "#ECE7E2", "#FBF8F5"
GOOD, GOODBG, AMBER = "#2E8B57", "#E6F4EC", "#FFF7D6"
C = colors.HexColor
W, H = A4
M = 18 * mm
CW = W - 2 * M
IST = timezone(timedelta(hours=5, minutes=30))


def fmt(iso):
    return datetime.fromisoformat(iso).astimezone(IST).strftime("%d %b %Y, %H:%M IST") if iso else "pending"


# ---------------- styles
base = ParagraphStyle("b", fontName="Helvetica", fontSize=9.2, leading=13, textColor=C(INK), alignment=TA_LEFT)
S = {
    "body": base,
    "small": ParagraphStyle("s", parent=base, fontSize=8, leading=11, textColor=C(GREY)),
    "tiny": ParagraphStyle("t", parent=base, fontSize=7.2, leading=9.6, textColor=C(GREY)),
    "h1": ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=19, leading=23, spaceAfter=4, textColor=C(INK)),
    "h2": ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=13, leading=17, spaceBefore=10, spaceAfter=4, textColor=C(O2)),
    "h3": ParagraphStyle("h3", parent=base, fontName="Helvetica-Bold", fontSize=10.5, leading=13.5, spaceAfter=1, textColor=C(INK)),
    "kick": ParagraphStyle("k", parent=base, fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=C(O2)),
    "cell": ParagraphStyle("c", parent=base, fontSize=7.8, leading=10),
    "cellb": ParagraphStyle("cb", parent=base, fontName="Helvetica-Bold", fontSize=7.8, leading=10),
    "th": ParagraphStyle("th", parent=base, fontName="Helvetica-Bold", fontSize=7.6, leading=9.6, textColor=colors.white),
    "note": ParagraphStyle("n", parent=base, fontSize=8.4, leading=12, textColor=C("#5A4A00"), backColor=C(AMBER),
                           borderPadding=(7, 9, 7, 9), borderColor=C("#F3E2A0"), borderWidth=0.6, spaceBefore=6, spaceAfter=10),
    "call": ParagraphStyle("cl", parent=base, fontSize=9, leading=13, backColor=C(SOFT), borderPadding=(7, 9, 7, 9),
                           spaceBefore=4, spaceAfter=10),
}
P = lambda t, s="body": Paragraph(t, S[s])
E = lambda t: escape(str(t or ""))
AI_NOTICE = DATA.get("ai_notice") or "Researched and compiled by an AI agent from public sources. AI can make mistakes: check the linked sources."


def link(url, text=None):
    return f'<a href="{E(url)}" color="{O2}">{E(text or url)}</a>'


def host(u):
    return u.split("//", 1)[-1].split("/", 1)[0].replace("www.", "")


# ---------------- page furniture
def mark(c, x, y, s=14):
    c.setFillColor(C(O)); c.roundRect(x, y, s, s, s * 0.28, stroke=0, fill=1)
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", s * 0.62)
    c.drawCentredString(x + s / 2, y + s * 0.28, "Q")


def on_page(c, doc):
    c.saveState()
    mark(c, M, H - 13 * mm, 11)
    c.setFont("Helvetica-Bold", 8.5); c.setFillColor(C(INK)); c.drawString(M + 15, H - 13 * mm + 3, BRAND)
    c.setFont("Helvetica", 8); c.setFillColor(C(GREY))
    c.drawRightString(W - M, H - 13 * mm + 3, f"{PARENT}  ·  {AUTHOR}")
    c.setStrokeColor(C(O)); c.setLineWidth(1.2); c.line(M, H - 15.5 * mm, W - M, H - 15.5 * mm)
    c.setStrokeColor(C(LINE)); c.setLineWidth(0.6); c.line(M, 14 * mm, W - M, 14 * mm)
    c.setFont("Helvetica", 7); c.setFillColor(C(MUTE))
    c.drawString(M, 10 * mm, "AI-researched from public sources and curated by Arghya Chakraborty. AI can make mistakes: check sources.")
    c.drawString(M, 7 * mm, f"{SITE}  ·  CC BY 4.0")
    c.setFont("Helvetica-Bold", 8); c.setFillColor(C(INK)); c.drawRightString(W - M, 8.5 * mm, str(doc.page))
    c.restoreState()


def on_cover(c, doc):
    c.saveState()
    c.setFillColor(C(BG)); c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(C(O)); c.rect(0, H - 92 * mm, W, 92 * mm, stroke=0, fill=1)
    c.setFillColor(C(O2)); c.rect(0, H - 95 * mm, W, 3 * mm, stroke=0, fill=1)
    # brand
    c.setFillColor(colors.white); c.roundRect(M, H - 30 * mm, 13 * mm, 13 * mm, 3.5 * mm, stroke=0, fill=1)
    c.setFillColor(C(O)); c.setFont("Helvetica-Bold", 22); c.drawCentredString(M + 6.5 * mm, H - 26 * mm, "Q")
    c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 12); c.drawString(M + 17 * mm, H - 22 * mm, PARENT.upper())
    c.setFont("Helvetica", 9.5); c.drawString(M + 17 * mm, H - 27.5 * mm, "One stop for post-quantum vendor readiness")
    c.setFont("Helvetica-Bold", 34); c.drawString(M, H - 55 * mm, BRAND)
    c.setFont("Helvetica", 14)
    c.drawString(M, H - 64 * mm, "Every tool that finds where cryptography is used, in one place")
    c.setFont("Helvetica", 10.5)
    c.drawString(M, H - 76 * mm, "Directory report: crypto-discovery and CBOM tools for post-quantum migration")
    # footer block
    c.setFillColor(C(INK)); c.setFont("Helvetica-Bold", 10.5); c.drawString(M, 40 * mm, f"Prepared by {AUTHOR}")
    c.setFont("Helvetica", 9); c.setFillColor(C(GREY))
    c.drawString(M, 34.5 * mm, f"{LINKEDIN}  ·  {REPO}")
    c.drawString(M, 29.5 * mm, f"Live, searchable version: {SITE}")
    c.setStrokeColor(C(O)); c.setLineWidth(2); c.line(M, 45 * mm, M + 30 * mm, 45 * mm)
    c.setFont("Helvetica", 7.5); c.setFillColor(C(MUTE))
    c.drawString(M, 15 * mm, "AI-researched from public sources and curated by the author. Not an endorsement of any product. Data CC BY 4.0.")
    c.restoreState()


# ---------------- charts
def hbar(rows, width=CW * 0.46, color=O, lw=100):
    rh = 15
    mx = max(v for _, v in rows) or 1
    d = Drawing(width, rh * len(rows) + 4)
    for i, (lab, v) in enumerate(rows):
        y = d.height - (i + 1) * rh
        d.add(String(0, y + 4, lab, fontName="Helvetica", fontSize=7.4, fillColor=C(INK)))
        bw = width - lw - 22
        d.add(Rect(lw, y + 3, bw, 8, fillColor=C("#F3F1EE"), strokeColor=None, rx=3, ry=3))
        d.add(Rect(lw, y + 3, max(2, bw * v / mx), 8, fillColor=C(color), strokeColor=None, rx=3, ry=3))
        d.add(String(width - 2, y + 4, str(v), fontName="Helvetica-Bold", fontSize=7.8, fillColor=C(INK), textAnchor="end"))
    return d


def tiles(items):
    cells = [[Paragraph(f'<font size="17"><b>{E(v)}</b></font><br/><font size="7.6" color="{GREY}">{E(t)}</font>', base)
              for v, t in items]]
    t = Table(cells, colWidths=[CW / len(items)] * len(items), rowHeights=[19 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.white), ("BOX", (0, 0), (-1, -1), 0.6, C(LINE)),
                           ("INNERGRID", (0, 0), (-1, -1), 0.6, C(LINE)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("LINEABOVE", (0, 0), (-1, 0), 2, C(O))]))
    return t


def table(head, rows, widths, zebra=True):
    data = [[P(h, "th") for h in head]] + rows
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), C(INK)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LINEBELOW", (0, 1), (-1, -1), 0.4, C(LINE)), ("TOPPADDING", (0, 0), (-1, -1), 4),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if zebra:
        st += [("BACKGROUND", (0, i), (-1, i), C("#FCFAF8")) for i in range(2, len(data), 2)]
    t.setStyle(TableStyle(st))
    return t


# ---------------- content
def build():
    st, tools, A, SURF = DATA["stats"], DATA["tools"], DATA["aisles"], DATA["surfaces"]
    stat = DATA.get("status") or {}
    sname = {s["id"]: s["name"] for s in SURF}
    now = datetime.now(IST)
    flow = [Spacer(1, 150 * mm)]
    meta = [["Report generated", now.strftime("%d %b %Y")],
            ["Last automatic scan", fmt(stat.get("last_checked"))],
            ["Next automatic scan", fmt(stat.get("next_check"))],
            ["Source links reachable", f'{stat.get("links_ok", 0) + stat.get("links_blocked", 0)} of {stat.get("links_total", "?")}' if stat else "pending"],
            ["Entries reviewed by hand", DATA.get("verified", "")]]
    mt = Table([[P(f'<font color="{GREY}">{a}</font>', "small"), P(f"<b>{E(b)}</b>", "small")] for a, b in meta],
               colWidths=[45 * mm, 70 * mm])
    mt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, C(LINE)), ("TOPPADDING", (0, 0), (-1, -1), 3),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    flow += [mt, NextPageTemplate("body"), PageBreak()]

    # contents + summary
    flow += [P("CONTENTS", "kick"), Spacer(1, 3)]
    secs = ["Executive summary", "Market coverage", "Regulations and deadlines", "Directory by aisle",
            "Comparison matrix", "Market timeline", "Method, freshness and disclaimer"]
    flow += [P(f'<font color="{O2}"><b>{i}</b></font>&nbsp;&nbsp;&nbsp;{s}') for i, s in enumerate(secs, 1)]
    flow += [Spacer(1, 6), P(f"<b>AI research notice.</b> {E(AI_NOTICE)}", "note")]

    flow += [P("1&nbsp;&nbsp;Executive summary", "h2"),
             P("Every post-quantum migration starts with the same step: <b>find where cryptography is used</b>. "
               f"This report maps <b>{st['total']}</b> products, open-source tools and services that discover cryptography "
               "and build a cryptographic bill of materials (CBOM), grouped into aisles by where they look."),
             Spacer(1, 6),
             tiles([(st["total"], "entries"), (st["open_source"], "open source"), (st["commercial"], "commercial"),
                    (f'{st["cbom_yes"]}/{st["products"]}', "produce or ingest a CBOM"), (len(A), "aisles")]),
             Spacer(1, 8), P("<b>What the market says</b>", "h3")]
    for m in DATA["market"]:
        flow.append(P(f'<font color="{O2}"><b>{E(m["value"])}</b></font>&nbsp; {E(m["text"])}. '
                      f'<font size="7.6" color="{GREY}">Source: {link(m["url"], m["source"])}</font>'))
    flow += [Spacer(1, 4), P("<b>How to choose</b>", "h3"),
             P("• <b>Start where your cryptography lives.</b> Code scanners see what developers shipped; network tools see "
               "what is negotiated; endpoint tools see what runs; certificate and key tools see your PKI and vaults. "
               "Most organisations need two or three aisles."),
             P("• <b>Insist on a CBOM</b> (CycloneDX 1.6 or later) so tools can be combined without lock-in."),
             P("• <b>Try open source first</b> (CBOMkit, pqcscan, pqaudit) to size the problem before buying a platform.")]

    # coverage
    flow += [CondPageBreak(90 * mm), P("2&nbsp;&nbsp;Market coverage", "h2"),
             P("Products stating full coverage of each place where cryptography lives (partial coverage and services excluded), "
               "and entries per aisle.", "small"), Spacer(1, 4)]
    c1 = hbar([(s["name"], st["by_surface"][s["id"]]) for s in SURF], CW * 0.46, lw=92)
    c2 = hbar([(a["name"], st["by_aisle"][k]) for k, a in A.items()], CW * 0.46, color=INK, lw=112)
    ct = Table([[P("<b>By place covered</b>", "small"), P("<b>By aisle</b>", "small")], [c1, c2]], colWidths=[CW * 0.5, CW * 0.5])
    ct.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    flow += [ct]

    # regulations
    flow += [CondPageBreak(70 * mm), P("3&nbsp;&nbsp;Regulations and deadlines", "h2"),
             P("The official guidance behind every inventory and vendor assessment.", "small"), Spacer(1, 4)]
    rows = [[P(f'<b>{E(g["region"])}</b><br/><font color="{GREY}">{E(g["body"])}</font>', "cell"),
             P(link(g["url"], g["title"]), "cellb"), P(E(g["what"]), "cell"),
             P(f'<font color="{O2}"><b>{E(g["dates"])}</b></font>', "cell")] for g in DATA.get("regulations", [])]
    flow += [table(["Region · body", "Guidance", "What it means", "Key dates"], rows, [30 * mm, 42 * mm, 70 * mm, CW - 142 * mm])]

    # directory
    flow += [PageBreak(), P("4&nbsp;&nbsp;Directory by aisle", "h2"),
             P("Capabilities are as stated by the linked sources, not tested. " + STAR + " marks the author's own project.", "small")]
    kind = {"open-source": "Open source", "commercial": "Commercial", "service": "Service", "research": "Research"}
    cb = {"yes": "Produces CBOM", "import": "Ingests CBOM", "partial": "Partial CBOM", "no": "No CBOM", "unknown": "CBOM not stated"}
    for k, a in A.items():
        items = sorted([t for t in tools if t["aisle"] == k], key=lambda t: t["name"].lower())
        flow += [CondPageBreak(45 * mm), Spacer(1, 4),
                 P(f'{E(a["name"])} <font color="{GREY}" size="9">({len(items)})</font>', "h3"),
                 P(E(a["desc"]), "small"), Spacer(1, 3)]
        for t in items:
            covers = ", ".join(sname[s] + (" (partial)" if v == "partial" else "") for s, v in t["surfaces"].items())
            lic = kind.get(t["kind"], t["kind"]) + (f' · {t["licence"]}' if t["kind"] == "open-source" and t["licence"] != "Open source" else "")
            srcs = " · ".join(link(u, host(u)) for u in t["sources"])
            block = [P(f'<b>{E(t["name"])}</b>{" " + STAR if t.get("own") else ""}&nbsp;&nbsp;<font color="{GREY}">{E(t["vendor"])}</font>', "body"),
                     P(f'<font color="{O2}">{E(lic)}  ·  {cb.get(t["cbom"], "")}</font>'
                       + (f'  ·  <font color="#8A6A00">{E(t["news"])}</font>' if t.get("news") else ""), "small"),
                     P(E(t["summary"]), "cell"),
                     P(f'<b>Covers:</b> {E(covers) or "not stated"}&nbsp;&nbsp; <b>Deployment:</b> {E(" · ".join(t["deploy"]))}'
                       f'&nbsp;&nbsp; <b>Pricing:</b> {E(t["pricing"])}', "tiny")]
            if t.get("notes"):
                block.append(P(f'<b>Note:</b> {E(t["notes"])}', "tiny"))
            block.append(P(f"<b>Sources:</b> {srcs}", "tiny"))
            inner = Table([[block]], colWidths=[CW])
            inner.setStyle(TableStyle([("LINEBEFORE", (0, 0), (0, -1), 2, C(O if t.get("own") else SOFT2)),
                                       ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 3),
                                       ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
            flow += [KeepTogether([inner]), Spacer(1, 3)]

    # matrix
    ab = {"code": "Code", "binaries": "Bin", "network": "Net", "probe": "Probe", "certs": "Cert", "keys": "Keys",
          "cloud": "Cloud", "config": "Conf", "ot": "OT"}
    flow += [PageBreak(), P("5&nbsp;&nbsp;Comparison matrix", "h2"),
             P(f'<font color="{GOOD}"><b>Yes</b></font> = stated capability · <font color="{GREY}">Part</font> = partial · blank' " = not stated. Bin = binaries and containers, Probe = live endpoint "
               "probing, Conf = configuration.", "small"), Spacer(1, 4)]
    mark_ = {"yes": f'<font color="{GOOD}" size="6.8"><b>Yes</b></font>', "partial": f'<font color="{GREY}" size="6.8">Part</font>'}
    cbm = {"yes": "Yes", "import": "Import", "partial": "Part", "no": "No", "unknown": "?"}
    rows = []
    for k in A:
        for t in sorted([t for t in tools if t["aisle"] == k], key=lambda t: t["name"].lower()):
            rows.append([P(f'<b>{E(t["name"])}</b><br/><font size="6.6" color="{GREY}">{E(t["vendor"])}</font>', "cell")]
                        + [P(mark_.get(t["surfaces"].get(s["id"]), ""), "cell") for s in SURF]
                        + [P(cbm[t["cbom"]], "cell")])
    wn = 50 * mm
    rest = (CW - wn - 13 * mm) / len(SURF)
    mt = table(["Product"] + [ab[s["id"]] for s in SURF] + ["CBOM"], rows, [wn] + [rest] * len(SURF) + [13 * mm])
    mt.setStyle(TableStyle([("ALIGN", (1, 0), (-1, -1), "CENTER"), ("LEFTPADDING", (1, 0), (-1, -1), 1), ("RIGHTPADDING", (1, 0), (-1, -1), 1)]))
    flow += [mt]

    # timeline + method
    flow += [CondPageBreak(60 * mm), P("6&nbsp;&nbsp;Market timeline", "h2")]
    flow += [P(f'<font color="{O2}"><b>{E(x["when"])}</b></font>&nbsp;&nbsp; {link(x["url"], x["text"])}') for x in DATA["timeline"]]
    flow += [CondPageBreak(70 * mm), P("7&nbsp;&nbsp;Method, freshness and disclaimer", "h2"),
             P("Every entry was researched and summarised by an AI agent (Claude) from public sources: vendor product pages, "
               "documentation and press releases, NIST and government material, open-source repositories and independent "
               f"overviews. The entries were curated by {AUTHOR}. Capabilities are recorded <b>as claimed</b> by those sources "
               "and have not been tested. A blank capability means <i>not stated</i>, not <i>absent</i>."),
             P(f"<b>Freshness.</b> An automatic job runs on the 1st of every month at 09:00 IST. It visits every source link, "
               f"records which still work, and republishes the website and this report. Last scan: <b>{fmt(stat.get('last_checked'))}</b>. "
               f"Next scan: <b>{fmt(stat.get('next_check'))}</b>. New products are added by hand or by pull request."),
             P("<b>Neutrality.</b> No vendor paid to be listed and no listing is an endorsement. Quantum Vendor Check, marked " + STAR + ", "
               "is the author's own open-source project and is listed for completeness. Product and company names are "
               "trademarks of their respective owners."),
             P(f"<b>AI research notice.</b> {E(AI_NOTICE)}", "note"),
             P(f"<b>Corrections and additions:</b> open an issue or pull request at {link('https://' + REPO, REPO)}. "
               f"Live version: {link('https://' + SITE + '/', SITE)}. Data licensed CC BY 4.0.", "small")]
    return flow


def main():
    doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=M, rightMargin=M, topMargin=22 * mm, bottomMargin=20 * mm,
                          title=f"{BRAND}: crypto-discovery tools directory", author=AUTHOR,
                          subject="Tools that find where cryptography is used, for post-quantum migration",
                          creator=f"{PARENT} · atlas/report.py")
    cover = Frame(M, 18 * mm, CW, H - 36 * mm, id="cover", showBoundary=0)
    body = Frame(M, 18 * mm, CW, H - 40 * mm, id="body", showBoundary=0)
    doc.addPageTemplates([PageTemplate("cover", [cover], onPage=on_cover), PageTemplate("body", [body], onPage=on_page)])
    doc.build(build())
    print("wrote", OUT.relative_to(ROOT))


main()
