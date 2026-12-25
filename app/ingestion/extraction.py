import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from docx import Document
from docx.table import Table

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


class ExtractionError(Exception):
    """Permanent failure: the file can't be read, so retrying won't help."""


@dataclass
class ExtractedPage:
    text: str
    page: int | None = None


# Table-of-contents / index lines: "1.2 Polymorphism . . . . . . . 4" or "......"
_LEADER_LINE = re.compile(r"(\. ?){5,}")
# Inside a line, 2+ spaces between words (page-header padding, column gaps) -> one space.
# Leading indentation is kept, because it matters for code.
_INNER_SPACES = re.compile(r"(?<=\S) {2,}(?=\S)")


def _clean(text: str) -> str:
    # NFKC turns ligatures into plain letters ("\ufb01" -> "fi"), which otherwise break
    # keyword search and distort embeddings; it also normalizes non-breaking spaces.
    text = unicodedata.normalize("NFKC", text)
    # Postgres TEXT rejects NUL bytes (some PDFs contain them).
    text = text.replace("\x00", "").replace("\r\n", "\n")
    lines = [
        _INNER_SPACES.sub(" ", line.rstrip())
        for line in text.split("\n")
        if not _LEADER_LINE.search(line)  # drop table-of-contents lines
    ]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _header_key(line: str) -> str:
    """Normalise a first/last page line so "Title   iii" and "Title   28 / 30" match."""
    line = re.sub(r"\s+", " ", line.strip())
    line = re.sub(r"\s+(\d+|[ivxlc]{1,6})(\s*/\s*\d+)?$", "", line, flags=re.I)  # trailing page no.
    return line


def _strip_running_headers(pages: list[ExtractedPage]) -> list[ExtractedPage]:
    """Remove running headers/footers: lines near the top or bottom of a page that repeat
    on a large share of the pages. Left in, they pollute every chunk and every search."""
    if len(pages) < 5:
        return pages

    def edge(lines: list[str]) -> list[int]:
        idx = [i for i, l in enumerate(lines) if l.strip()]
        return idx[:2] + idx[-2:]

    counts: Counter = Counter()
    for p in pages:
        lines = p.text.split("\n")
        counts.update({_header_key(lines[i]) for i in edge(lines)})
    repeated = {k for k, n in counts.items() if k and n >= max(3, 0.3 * len(pages))}
    if not repeated:
        return pages

    out = []
    for p in pages:
        lines = p.text.split("\n")
        drop = {i for i in edge(lines) if _header_key(lines[i]) in repeated}
        text = _clean("\n".join(l for i, l in enumerate(lines) if i not in drop))
        if text:
            out.append(ExtractedPage(text=text, page=p.page))
    return out


def extract_pdf(file_path: Path) -> tuple[list[ExtractedPage], int]:
    pages: list[ExtractedPage] = []
    with pymupdf.open(file_path) as document:
        if document.needs_pass:
            raise ExtractionError("PDF is password protected")
        for index, page in enumerate(document):
            text = _clean(page.get_text("text", sort=True))
            if text:
                pages.append(ExtractedPage(text=text, page=index + 1))
        return _strip_running_headers(pages), document.page_count


def _table_text(table: Table) -> str:
    rows = []
    for row in table.rows:
        cells: list[str] = []
        for cell in row.cells:
            text = cell.text.strip()
            if not cells or text != cells[-1]:  # merged cells repeat their text
                cells.append(text)
        if any(cells):
            rows.append(" | ".join(cells))
    return "\n".join(rows)  # one block, so the chunker keeps the table together


def extract_docx(file_path: Path) -> tuple[list[ExtractedPage], None]:
    document = Document(str(file_path))
    parts: list[str] = []

    # iter_inner_content yields paragraphs and tables in document order.
    for block in document.iter_inner_content():
        text = _table_text(block) if isinstance(block, Table) else block.text
        if text.strip():
            parts.append(text)

    text = _clean("\n\n".join(parts))
    return ([ExtractedPage(text=text)] if text else []), None


def extract_txt(file_path: Path) -> tuple[list[ExtractedPage], None]:
    raw = file_path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")  # older files; never fails
    text = _clean(text)
    return ([ExtractedPage(text=text)] if text else []), None


def extract_text(file_path: Path) -> tuple[list[ExtractedPage], int | None]:
    """Returns (pages, page_count). page_count is None for formats without pages."""
    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ExtractionError(f"Unsupported file type: {suffix or 'none'}")

    try:
        if suffix == ".pdf":
            pages, page_count = extract_pdf(file_path)
        elif suffix == ".docx":
            pages, page_count = extract_docx(file_path)
        else:
            pages, page_count = extract_txt(file_path)
    except ExtractionError:
        raise
    except Exception as e:  # corrupt or malformed file: library errors vary
        raise ExtractionError(f"Could not read {suffix} file: {e}") from e

    if not pages:
        raise ExtractionError("No extractable text (scanned PDF? OCR is not supported yet)")
    return pages, page_count
