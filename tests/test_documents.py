"""Every supported document format, with locations; large files; the inverted BM25 index."""
import os
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QVC_DATA", tempfile.mkdtemp())

from tests import make_fixtures as F  # noqa: E402
from qvc.documents import Index, load_document, load_path  # noqa: E402


def test_all_formats_with_locations():
    docs = {"a.pdf": F.pdf(), "a.docx": F.docx(), "a.pptx": F.pptx(), "a.xlsx": F.xlsx(), "a.csv": F.csv_bytes(),
            "a.md": "# T\n\n" + "\n\n".join(F.TEXT).encode().decode(), "a.html": "<p>" + "</p><p>".join(F.TEXT) + "</p>"}
    refs = {}
    for name, data in docs.items():
        ps = load_document(name, data if isinstance(data, bytes) else data.encode())
        assert ps, name
        hit = Index(ps).search("cryptographic bill of materials", ["cbom"], 1)
        refs[name] = hit[0][1].ref() if hit else None
    assert refs["a.pdf"] == "a.pdf, p.1"
    assert refs["a.pptx"] == "a.pptx, slide 1"
    assert refs["a.xlsx"].startswith("a.xlsx, sheet 'Summary'")
    assert refs["a.docx"].startswith("a.docx, p.")


def test_excel_reads_every_sheet_and_keeps_headers():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "inv.xlsx"
        p.write_bytes(F.xlsx(40))
        ps, info = load_path(p)
        assert info.sheets == ["Summary", "Crypto inventory", "Roadmap"] and info.unit == "sheets" and info.rows == 43
        road = [x for x in ps if "Roadmap" in x.loc]
        assert road and "Milestone: ML-DSA code signing | Year: 2029" in road[0].text
        inv = Index(ps).search("which systems use RSA-2048", ["rsa-2048"], 1)[0][1]
        assert "Crypto inventory" in inv.ref() and "Algorithm: RSA-2048" in inv.text


def test_pptx_tables_and_speaker_notes():
    ps = load_document("deck.pptx", F.pptx())
    text = "\n".join(p.text for p in ps)
    assert "Speaker notes: Speaker note 2" in text and "Payments API | X25519MLKEM768" in text


def test_large_documents_parse_once_and_search_fast():
    with tempfile.TemporaryDirectory() as d:
        pdf, xls = Path(d) / "big.pdf", Path(d) / "big.xlsx"
        pdf.write_bytes(F.pdf(800))
        xls.write_bytes(F.xlsx(30000))
        t = time.time()
        ps1, i1 = load_path(pdf)
        ps2, i2 = load_path(xls)
        assert i1.units == 800 and i2.rows >= 30000
        first = time.time() - t
        t = time.time()
        load_path(pdf)
        load_path(xls)
        assert time.time() - t < max(0.5, first / 3)  # cached
        idx = Index(ps1 + ps2)
        t = time.time()
        for _ in range(31):
            idx.search("post-quantum key exchange on customer APIs", ["x25519mlkem768", "hybrid"], 6)
        assert time.time() - t < 2.0


def test_unreadable_file_is_reported_not_fatal():
    from qvc import assessment as A
    with tempfile.TemporaryDirectory() as d:
        bad = Path(d) / "broken.xlsx"
        bad.write_bytes(b"not a zip")
        good = Path(d) / "ok.txt"
        good.write_text(F.TEXT[0])
        a = A.new({"name": "X", "domains": [], "mail_domain": "", "contact": ""},
                  [{"name": "broken.xlsx", "path": str(bad), "size": 9}, {"name": "ok.txt", "path": str(good), "size": 9}])
        assert A.passages(a)
        info = {x["name"]: x for x in a["doc_info"]}
        assert info["broken.xlsx"]["warnings"] and info["ok.txt"]["passages"] == 1


def test_large_multiformat_sample_cites_pages_slides_and_sheets():
    from qvc import assessment as A
    a = A.sample("acme")
    A.scan(a)
    A.score(a)
    refs = [e["ref"] for x in a["answers"].values() for e in x["evidence"]]
    assert any(", p." in r and "Whitepaper" in r for r in refs)
    assert any(", slide " in r for r in refs)
    assert any(", sheet '" in r for r in refs)
    assert not any(f["kind"] == "timeline" and "2049" in f["title"] for f in a["findings"])
