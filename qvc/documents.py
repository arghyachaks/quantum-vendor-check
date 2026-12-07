"""Read vendor documents into located passages, and retrieve evidence.

Formats: PDF, Word (.docx), PowerPoint (.pptx), Excel (.xlsx, .xlsm, multi-sheet; .xls), CSV/TSV, text, Markdown, HTML.
Large files: read from disk one page / slide / block of rows at a time, with limits, and cached, so a 2,000-page PDF
or a 100,000-row inventory is parsed once and searched with an inverted BM25 index.
"""
from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import math
import os
import re
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path

WORD = re.compile(r"[a-z0-9][a-z0-9\-\./]*")
CHUNK = 700                                                       # characters per passage
MAX_PAGES = int(os.environ.get("QVC_MAX_PAGES", "5000"))          # per PDF / Word / text document
MAX_ROWS = int(os.environ.get("QVC_MAX_ROWS", "200000"))          # per sheet / CSV
MAX_PASSAGES = int(os.environ.get("QVC_MAX_PASSAGES", "250000"))  # per document

SUPPORTED = {".pdf": "PDF", ".docx": "Word", ".pptx": "PowerPoint", ".xlsx": "Excel", ".xlsm": "Excel", ".xls": "Excel",
             ".csv": "CSV", ".tsv": "CSV", ".txt": "Text", ".md": "Markdown", ".html": "HTML", ".htm": "HTML"}

Progress = Callable[[str], None]


@dataclass
class Passage:
    doc: str
    page: int          # order within the document (page, slide, sheet block)
    text: str
    loc: str = ""      # human locator: "p.3", "slide 4", "sheet 'CBOM' rows 2-40"

    def ref(self) -> str:
        return f"{self.doc}, {self.loc or f'p.{self.page}'}"


@dataclass
class DocInfo:
    name: str
    kind: str
    size: int
    units: int = 0          # pages, slides, sheets
    unit: str = "pages"
    passages: int = 0
    chars: int = 0
    sheets: list[str] = field(default_factory=list)
    rows: int = 0
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- public API

def load_document(name: str, data: bytes) -> list[Passage]:
    """Parse bytes (small files, tests)."""
    return parse(name, io.BytesIO(data), len(data))[0]


def load_path(path: str | Path, name: str | None = None, progress: Progress | None = None) -> tuple[list[Passage], DocInfo]:
    """Parse a file on disk, using a cache next to it (keyed by size and modification time)."""
    path = Path(path)
    name = name or path.name
    st = path.stat()
    key = hashlib.sha1(f"{name}|{st.st_size}|{st.st_mtime_ns}|{CHUNK}|3".encode()).hexdigest()[:16]
    cache = _cache_dir(path) / f"{path.name}.{key}.json"
    if cache.exists():
        try:
            d = json.loads(cache.read_text(encoding="utf-8"))
            return [Passage(**p) for p in d["passages"]], DocInfo(**d["info"])
        except Exception:  # noqa: BLE001 - rebuild a bad cache
            pass
    with path.open("rb") as fh:
        passages, info = parse(name, fh, st.st_size, progress)
    try:
        cache.write_text(json.dumps({"info": asdict(info), "passages": [asdict(p) for p in passages]}), encoding="utf-8")
    except OSError:
        pass
    return passages, info


def _cache_dir(path: Path) -> Path:
    d = Path(os.environ.get("QVC_DATA", Path(__file__).resolve().parent.parent / "data")) / "cache"
    try:
        d.mkdir(parents=True, exist_ok=True)
        return d
    except OSError:
        return path.parent


def parse(name: str, fh, size: int, progress: Progress | None = None) -> tuple[list[Passage], DocInfo]:
    ext = Path(name).suffix.lower()
    info = DocInfo(name=name, kind=SUPPORTED.get(ext, "Text"), size=size)
    say = progress or (lambda _m: None)
    out: list[Passage] = []

    def add(order: int, loc: str, text: str) -> None:
        for chunk in _chunks(text):
            if len(out) >= MAX_PASSAGES:
                if "passage limit" not in " ".join(info.warnings):
                    info.warnings.append(f"Stopped at {MAX_PASSAGES:,} passages (passage limit).")
                return
            out.append(Passage(name, order, chunk, loc))
            info.chars += len(chunk)

    if ext == ".pdf":
        _read_pdf(fh, info, add, say)
    elif ext == ".docx":
        info.unit = "pages"
        _paged(_docx_text(fh), info, add)
    elif ext == ".pptx":
        _read_pptx(fh, info, add)
    elif ext in (".xlsx", ".xlsm"):
        _read_xlsx(fh, info, add, say)
    elif ext == ".xls":
        _read_xls(fh, info, add, say)
    elif ext in (".csv", ".tsv"):
        _read_csv(fh, info, add, ext)
    elif ext in (".html", ".htm"):
        _paged(_html_text(_decode(fh.read())), info, add)
    else:
        _paged(_decode(fh.read()), info, add)
    info.passages = len(out)
    if not out:
        info.warnings.append("No readable text found" + (" (it may be a scanned PDF without a text layer)." if ext == ".pdf" else "."))
    return out, info


# ---------------------------------------------------------------- formats

def _read_pdf(fh, info: DocInfo, add, say) -> None:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Reading PDFs needs the package 'pypdf'") from exc
    reader = PdfReader(fh)
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:  # noqa: BLE001
            info.warnings.append("The PDF is password-protected.")
            return
    n = len(reader.pages)
    info.units, info.unit = min(n, MAX_PAGES), "pages"
    if n > MAX_PAGES:
        info.warnings.append(f"Read the first {MAX_PAGES:,} of {n:,} pages (page limit).")
    empty = 0
    for i in range(info.units):
        try:
            text = reader.pages[i].extract_text() or ""
        except Exception:  # noqa: BLE001 - one bad page must not stop a long document
            text = ""
            info.warnings.append(f"Page {i + 1} could not be read.")
        if not text.strip():
            empty += 1
        add(i + 1, f"p.{i + 1}", text)
        if (i + 1) % 100 == 0:
            say(f"{info.name}: read {i + 1:,} of {info.units:,} pages")
    if empty and empty > info.units * 0.5:
        info.warnings.append(f"{empty} of {info.units} pages have no text layer (scanned?); OCR them first.")


def _docx_text(fh) -> str:
    with zipfile.ZipFile(fh) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"<w:br [^>]*w:type=\"page\"[^>]*/>|<w:lastRenderedPageBreak/>", "\f", xml)
    xml = re.sub(r"</w:p>(\s*</w:tc>)", r"\1", xml)
    xml = re.sub(r"</w:tc>(\s*</w:tr>)", r"\1", xml)
    xml = re.sub(r"</w:tc>", " | ", xml)
    xml = re.sub(r"</w:p>|</w:tr>|<w:br[^>]*/>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    return _tidy_cells(html.unescape(re.sub(r"<[^>]+>", "", xml)))


def _read_pptx(fh, info: DocInfo, add) -> None:
    with zipfile.ZipFile(fh) as z:
        names = z.namelist()
        slides = sorted((n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
        info.units, info.unit = len(slides), "slides"
        for n in slides:
            no = int(re.findall(r"\d+", n)[-1])
            text = _drawingml_text(z.read(n).decode("utf-8", "replace"))
            notes = f"ppt/notesSlides/notesSlide{no}.xml"
            if notes in names:
                nt = _drawingml_text(z.read(notes).decode("utf-8", "replace")).strip()
                if nt and not nt.isdigit():
                    text += "\n\nSpeaker notes: " + nt
            add(no, f"slide {no}", text)


def _drawingml_text(xml: str) -> str:
    xml = re.sub(r"</a:p>(\s*</a:txBody>\s*(<a:tcPr[^>]*/>|<a:tcPr.*?</a:tcPr>)?\s*</a:tc>)", r"\1", xml, flags=re.S)
    xml = re.sub(r"</a:tc>(\s*</a:tr>)", r"\1", xml)
    xml = re.sub(r"</a:p>", "\n", xml)
    xml = re.sub(r"</a:tc>", " | ", xml)
    xml = re.sub(r"</a:tr>", "\n", xml)
    parts = re.findall(r"<a:t>([^<]*)</a:t>|(\n)|( \| )", xml)
    return _tidy_cells(html.unescape("".join(a or b or c for a, b, c in parts)))


def _tidy_cells(text: str) -> str:
    """Table cells end with a paragraph break and a separator: put each table row on one line."""
    text = re.sub(r"\n?[ \t]*\|[ \t]*\n?", " | ", text)
    return re.sub(r"(?m)[ \t]*\|[ \t]*$", "", text)


def _rows_to_passages(sheet: str, rows: Iterator[list], info: DocInfo, add, order: int, say) -> None:
    """Spreadsheet rows -> passages. Each row is written as "Header: value | ..." so evidence keeps its meaning."""
    header: list[str] | None = None
    buf, first, n = [], 0, 0
    label = f"sheet '{sheet}' " if sheet else ""
    for r_no, row in enumerate(rows, 1):
        cells = ["" if v is None else str(v).strip() for v in row]
        if not any(cells):
            continue
        n += 1
        if n > MAX_ROWS:
            info.warnings.append(f"{sheet or info.name}: read the first {MAX_ROWS:,} rows (row limit).")
            break
        if header is None:
            header = [c or f"col{i + 1}" for i, c in enumerate(cells)]
            continue
        line = " | ".join(f"{header[i] if i < len(header) else f'col{i + 1}'}: {c}" for i, c in enumerate(cells) if c)
        if not buf:
            first = r_no
        buf.append(line)
        if sum(map(len, buf)) > CHUNK:
            add(order, f"{label}rows {first}-{r_no}", "\n".join(buf))
            buf = []
        if n % 20000 == 0:
            say(f"{info.name}: {sheet or 'rows'} {n:,} read")
    if buf:
        add(order, f"{label}rows {first}-{first + len(buf) - 1}" if len(buf) > 1 else f"{label}row {first}", "\n".join(buf))
    elif header and n == 1:
        add(order, f"{label}row 1", " | ".join(header))
    info.rows += max(n - 1, 0)


def _read_xlsx(fh, info: DocInfo, add, say) -> None:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise RuntimeError("Reading Excel files needs the package 'openpyxl'") from exc
    wb = load_workbook(fh, read_only=True, data_only=True)
    try:
        info.unit = "sheets"
        for i, ws in enumerate(wb.worksheets, 1):
            info.sheets.append(ws.title)
            _rows_to_passages(ws.title, ws.iter_rows(values_only=True), info, add, i, say)
        info.units = len(info.sheets)
    finally:
        wb.close()


def _read_xls(fh, info: DocInfo, add, say) -> None:
    try:
        import xlrd
    except ImportError as exc:
        raise RuntimeError("Reading old .xls files needs the package 'xlrd' (or save the file as .xlsx)") from exc
    book = xlrd.open_workbook(file_contents=fh.read(), on_demand=True)
    info.unit = "sheets"
    for i, sh in enumerate(book.sheets(), 1):
        info.sheets.append(sh.name)
        _rows_to_passages(sh.name, (sh.row_values(r) for r in range(sh.nrows)), info, add, i, say)
    info.units = len(info.sheets)


def _read_csv(fh, info: DocInfo, add, ext: str) -> None:
    raw = fh.read()
    text = _decode(raw)
    try:
        dialect = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel_tab if ext == ".tsv" else csv.excel
    info.units, info.unit = 1, "table"
    _rows_to_passages("", csv.reader(io.StringIO(text), dialect), info, add, 1, lambda _m: None)


def _html_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style|nav|footer).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</tr>|</div>", "\n", s)
    s = re.sub(r"(?i)</t[dh]>", " | ", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def _decode(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1", "replace")


def _paged(text: str, info: DocInfo, add, lines_per_page: int = 45) -> None:
    if "\f" in text:
        pages = text.split("\f")
    else:
        lines = text.splitlines()
        pages = ["\n".join(lines[i:i + lines_per_page]) for i in range(0, max(len(lines), 1), lines_per_page)]
    if len(pages) > MAX_PAGES:
        info.warnings.append(f"Read the first {MAX_PAGES:,} of {len(pages):,} pages (page limit).")
        pages = pages[:MAX_PAGES]
    info.units = len(pages)
    for i, page in enumerate(pages, 1):
        add(i, f"p.{i}", page)


def _chunks(page: str, size: int = CHUNK) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", page) if p.strip()]
    out, cur = [], ""
    for para in paras:
        while len(para) > size * 2:                        # very long paragraph (e.g. PDF without blank lines)
            cut = para.rfind(". ", 0, size) + 1 or size
            if cur:
                out.append(cur)
                cur = ""
            out.append(para[:cut].strip())
            para = para[cut:].strip()
        if len(cur) + len(para) > size and cur:
            out.append(cur)
            cur = ""
        cur = (cur + "\n" + para).strip()
    if cur:
        out.append(cur)
    return out


def tokens(text: str) -> list[str]:
    return WORD.findall(text.lower())


# ---------------------------------------------------------------- retrieval

class Index:
    """BM25 with an inverted index: fast on hundreds of thousands of passages."""

    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self.lens: list[int] = []
        self.post: dict[str, list[tuple[int, int]]] = {}
        for i, p in enumerate(passages):
            tf: dict[str, int] = {}
            toks = tokens(p.text)
            for t in toks:
                tf[t] = tf.get(t, 0) + 1
            self.lens.append(len(toks))
            for t, f in tf.items():
                self.post.setdefault(t, []).append((i, f))
        n = len(passages)
        self.avg = sum(self.lens) / max(n, 1)
        self.idf = {t: math.log(1 + (n - len(ps) + 0.5) / (len(ps) + 0.5)) for t, ps in self.post.items()}

    def search(self, query: str, phrases: list[str], k: int = 4) -> list[tuple[float, Passage]]:
        q = set(tokens(query) + [t for ph in phrases for t in tokens(ph)])
        acc: dict[int, float] = {}
        for t in q:
            idf = self.idf.get(t)
            if not idf:
                continue
            for i, f in self.post[t]:
                acc[i] = acc.get(i, 0.0) + idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * self.lens[i] / (self.avg or 1)))
        multi = [ph for ph in phrases if " " in ph]
        top = sorted(acc.items(), key=lambda x: -x[1])[: max(k * 25, 100)]
        scored = []
        for i, s in top:
            low = self.passages[i].text.lower()
            s += sum(1.5 for ph in multi if ph in low)
            scored.append((s, self.passages[i]))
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
