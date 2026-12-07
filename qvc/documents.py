"""Read vendor documents (PDF, DOCX, TXT, MD, HTML) into page-level passages and retrieve evidence."""
from __future__ import annotations

import html
import io
import json
import math
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

WORD = re.compile(r"[a-z0-9][a-z0-9\-\./]*")


@dataclass
class Passage:
    doc: str
    page: int
    text: str

    def ref(self) -> str:
        return f"{self.doc}, p.{self.page}"


def load_document(name: str, data: bytes) -> list[Passage]:
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        pages = _pdf_pages(data)
    elif ext == ".docx":
        pages = _split_pages(_docx_text(data))
    elif ext in (".html", ".htm"):
        pages = _split_pages(_html_text(data.decode("utf-8", "replace")))
    else:
        pages = _split_pages(data.decode("utf-8", "replace"))
    out: list[Passage] = []
    for i, page in enumerate(pages, 1):
        for chunk in _chunks(page):
            out.append(Passage(name, i, chunk))
    return out


def _pdf_pages(data: bytes) -> list[str]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Reading PDFs needs the optional package 'pypdf' (pip install pypdf)") from exc
    return [(p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages]


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r'<w:br[^>]*/>|<w:lastRenderedPageBreak/>', "\n", xml)
    xml = xml.replace('w:type="page"', "\f")
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def _html_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</tr>", "\n", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def _split_pages(text: str, lines_per_page: int = 45) -> list[str]:
    if "\f" in text:
        return text.split("\f")
    lines = text.splitlines()
    return ["\n".join(lines[i:i + lines_per_page]) for i in range(0, max(len(lines), 1), lines_per_page)]


def _chunks(page: str, size: int = 700) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", page) if p.strip()]
    out, cur = [], ""
    for para in paras:
        if len(cur) + len(para) > size and cur:
            out.append(cur)
            cur = ""
        cur = (cur + "\n" + para).strip()
    if cur:
        out.append(cur)
    return out


def tokens(text: str) -> list[str]:
    return WORD.findall(text.lower())


class Index:
    """Small BM25 index over passages."""

    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self.docs = [tokens(p.text) for p in passages]
        self.avg = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df: dict[str, int] = {}
        for d in self.docs:
            for t in set(d):
                df[t] = df.get(t, 0) + 1
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def search(self, query: str, phrases: list[str], k: int = 4) -> list[tuple[float, Passage]]:
        q = tokens(query) + [t for ph in phrases for t in tokens(ph)]
        scored = []
        for doc, p in zip(self.docs, self.passages):
            if not doc:
                continue
            tf: dict[str, int] = {}
            for t in doc:
                tf[t] = tf.get(t, 0) + 1
            s = 0.0
            for t in set(q):
                f = tf.get(t, 0)
                if f:
                    s += self.idf.get(t, 0) * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(doc) / self.avg))
            low = p.text.lower()
            s += sum(1.5 for ph in phrases if " " in ph and ph in low)
            if s > 0:
                scored.append((s, p))
        scored.sort(key=lambda x: -x[0])
        return scored[:k]


def load_questions(path: str | Path | None = None) -> dict:
    path = Path(path or Path(__file__).resolve().parent.parent / "config" / "vendor-questions.json")
    return json.loads(path.read_text(encoding="utf-8"))


def best_sentence(text: str, phrases: list[str]) -> str:
    sents = [x for x in re.split(r"(?<=[.!?])\s+|\n", text)
             if len(x.strip()) > 25 and not x.strip().startswith("#")] or [text]
    best = max(sents, key=lambda s: sum(ph in s.lower() for ph in phrases), default=text)
    best = best.strip()
    return best[:300] + ("…" if len(best) > 300 else "")
