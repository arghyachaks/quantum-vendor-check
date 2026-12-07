"""Builds sample vendor documents in every supported format (used by tests/test_documents.py)."""
from __future__ import annotations

import csv
import io
from pathlib import Path

TEXT = [
    "Acme maintains a cryptographic bill of materials (CBOM) for every product, updated quarterly.",
    "Hybrid post-quantum key exchange (X25519MLKEM768) is enabled on all customer-facing APIs.",
    "Our migration to ML-DSA signatures will complete by 2029 for critical services.",
]


def pdf(pages: int = 3) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    for i in range(pages):
        c.drawString(72, 750, f"Acme security whitepaper, page {i + 1}")
        c.drawString(72, 720, TEXT[i % 3] if i < 3 else f"Filler text about operations and governance, section {i}.")
        c.showPage()
    c.save()
    return b.getvalue()


def docx() -> bytes:
    from docx import Document
    d = Document()
    d.add_heading("Acme PQC statement", 1)
    for t in TEXT:
        d.add_paragraph(t)
    tb = d.add_table(rows=2, cols=2)
    tb.cell(0, 0).text, tb.cell(0, 1).text = "Control", "Status"
    tb.cell(1, 0).text, tb.cell(1, 1).text = "HSM firmware ML-KEM support", "Planned 2027"
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def pptx() -> bytes:
    from pptx import Presentation
    from pptx.util import Inches
    p = Presentation()
    for i, t in enumerate(TEXT, 1):
        s = p.slides.add_slide(p.slide_layouts[1])
        s.shapes.title.text = f"Roadmap {i}"
        s.placeholders[1].text = t
        s.notes_slide.notes_text_frame.text = f"Speaker note {i}: confirmed by the CISO."
    s = p.slides.add_slide(p.slide_layouts[5])
    tbl = s.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(6), Inches(1)).table
    tbl.cell(0, 0).text, tbl.cell(0, 1).text = "System", "Algorithm"
    tbl.cell(1, 0).text, tbl.cell(1, 1).text = "Payments API", "X25519MLKEM768"
    b = io.BytesIO()
    p.save(b)
    return b.getvalue()


def xlsx(rows: int = 50) -> bytes:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.append(["Topic", "Answer"])
    ws.append(["CBOM", TEXT[0]])
    inv = wb.create_sheet("Crypto inventory")
    inv.append(["System", "Algorithm", "Quantum vulnerable", "Replacement"])
    for i in range(rows):
        inv.append([f"system-{i}", "RSA-2048" if i % 2 else "ECDH P-256", "yes", "ML-KEM-768" if i % 3 else "ML-DSA-65"])
    rd = wb.create_sheet("Roadmap")
    rd.append(["Milestone", "Year"])
    rd.append(["Hybrid TLS on all APIs", 2026])
    rd.append(["ML-DSA code signing", 2029])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def csv_bytes(rows: int = 30) -> bytes:
    s = io.StringIO()
    w = csv.writer(s)
    w.writerow(["Supplier", "Key exchange", "PQC ready"])
    for i in range(rows):
        w.writerow([f"sub-{i}", "X25519MLKEM768" if i % 2 else "x25519", "yes" if i % 2 else "no"])
    return s.getvalue().encode()


if __name__ == "__main__":
    out = Path(__file__).parent / "fixtures"
    out.mkdir(exist_ok=True)
    for name, data in {"acme.pdf": pdf(), "acme.docx": docx(), "acme.pptx": pptx(), "acme.xlsx": xlsx(),
                       "acme.csv": csv_bytes()}.items():
        (out / name).write_bytes(data)
        print(name, len(data))
