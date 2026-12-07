"""The PDF report: sections, charts, AI notice on every page, large inputs."""
import io
import os
import tempfile

os.environ.setdefault("QVC_DATA", tempfile.mkdtemp())
os.environ["QVC_DOC_LLM"] = "0"

from qvc import assessment as A  # noqa: E402
from qvc.report import AI_NOTICE, pdf_bytes  # noqa: E402


def _done():
    a = A.sample()
    A.scan(a)
    A.compare(a)
    A.score(a)
    A.decide_email(a, "approve")
    return a


def test_report_structure_and_notice():
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(pdf_bytes(_done())))
    assert len(r.pages) >= 10
    text = [p.extract_text() for p in r.pages]
    for i, t in enumerate(text):
        assert "can make mistakes" in t, f"page {i + 1} lacks the AI notice"
    joined = "\n".join(text)
    for h in ("Contents", "1  Executive summary", "1.2  Key findings", "2.2  Readiness by phase", "3  Live technical scan",
              "4  Findings", "5  Answers to the official questions", "6  Documents reviewed", "Appendix A",
              "Figure 1", "Figure 5", "Page 2 of"):
        assert h.replace("  ", " ") in joined.replace("  ", " "), h
    assert [o.title for o in r.outline if hasattr(o, "title")][:2] == ["1 Executive summary", "2 Readiness score"]
    assert AI_NOTICE.startswith("AI-generated")


def test_report_handles_odd_text_and_many_findings():
    a = _done()
    a["vendor"]["name"] = "Ünïcode & <Co> 量子"
    a["findings"] = a["findings"] * 12
    assert len(pdf_bytes(a)) > 20000
