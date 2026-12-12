"""Builds the branded PDF report of Quantum Vendor Atlas.

    python atlas/report.py      ->  docs/atlas/quantum-vendor-atlas-report.pdf

Run automatically after every monthly scan (atlas/check.py). Needs reportlab.
Fonts: DM Sans (SIL Open Font License, atlas/fonts/OFL.txt), embedded in the PDF.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String, Wedge
from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "docs/atlas/quantum-vendor-atlas-report.pdf"
DATA = json.loads((ROOT / "docs/atlas/tools.json").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- fonts
F = HERE / "fonts"
for name, file in [("DM", "Regular"), ("DM-Md", "Medium"), ("DM-Sb", "SemiBold"), ("DM-B", "Bold"),
                   ("DM-XB", "ExtraBold"), ("DM-I", "Italic")]:
    pdfmetrics.registerFont(TTFont(name, str(F / f"DMSans-{file}.ttf")))
addMapping("DM", 0, 0, "DM"); addMapping("DM", 1, 0, "DM-B"); addMapping("DM", 0, 1, "DM-I"); addMapping("DM", 1, 1, "DM-B")
addMapping("DM-Sb", 0, 0, "DM-Sb"); addMapping("DM-Sb", 1, 0, "DM-XB"); addMapping("DM-Sb", 0, 1, "DM-I"); addMapping("DM-Sb", 1, 1, "DM-XB")
addMapping("DM-B", 0, 0, "DM-B"); addMapping("DM-B", 1, 0, "DM-XB"); addMapping("DM-B", 0, 1, "DM-I"); addMapping("DM-B", 1, 1, "DM-XB")

# ---------------------------------------------------------------- brand
AUTHOR, BRAND, PARENT = "Arghya Chakraborty", "Quantum Vendor Atlas", "Quantum Vendor Check"
SITE = "arghyachaks.github.io/quantum-vendor-check/atlas"
REPO = "github.com/arghyachaks/quantum-vendor-check"
LINKEDIN = "linkedin.com/in/arghya-chakraborty-a8022680"
O, O2, SOFT, SOFT2 = "#F26A1B", "#C8520C", "#FFF0E6", "#FFD9C2"
INK, INK2, GREY, MUTE, LINE, BG = "#23272E", "#3A3F47", "#5B616B", "#8A9099", "#ECE7E2", "#FBF8F5"
GOOD, AMBER, AMBERLINE = "#2E8B57", "#FFF7D6", "#F3E2A0"
SEQ = ["#FFF0E6", "#FFD9C2", "#FDB48A", "#F7894F", "#F26A1B", "#C8520C"]
CAT = {"commercial": O, "open-source": INK, "service": "#B9AFA6", "research": SOFT2}
C = colors.HexColor
W, H = A4
M = 18 * mm
CW = W - 2 * M
IST = timezone(timedelta(hours=5, minutes=30))


def fmt(iso, short=False):
    if not iso:
        return "pending"
    d = datetime.fromisoformat(iso).astimezone(IST)
    return d.strftime("%d %b %Y") if short else d.strftime("%d %b %Y, %H:%M IST")


base = ParagraphStyle("b", fontName="DM", fontSize=9.4, leading=14, textColor=C(INK))
S = {
    "body": base,
    "lead": ParagraphStyle("lead", parent=base, fontSize=11, leading=16.5, textColor=C(INK2)),
    "small": ParagraphStyle("s", parent=base, fontSize=8.2, leading=11.8, textColor=C(GREY)),
    "tiny": ParagraphStyle("t", parent=base, fontSize=7.4, leading=10.2, textColor=C(GREY)),
    "h2": ParagraphStyle("h2", parent=base, fontName="DM-B", fontSize=13, leading=17, textColor=C(INK), spaceBefore=6, spaceAfter=4),
    "h3": ParagraphStyle("h3", parent=base, fontName="DM-B", fontSize=10.2, leading=13.2, textColor=C(INK)),
    "kick": ParagraphStyle("k", parent=base, fontName="DM-B", fontSize=8, leading=10, textColor=C(O2)),
    "cell": ParagraphStyle("c", parent=base, fontSize=8, leading=10.6),
    "cellb": ParagraphStyle("cb", parent=base, fontName="DM-Sb", fontSize=8, leading=10.6),
    "th": ParagraphStyle("th", parent=base, fontName="DM-Sb", fontSize=7.8, leading=10, textColor=colors.white),
    "note": ParagraphStyle("n", parent=base, fontSize=8.4, leading=12.4, textColor=C("#5A4A00"), backColor=C(AMBER),
                           borderPadding=(8, 10, 8, 10), borderColor=C(AMBERLINE), borderWidth=0.6, spaceBefore=8, spaceAfter=12),
    "find": ParagraphStyle("f", parent=base, bulletFontName="DM-B", bulletColor=C(O), fontSize=9.4, leading=13.8, leftIndent=12, bulletIndent=0, spaceAfter=5),
}
P = lambda t, s="body": Paragraph(t, S[s])
E = lambda t: escape(str(t or ""))
AI_NOTICE = DATA.get("ai_notice") or "Researched and compiled by an AI agent from public sources. AI can make mistakes: check the linked sources."


def link(url, text=None):
    return f'<a href="{E(url)}" color="{O2}">{E(text or url)}</a>'


def host(u):
    return u.split("//", 1)[-1].split("/", 1)[0].replace("www.", "")


def sw(text, font, size):
    return pdfmetrics.stringWidth(text, font, size)


class Section(Flowable):
    """Numbered section header: big orange number, title, subtitle, rule."""

    def __init__(self, num, title, sub=""):
        super().__init__()
        self.num, self.title, self.sub = num, title, sub
        self.height = 16 * mm if sub else 12 * mm

    def wrap(self, aw, ah):
        self.width = aw
        return aw, self.height

    def draw(self):
        c, top = self.canv, self.height
        c.setFillColor(C(O)); c.setFont("DM-XB", 22); c.drawString(0, top - 20, f"{self.num:02d}")
        c.setFillColor(C(INK)); c.setFont("DM-B", 16); c.drawString(36, top - 19, self.title)
        if self.sub:
            c.setFillColor(C(GREY)); c.setFont("DM", 8.6); c.drawString(36, top - 32, self.sub)
        c.setStrokeColor(C(LINE)); c.setLineWidth(0.8); c.line(0, 2, self.width, 2)
        c.setStrokeColor(C(O)); c.setLineWidth(2.4); c.line(0, 2, 28, 2)


def on_page(c, doc):
    c.saveState()
    s = 12
    c.setFillColor(C(O)); c.roundRect(M, H - 13.5 * mm, s, s, 3.4, stroke=0, fill=1)
    c.setFillColor(colors.white); c.setFont("DM-XB", 7.6); c.drawCentredString(M + s / 2, H - 13.5 * mm + 3.3, "Q")
    c.setFont("DM-B", 8.8); c.setFillColor(C(INK)); c.drawString(M + 17, H - 13.5 * mm + 3.4, BRAND)
    c.setFont("DM", 8); c.setFillColor(C(GREY))
    c.drawRightString(W - M, H - 13.5 * mm + 3.4, f"{PARENT}  ·  Prepared by {AUTHOR}")
    c.setStrokeColor(C(LINE)); c.setLineWidth(0.6); c.line(M, H - 16 * mm, W - M, H - 16 * mm)
    c.line(M, 14.5 * mm, W - M, 14.5 * mm)
    c.setFont("DM", 6.9); c.setFillColor(C(MUTE))
    c.drawString(M, 10.2 * mm, "AI-researched from public sources and curated by Arghya Chakraborty. AI can make mistakes: verify against the linked sources.")
    c.drawString(M, 6.8 * mm, f"{SITE}   ·   Data CC BY 4.0   ·   Not an endorsement of any product")
    c.setFillColor(C(O)); c.roundRect(W - M - 18, 6.2 * mm, 18, 11, 3, stroke=0, fill=1)
    c.setFillColor(colors.white); c.setFont("DM-B", 7.6); c.drawCentredString(W - M - 9, 6.2 * mm + 3.3, str(doc.page))
    c.restoreState()


def donut_raw(c, cx, cy, r, parts, hole_col, hole=0.6):
    total = sum(v for v, _ in parts) or 1
    a = 90
    for v, col in parts:
        ext = 360 * v / total
        c.setFillColor(C(col)); c.setStrokeColor(C(hole_col)); c.setLineWidth(1.6)
        p = c.beginPath(); p.moveTo(cx, cy); p.arcTo(cx - r, cy - r, cx + r, cy + r, a, -ext); p.close()
        c.drawPath(p, stroke=1, fill=1)
        a -= ext
    c.setFillColor(C(hole_col)); c.circle(cx, cy, r * hole, stroke=0, fill=1)


def on_cover(c, doc):
    st, stat = DATA["stats"], DATA.get("status") or {}
    c.saveState()
    c.setFillColor(C(O)); c.rect(0, 0, W, H, stroke=0, fill=1)
    cx, cy = W - 62 * mm, H - 88 * mm
    c.setFillColor(C("#F47A30")); c.circle(cx, cy, 70 * mm, stroke=0, fill=1)
    c.setFillColor(C("#F6894A")); c.circle(cx, cy, 54 * mm, stroke=0, fill=1)
    palette = ["#FFFFFF", "#FFE2CF", "#FFC6A1", "#FFAA74", "#3A3F47", "#23272E", "#8F3A08"]
    donut_raw(c, cx, cy, 42 * mm, [(st["by_aisle"][k], palette[i % 7]) for i, k in enumerate(DATA["aisles"])], "#F6894A")
    c.setFillColor(colors.white); c.setFont("DM-XB", 38); c.drawCentredString(cx, cy - 4 * mm, str(st["total"]))
    c.setFont("DM-Md", 8.8); c.drawCentredString(cx, cy - 10 * mm, "tools & services")
    # brand row
    c.setFillColor(colors.white); c.roundRect(M, H - 31 * mm, 13 * mm, 13 * mm, 3.6 * mm, stroke=0, fill=1)
    c.setFillColor(C(O)); c.setFont("DM-XB", 22); c.drawCentredString(M + 6.5 * mm, H - 26.4 * mm, "Q")
    c.setFillColor(colors.white); c.setFont("DM-B", 11); c.drawString(M + 17 * mm, H - 22.6 * mm, PARENT.upper())
    c.setFont("DM", 9); c.drawString(M + 17 * mm, H - 27.6 * mm, "One stop for post-quantum vendor readiness")
    # title
    c.setFont("DM-Sb", 9.5); c.drawString(M, H - 152 * mm, "DIRECTORY REPORT   ·   " + fmt(stat.get("last_checked"), True).upper())
    c.setFont("DM-XB", 46); c.drawString(M, H - 170 * mm, "Quantum")
    c.drawString(M, H - 187 * mm, "Vendor Atlas")
    c.setFont("DM", 14.5)
    c.drawString(M, H - 200 * mm, "Every tool that finds where cryptography is used,")
    c.drawString(M, H - 207.5 * mm, "in one place: for post-quantum migration.")
    # KPI strip
    y = 52 * mm
    c.setFillColor(C(O2)); c.roundRect(M, y, CW, 25 * mm, 4 * mm, stroke=0, fill=1)
    kpis = [(st["total"], "entries"), (st["open_source"], "open source"), (f'{st["cbom_yes"]}/{st["products"]}', "with CBOM"),
            (len(DATA.get("regulations", [])), "regulations"), (len(DATA["aisles"]), "aisles")]
    cw = CW / len(kpis)
    for i, (v, t) in enumerate(kpis):
        x = M + i * cw + 8 * mm
        c.setFillColor(colors.white); c.setFont("DM-XB", 20); c.drawString(x, y + 12.5 * mm, str(v))
        c.setFillColor(C("#FFD9C2")); c.setFont("DM", 8.2); c.drawString(x, y + 7 * mm, t)
        if i:
            c.setStrokeColor(C("#E07A3E")); c.setLineWidth(0.6); c.line(M + i * cw, y + 6 * mm, M + i * cw, y + 19 * mm)
    c.setFillColor(colors.white); c.setFont("DM-B", 10.5); c.drawString(M, 37 * mm, f"Prepared by {AUTHOR}")
    c.setFont("DM", 8.6); c.setFillColor(C("#FFE2CF"))
    c.drawString(M, 32 * mm, f"{LINKEDIN}   ·   {REPO}")
    c.drawString(M, 27.5 * mm, f"Last automatic scan {fmt(stat.get('last_checked'))}   ·   next scan {fmt(stat.get('next_check'), True)}")
    c.setFont("DM", 7.2)
    c.drawString(M, 14 * mm, "Researched by an AI agent from public sources, curated by the author. AI can make mistakes. Not an endorsement. CC BY 4.0.")
    c.drawRightString(W - M, 9.5 * mm, SITE)
    c.restoreState()


# ---------------------------------------------------------------- charts
def legend(d, x, y, items, size=7.2, gap=10):
    for col, lab in items:
        d.add(Rect(x, y, 7, 7, fillColor=C(col), strokeColor=None, rx=1.5, ry=1.5))
        d.add(String(x + 10, y + 1, lab, fontName="DM", fontSize=size, fillColor=C(GREY)))
        x += 10 + sw(lab, "DM", size) + gap
    return x


def donut(parts, w, h, center_big, center_small):
    d = Drawing(w, h)
    cx, cy, r = h / 2, h / 2, h / 2 - 3
    total = sum(v for v, _, _ in parts) or 1
    a = 90
    for v, col, _ in parts:
        ext = 360 * v / total
        d.add(Wedge(cx, cy, r, a - ext, a, fillColor=C(col), strokeColor=colors.white, strokeWidth=1.4))
        a -= ext
    d.add(Circle(cx, cy, r * 0.6, fillColor=colors.white, strokeColor=None))
    d.add(String(cx, cy - 1, str(center_big), fontName="DM-XB", fontSize=18, fillColor=C(INK), textAnchor="middle"))
    d.add(String(cx, cy - 11, center_small, fontName="DM", fontSize=6.8, fillColor=C(GREY), textAnchor="middle"))
    ly = h / 2 + len(parts) * 8.5 - 12
    for v, col, lab in parts:
        d.add(Rect(h + 10, ly, 9, 9, fillColor=C(col), strokeColor=None, rx=2, ry=2))
        d.add(String(h + 24, ly + 1.5, lab, fontName="DM", fontSize=8.2, fillColor=C(INK)))
        d.add(String(w - 2, ly + 1.5, f"{v}  ·  {round(100 * v / total)}%", fontName="DM-B", fontSize=8.2, fillColor=C(INK), textAnchor="end"))
        ly -= 17
    return d


def hbars(rows, w, color=O, lw=96, rh=15.5, highlight=None):
    mx = max(v for _, v in rows) or 1
    d = Drawing(w, rh * len(rows))
    bw = w - lw - 22
    for i, (lab, v) in enumerate(rows):
        y = d.height - (i + 1) * rh
        d.add(String(0, y + 4.2, lab, fontName="DM", fontSize=7.8, fillColor=C(INK)))
        d.add(Rect(lw, y + 3.5, bw, 8, fillColor=C("#F3F1EE"), strokeColor=None, rx=4, ry=4))
        col = color if not highlight or highlight(lab, v) else "#F7B48C"
        d.add(Rect(lw, y + 3.5, max(3, bw * v / mx), 8, fillColor=C(col), strokeColor=None, rx=4, ry=4))
        d.add(String(w, y + 4.2, str(v), fontName="DM-B", fontSize=8, fillColor=C(INK), textAnchor="end"))
    return d


def columns(rows, w, h, color=INK):
    d = Drawing(w, h)
    mx = max(v for _, v in rows) or 1
    base_y, top = 30, h - 12
    slot = w / len(rows)
    for i, (lab, v) in enumerate(rows):
        bh = (top - base_y) * v / mx
        x = i * slot + slot * 0.2
        d.add(Rect(x, base_y, slot * 0.6, bh, fillColor=C(color if i % 2 == 0 else O), strokeColor=None, rx=3, ry=3))
        d.add(String(x + slot * 0.3, base_y + bh + 3, str(v), fontName="DM-B", fontSize=9, fillColor=C(INK), textAnchor="middle"))
        lines, cur = [], ""
        for wd in lab.replace("&", "&").split():
            t = (cur + " " + wd).strip()
            if sw(t, "DM", 6.6) > slot - 2 and cur:
                lines.append(cur); cur = wd
            else:
                cur = t
        lines.append(cur)
        for j, ln in enumerate(lines[:3]):
            d.add(String(x + slot * 0.3, base_y - 9 - j * 8, ln, fontName="DM", fontSize=6.6, fillColor=C(GREY), textAnchor="middle"))
    d.add(Line(0, base_y, w, base_y, strokeColor=C(LINE), strokeWidth=0.8))
    return d


def stacked(rows, keys, palette, labels, w, lw=112, rh=15):
    d = Drawing(w, rh * len(rows) + 30)
    bw = w - lw - 4
    for i, (lab, counts) in enumerate(rows):
        y = d.height - 30 - (i + 1) * rh
        tot = sum(counts.get(k, 0) for k in keys)
        d.add(String(0, y + 5, lab, fontName="DM", fontSize=6.9, fillColor=C(INK)))
        if not tot:
            continue
        x = lw
        for k, col in zip(keys, palette):
            v = counts.get(k, 0)
            if not v:
                continue
            seg = bw * v / tot
            d.add(Rect(x, y + 3, seg - 1, 11, fillColor=C(col), strokeColor=None))
            if seg > 11:
                d.add(String(x + seg / 2, y + 6, str(v), fontName="DM-B", fontSize=7, textAnchor="middle",
                             fillColor=colors.white if col == GOOD else C(INK)))
            x += seg
    legend(d, 0, d.height - 10, list(zip(palette[:3], labels[:3])), size=6.8, gap=7)
    legend(d, 0, d.height - 21, list(zip(palette[3:], labels[3:])), size=6.8, gap=7)
    return d


def heatmap(A, SURF, tools, w):
    rows = list(A.items())
    lw, rh = 128, 17
    cw = (w - lw) / len(SURF)
    d = Drawing(w, 20 + rh * len(rows) + 16)
    ab = {"code": "Code", "binaries": "Binaries", "network": "Network", "probe": "Live probe", "certs": "Certs",
          "keys": "Keys", "cloud": "Cloud KMS", "config": "Config", "ot": "OT / IoT"}
    for j, s in enumerate(SURF):
        d.add(String(lw + j * cw + cw / 2, d.height - 10, ab[s["id"]], fontName="DM-Sb", fontSize=7, fillColor=C(INK), textAnchor="middle"))
    grid, mx = {}, 1
    for k, _ in rows:
        for s in SURF:
            v = sum(1 for t in tools if t["aisle"] == k and t["surfaces"].get(s["id"]) == "yes")
            grid[(k, s["id"])] = v
            mx = max(mx, v)
    for i, (k, a) in enumerate(rows):
        y = d.height - 18 - (i + 1) * rh
        d.add(String(0, y + 5, a["name"], fontName="DM", fontSize=7.8, fillColor=C(INK)))
        for j, s in enumerate(SURF):
            v = grid[(k, s["id"])]
            lvl = 0 if v == 0 else min(len(SEQ) - 1, 1 + round((len(SEQ) - 2) * v / mx))
            d.add(Rect(lw + j * cw + 1, y + 1, cw - 2, rh - 2, fillColor=C("#F6F3F0" if v == 0 else SEQ[lvl]), strokeColor=None, rx=2, ry=2))
            if v:
                d.add(String(lw + j * cw + cw / 2, y + 5, str(v), fontName="DM-B", fontSize=7.6, textAnchor="middle",
                             fillColor=colors.white if lvl >= 4 else C(INK)))
    x = lw
    d.add(String(x, 2, "fewer", fontName="DM", fontSize=6.8, fillColor=C(GREY))); x += 24
    for col in SEQ[1:]:
        d.add(Rect(x, 1, 14, 7, fillColor=C(col), strokeColor=None)); x += 15
    d.add(String(x + 3, 2, "more products with full stated coverage", fontName="DM", fontSize=6.8, fillColor=C(GREY)))
    return d


DEADLINES = [
    ("NIST IR 8547 (US)", [(2030, "deprecated", False), (2035, "disallowed", True)]),
    ("UK NCSC", [(2028, "discover & plan", False), (2031, "priority done", False), (2035, "complete", True)]),
    ("Canada (Government)", [(2026, "plans", False), (2031, "high priority", False), (2035, "complete", True)]),
    ("Australia ASD", [(2030, "stop traditional asymmetric", True)]),
]


def deadline_chart(w):
    y0, y1 = 2024, 2036
    lw, rh = 112, 27
    d = Drawing(w, rh * len(DEADLINES) + 30)
    span = w - lw - 14
    X = lambda yr: lw + span * (yr - y0) / (y1 - y0)
    top = d.height - 12
    for yr in range(y0, y1 + 1, 2):
        d.add(Line(X(yr), 12, X(yr), top, strokeColor=C("#EFEBE7"), strokeWidth=0.6))
        d.add(String(X(yr), 2, str(yr), fontName="DM", fontSize=6.8, fillColor=C(GREY), textAnchor="middle"))
    now = datetime.now(IST)
    nx = X(now.year + now.timetuple().tm_yday / 366)
    d.add(Line(nx, 12, nx, top + 3, strokeColor=C(O), strokeWidth=1.1, strokeDashArray=[2, 2]))
    d.add(String(nx, top + 4, "today", fontName="DM-B", fontSize=6.6, fillColor=C(O2), textAnchor="middle"))
    for i, (lab, pts) in enumerate(DEADLINES):
        y = top - (i + 1) * rh + 10
        d.add(String(0, y - 3, lab, fontName="DM-Sb", fontSize=7.8, fillColor=C(INK)))
        xs = [X(p[0]) for p in pts]
        d.add(Line(min(xs) if len(xs) > 1 else X(y0), y, max(xs), y, strokeColor=C(SOFT2), strokeWidth=3))
        for yr, t, strong in pts:
            x = X(yr)
            d.add(Circle(x, y, 4.4 if strong else 3.4, fillColor=C(O2 if strong else O), strokeColor=colors.white, strokeWidth=1))
            d.add(String(x, y + 7, f"{t} ({yr})", fontName="DM", fontSize=6.3, fillColor=C(GREY), textAnchor="middle"))
    return d


def coverage_strip(t, SURF, w):
    d = Drawing(w, 21)
    cw = w / len(SURF)
    ab = {"code": "COD", "binaries": "BIN", "network": "NET", "probe": "PRB", "certs": "CRT", "keys": "KEY",
          "cloud": "KMS", "config": "CFG", "ot": "OT"}
    for j, s in enumerate(SURF):
        v = t["surfaces"].get(s["id"])
        col = GOOD if v == "yes" else ("#A8D5BA" if v == "partial" else "#EEEAE6")
        d.add(Rect(j * cw + 1, 9, cw - 2, 10, fillColor=C(col), strokeColor=None, rx=2, ry=2))
        d.add(String(j * cw + cw / 2, 1, ab[s["id"]], fontName="DM-Md", fontSize=5.4, fillColor=C(GREY if v else "#B5AFA9"), textAnchor="middle"))
    return d


# ---------------------------------------------------------------- building blocks
def panel(content, title=None, sub=None, width=CW, pad=10, bg="#FFFFFF"):
    rows = []
    if title:
        rows.append([P(f"<b>{title}</b>" + (f'<br/><font name="DM" size="7.4" color="{GREY}">{sub}</font>' if sub else ""), "h3")])
    rows.append([content])
    t = Table(rows, colWidths=[width])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(bg)), ("BOX", (0, 0), (-1, -1), 0.7, C(LINE)),
                           ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad),
                           ("TOPPADDING", (0, 0), (-1, -1), pad * 0.7), ("BOTTOMPADDING", (0, 0), (-1, -1), pad * 0.7),
                           ("ROUNDEDCORNERS", [6, 6, 6, 6])]))
    return t


def kpi_cards(items, width=CW):
    st_ = ParagraphStyle("k", parent=base, leading=15)
    cells = [Paragraph(f'<font name="DM-XB" size="20" color="{O if accent else INK}">{E(v)}</font><br/>'
                       f'<font size="7.6" color="{GREY}">{E(t)}</font>', st_) for v, t, accent in items]
    t = Table([cells], colWidths=[width / len(items)] * len(items), rowHeights=[20 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.white), ("BOX", (0, 0), (-1, -1), 0.7, C(LINE)),
                           ("INNERGRID", (0, 0), (-1, -1), 0.7, C(LINE)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("LINEABOVE", (0, 0), (-1, 0), 2.5, C(O))]))
    return t


def table(head, rows, widths, zebra=True, extra=()):
    data = [[P(h, "th") for h in head]] + rows
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), C(INK)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("LINEBELOW", (0, 1), (-1, -1), 0.4, C(LINE)), ("TOPPADDING", (0, 0), (-1, -1), 4.5),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]
    if zebra:
        st += [("BACKGROUND", (0, i), (-1, i), C("#FCFAF8")) for i in range(2, len(data), 2)]
    t.setStyle(TableStyle(st + list(extra)))
    return t


def two(a, b, gap=8):
    w = (CW - gap) / 2
    t = Table([[a, "", b]], colWidths=[w, gap, w])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


# ---------------------------------------------------------------- content
def build():
    st, tools, A, SURF = DATA["stats"], DATA["tools"], DATA["aisles"], DATA["surfaces"]
    stat = DATA.get("status") or {}
    products = [t for t in tools if t["kind"] != "service"]
    kinds = {k: sum(t["kind"] == k for t in tools) for k in ("commercial", "open-source", "service", "research")}
    pct_cbom = round(100 * st["cbom_yes"] / st["products"])
    multi = st.get("multi_surface", 0)
    flow = [NextPageTemplate("body"), PageBreak()]

    # contents
    secs = [("Executive summary", "Findings, market signals and how to choose"),
            ("Market at a glance", "Charts: mix, CBOM support, coverage, heat map"),
            ("Regulations and deadlines", "What governing bodies require, and by when"),
            ("Directory by aisle", f"All {st['total']} entries with coverage and sources"),
            ("Comparison matrix", "Every product against every place cryptography lives"),
            ("Market timeline", "Launches and acquisitions"),
            ("Method, freshness and disclaimer", "How this report is researched and kept current")]
    flow += [P("CONTENTS", "kick"), Spacer(1, 4)]
    rows = [[P(f'<font name="DM-XB" color="{O}" size="13">{i:02d}</font>'),
             P(f"<b>{t}</b><br/><font size='8' color='{GREY}'>{s}</font>")] for i, (t, s) in enumerate(secs, 1)]
    ct = Table(rows, colWidths=[14 * mm, CW - 14 * mm])
    ct.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, C(LINE)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    flow += [ct, Spacer(1, 12)]
    meta = [("Last automatic scan", fmt(stat.get("last_checked"))), ("Next automatic scan", fmt(stat.get("next_check"))),
            ("Source links reachable", f'{stat.get("links_ok", 0) + stat.get("links_blocked", 0)} of {stat.get("links_total", "?")}' if stat else "pending"),
            ("Entries reviewed by hand", DATA.get("verified", "")), ("Live, searchable version", SITE)]
    mt = Table([[P(f'<font color="{GREY}">{a}</font>', "small"), P(f"<b>{E(b)}</b>", "small")] for a, b in meta], colWidths=[48 * mm, CW - 68 * mm])
    mt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -2), 0.4, C(LINE)), ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    flow += [panel(mt, "Report details", bg=BG), P(f"<b>AI research notice.</b> {E(AI_NOTICE)}", "note"), PageBreak()]

    # 1 executive summary
    best = sorted(((st["by_surface"][s["id"]], s["name"]) for s in SURF), reverse=True)
    thin = sorted(((st["by_surface"][s["id"]], s["name"]) for s in SURF))
    flow += [Section(1, "Executive summary", "Every post-quantum migration starts with the same step: find where cryptography is used."), Spacer(1, 8),
             P(f"This report maps <b>{st['total']}</b> products, open-source tools and services that discover cryptography and build a "
               f"cryptographic bill of materials (CBOM), grouped into <b>{len(A)}</b> aisles by where they look. It helps security and "
               "architecture leaders shortlist tools for the inventory phase of a post-quantum programme.", "lead"),
             Spacer(1, 8),
             kpi_cards([(st["total"], "entries in the atlas", True), (st["open_source"], "open-source tools", False),
                        (f"{pct_cbom}%", "of products support CBOM", True), (multi, "products cover 4+ places", False),
                        (len(DATA.get("regulations", [])), "regulations mapped", False)]),
             Spacer(1, 10), P("Key findings", "h2")]
    finds = [
        f"<b>Coverage is uneven.</b> {best[0][1]} and {best[1][1]} are the best-served places ({best[0][0]} and {best[1][0]} products state full coverage), "
        f"while {thin[0][1]} ({thin[0][0]}) and {thin[1][1]} ({thin[1][0]}) are the thinnest.",
        f"<b>No single tool sees everything.</b> Only {multi} of {st['products']} products state full coverage of four or more places; most organisations will combine two or three aisles.",
        f"<b>CBOM is becoming the common language.</b> {st['cbom_yes']} of {st['products']} products ({pct_cbom}%) produce or ingest a CycloneDX CBOM, so inventories from different tools can be merged.",
        f"<b>Open source is a credible starting point.</b> {st['open_source']} free tools (for example CBOMkit, pqcscan and pqaudit) can size the problem before a platform purchase.",
        "<b>The market is consolidating fast.</b> Certificate-lifecycle and security-platform vendors added discovery through launches and acquisitions in 2025–2026 (section 06).",
    ]
    flow += [Paragraph(f, S["find"], bulletText="•") for f in finds]
    flow += [Spacer(1, 4), P("What the market says", "h2")]
    mst = ParagraphStyle("m", parent=base, leading=13)
    mk = [Paragraph(f'<font name="DM-XB" size="17" color="{O}">{E(m["value"])}</font><br/>'
                    f'<font size="8.4">{E(m["text"])}.</font><br/><font size="7" color="{GREY}">{link(m["url"], m["source"])}</font>', mst)
          for m in DATA["market"]]
    mkt = Table([mk], colWidths=[CW / len(mk)] * len(mk))
    mkt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(SOFT)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LINEAFTER", (0, 0), (-2, -1), 1.2, colors.white), ("LEFTPADDING", (0, 0), (-1, -1), 11),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 11), ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    flow += [mkt, Spacer(1, 8), P("How to choose", "h2")]
    steps = [("1", "Start where your cryptography lives", "Code scanners see what developers shipped; network tools see what is negotiated; endpoint tools see what runs; certificate and key tools see your PKI and vaults."),
             ("2", "Insist on a CBOM", "Ask for CycloneDX 1.6 or later so you can combine tools and avoid lock-in."),
             ("3", "Try open source first", "Use free tools to size the problem in days, then buy for scale, policy and reporting.")]
    sst = ParagraphStyle("st", parent=base, leading=13)
    sc = [Paragraph(f'<font name="DM-XB" size="16" color="{O}">{n}</font><br/><b>{t}</b><br/><font size="8" color="{GREY}">{d}</font>', sst) for n, t, d in steps]
    stt = Table([sc], colWidths=[CW / 3] * 3)
    stt.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.7, C(LINE)), ("INNERGRID", (0, 0), (-1, -1), 0.7, C(LINE)),
                             ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 11), ("RIGHTPADDING", (0, 0), (-1, -1), 11),
                             ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
    flow += [stt, PageBreak()]

    # 2 market at a glance
    pw = (CW - 8) / 2
    inner = pw - 20
    d1 = donut([(kinds["commercial"], CAT["commercial"], "Commercial"), (kinds["open-source"], CAT["open-source"], "Open source"),
                (kinds["service"], CAT["service"], "Services"), (kinds["research"], CAT["research"], "Research")],
               inner, 88, st["total"], "entries")
    cbk, cbc = ["yes", "import", "partial", "unknown", "no"], [GOOD, "#7DBF98", "#CFE8D8", "#E4DED8", "#B9AFA6"]
    cbl = ["Produces", "Ingests", "Partial", "Not stated", "No"]
    cbtot = {k: sum(t["cbom"] == k for t in products) for k in cbk}
    d2 = donut([(cbtot[k], c_, l) for k, c_, l in zip(cbk, cbc, cbl) if cbtot[k]], inner, 88, f"{pct_cbom}%", "support CBOM")
    flow += [Section(2, "Market at a glance", "How the listed tools are split, and where they look."), Spacer(1, 8),
             two(panel(d1, "Entries by type", "Commercial, open source, services, research", width=pw),
                 panel(d2, "CBOM support", "Products only, services excluded", width=pw)), Spacer(1, 8)]
    surf_rows = sorted(((s["name"], st["by_surface"][s["id"]]) for s in SURF), key=lambda r: -r[1])
    flow += [panel(hbars(surf_rows, CW - 20, lw=110, highlight=lambda lab, v: v >= 8), "Products by place covered",
                   "Full stated coverage only. Lighter bars (fewer than 8 products) show where the market is thin."), Spacer(1, 8)]
    d4 = columns([(a["name"], st["by_aisle"][k]) for k, a in A.items()], inner, 128)
    stk = [(a["name"], {k_: sum(1 for t in products if t["aisle"] == k and t["cbom"] == k_) for k_ in cbk}) for k, a in A.items() if k != "service"]
    d5 = stacked(stk, cbk, cbc, cbl, inner)
    flow += [two(panel(d4, "Entries per aisle", width=pw), panel(d5, "CBOM support by aisle", width=pw)), PageBreak()]
    flow += [panel(heatmap(A, SURF, tools, CW - 20), "Coverage heat map",
                   "Products in each aisle that state full coverage of each place cryptography lives. Darker = more choice."), Spacer(1, 10)]
    gaps = [s["name"] for s in SURF if st["by_surface"][s["id"]] < 8]
    flow += [P(f"<b>Reading the heat map.</b> Discovery platforms and code scanners carry most of the coverage. "
               f"Thin areas, where buyers have fewer choices, are: {', '.join(gaps)}. "
               "Organisations with large OT estates or heavy cloud KMS use should test those capabilities in a proof of concept rather than rely on datasheets.", "small"),
             Spacer(1, 12)]

    # 3 regulations
    flow += [Section(3, "Regulations and deadlines", "The official guidance behind every inventory and vendor assessment."), Spacer(1, 8),
             panel(deadline_chart(CW - 20), "Migration deadlines at a glance",
                   "Key milestones from national guidance. Darker dot = final deadline. Check each source for scope."),
             Spacer(1, 10)]
    rows = [[P(f'<b>{E(g["region"])}</b><br/><font color="{GREY}" size="7.2">{E(g["body"])}</font>', "cell"),
             P(link(g["url"], g["title"]), "cellb"), P(E(g["what"]), "cell"),
             P(f'<font color="{O2}"><b>{E(g["dates"])}</b></font>', "cell")] for g in DATA.get("regulations", [])]
    flow += [table(["Region · body", "Guidance", "What it means", "Key dates"], rows, [31 * mm, 44 * mm, 66 * mm, CW - 141 * mm]), PageBreak()]

    # 4 directory
    kind = {"open-source": "Open source", "commercial": "Commercial", "service": "Service", "research": "Research"}
    cb = {"yes": "Produces CBOM", "import": "Ingests CBOM", "partial": "Partial CBOM", "no": "No CBOM", "unknown": "CBOM not stated"}
    leg = Drawing(CW, 22)
    legend(leg, 0, 13, [(GOOD, "stated capability"), ("#A8D5BA", "partial"), ("#EEEAE6", "not stated")])
    leg.add(String(0, 1, "COD code · BIN binaries & containers · NET network · PRB live probe · CRT certificates · KEY keys · KMS cloud KMS & HSM · CFG configuration · OT OT/IoT",
                   fontName="DM", fontSize=6.6, fillColor=C(GREY)))
    flow += [Section(4, "Directory by aisle", "Capabilities are as stated by the linked sources, not tested."), Spacer(1, 6), leg, Spacer(1, 2)]
    for k, a in A.items():
        items = sorted([t for t in tools if t["aisle"] == k], key=lambda t: t["name"].lower())
        band = Table([[P(f'<font color="white"><b>{E(a["name"])}</b></font>', "h3"),
                       P(f'<font color="{SOFT2}">{len(items)} {"entry" if len(items) == 1 else "entries"}</font>', "small")]],
                     colWidths=[CW - 30 * mm, 30 * mm])
        band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(INK)), ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                                  ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                                  ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                                  ("ROUNDEDCORNERS", [4, 4, 4, 4])]))
        flow += [CondPageBreak(60 * mm), Spacer(1, 8), band, Spacer(1, 3), P(E(a["desc"]), "small"), Spacer(1, 2)]
        for t in items:
            lic = kind.get(t["kind"], t["kind"]) + (f' · {t["licence"]}' if t["kind"] == "open-source" and t["licence"] != "Open source" else "")
            srcs = "  ·  ".join(link(u, host(u)) for u in t["sources"])
            left = [P(f'<b>{E(t["name"])}</b>' + (f'   <font name="DM-B" color="{O2}" size="7">AUTHOR\'S PROJECT</font>' if t.get("own") else "")
                      + f'<br/><font color="{GREY}" size="8">{E(t["vendor"])}</font>'),
                    Spacer(1, 2), P(E(t["summary"]), "cell"), Spacer(1, 2),
                    P(f'<b>Deployment</b> {E(" · ".join(t["deploy"]))}    <b>Pricing</b> {E(t["pricing"])}', "tiny")]
            if t.get("notes"):
                left.append(P(f'<b>Note</b> {E(t["notes"])}', "tiny"))
            left.append(P(f"<b>Sources</b> {srcs}", "tiny"))
            badge = (f'<font color="{O2}"><b>{E(lic)}</b></font><br/><font color="{GOOD if t["cbom"] in ("yes", "import") else GREY}">{cb[t["cbom"]]}</font>'
                     + (f'<br/><font color="#8A6A00">{E(t["news"])}</font>' if t.get("news") else ""))
            right = [coverage_strip(t, SURF, 46 * mm), Spacer(1, 4), P(badge, "tiny")]
            row = Table([[left, right]], colWidths=[CW - 53 * mm, 53 * mm])
            row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, C(LINE)),
                                     ("LINEBEFORE", (0, 0), (0, 0), 2.4, C(O if t.get("own") else SOFT2)),
                                     ("LEFTPADDING", (0, 0), (0, 0), 9), ("LEFTPADDING", (1, 0), (1, 0), 10),
                                     ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
            flow += [KeepTogether([row])]

    # 5 matrix
    ab = {"code": "Code", "binaries": "Bin", "network": "Net", "probe": "Live", "certs": "Cert", "keys": "Keys",
          "cloud": "KMS", "config": "Conf", "ot": "OT"}
    leg2 = Drawing(CW, 12)
    legend(leg2, 0, 2, [(GOOD, "stated capability"), ("#A8D5BA", "partial"), ("#F6F3F0", "not stated")])
    flow += [PageBreak(), Section(5, "Comparison matrix", "Bin = binaries & containers · Live = live endpoint probing · KMS = cloud KMS & HSM · Conf = configuration"),
             Spacer(1, 6), leg2, Spacer(1, 4)]
    rows, extra, r = [], [], 1
    cbm = {"yes": "Yes", "import": "Import", "partial": "Partial", "no": "No", "unknown": "?"}
    for k, a in A.items():
        rows.append([P(f'<font color="white"><b>{E(a["name"])}</b></font>', "cell")] + [""] * (len(SURF) + 1))
        extra += [("SPAN", (0, r), (-1, r)), ("BACKGROUND", (0, r), (-1, r), C(INK2))]
        r += 1
        for t in sorted([t for t in tools if t["aisle"] == k], key=lambda t: t["name"].lower()):
            rows.append([P(f'<b>{E(t["name"])}</b><br/><font size="6.6" color="{GREY}">{E(t["vendor"])}</font>', "cell")]
                        + ["" for _ in SURF]
                        + [P(f'<font color="{GOOD if t["cbom"] in ("yes", "import") else GREY}"><b>{cbm[t["cbom"]]}</b></font>', "cell")])
            for j, s in enumerate(SURF, 1):
                v = t["surfaces"].get(s["id"])
                extra.append(("BACKGROUND", (j, r), (j, r), C(GOOD if v == "yes" else ("#A8D5BA" if v == "partial" else "#F6F3F0"))))
            r += 1
    wn = 54 * mm
    rest = (CW - wn - 15 * mm) / len(SURF)
    flow += [table(["Product"] + [ab[s["id"]] for s in SURF] + ["CBOM"], rows, [wn] + [rest] * len(SURF) + [15 * mm], zebra=False,
                   extra=extra + [("ALIGN", (1, 0), (-1, 0), "CENTER"), ("GRID", (1, 1), (len(SURF), -1), 1.4, colors.white),
                                  ("TOPPADDING", (0, 1), (-1, -1), 3), ("BOTTOMPADDING", (0, 1), (-1, -1), 3)])]

    # 6 timeline
    flow += [CondPageBreak(80 * mm), Spacer(1, 10), Section(6, "Market timeline", "Launches and acquisitions in crypto discovery."), Spacer(1, 6)]
    tl = [[P(f'<font name="DM-XB" color="{O}">{E(x["when"])}</font>'), P(link(x["url"], x["text"]))] for x in DATA["timeline"]]
    tlt = Table(tl, colWidths=[24 * mm, CW - 24 * mm])
    tlt.setStyle(TableStyle([("LINEBEFORE", (1, 0), (1, -1), 2, C(SOFT2)), ("LEFTPADDING", (1, 0), (1, -1), 12),
                             ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (0, -1), 0),
                             ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    flow += [tlt]

    # 7 method
    flow += [CondPageBreak(100 * mm), Spacer(1, 10), Section(7, "Method, freshness and disclaimer"), Spacer(1, 8),
             P("<b>How the research is done.</b> Every entry was researched and summarised by an AI agent (Claude) from public sources: "
               "vendor product pages, documentation and press releases, NIST and government material, open-source repositories and "
               f"independent overviews. The entries were curated by {AUTHOR}. Capabilities are recorded <b>as claimed</b> by those sources "
               "and have not been tested. A blank capability means <i>not stated</i>, not <i>absent</i>."),
             Spacer(1, 5),
             P(f"<b>How it stays current.</b> An automatic job runs on the 1st of every month at 09:00 IST. It visits every source link, "
               f"records which still work, and republishes the website and this report. Last scan: <b>{fmt(stat.get('last_checked'))}</b>. "
               f"Next scan: <b>{fmt(stat.get('next_check'))}</b>. New products are added by hand or by pull request."),
             Spacer(1, 5),
             P("<b>Neutrality.</b> No vendor paid to be listed and no listing is an endorsement. Quantum Vendor Check, marked as the "
               "author's project, is the author's own open-source tool and is listed for completeness. Product and company names are "
               "trademarks of their respective owners."),
             P(f"<b>AI research notice.</b> {E(AI_NOTICE)}", "note"),
             P(f"<b>Corrections and additions</b> are welcome: open an issue or pull request at {link('https://' + REPO, REPO)}. "
               f"Live, searchable version: {link('https://' + SITE + '/', SITE)}. Data licensed CC BY 4.0. "
               "Typeset in DM Sans (SIL Open Font License).", "small")]
    return flow


def main():
    doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=M, rightMargin=M, topMargin=22 * mm, bottomMargin=20 * mm,
                          title=f"{BRAND}: crypto-discovery tools directory", author=AUTHOR,
                          subject="Tools that find where cryptography is used, for post-quantum migration",
                          creator=f"{PARENT} · atlas/report.py", keywords="post-quantum, PQC, CBOM, cryptographic inventory")
    cover = Frame(0, 0, W, H, id="cover", showBoundary=0)
    body = Frame(M, 18 * mm, CW, H - 40 * mm, id="body", showBoundary=0)
    doc.addPageTemplates([PageTemplate("cover", [cover], onPage=on_cover), PageTemplate("body", [body], onPage=on_page)])
    doc.build(build())
    print("wrote", OUT.relative_to(ROOT))


main()
