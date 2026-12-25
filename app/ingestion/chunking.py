import re
from dataclasses import dataclass

from app.config import settings
from app.ingestion.extraction import ExtractedPage


@dataclass
class Chunk:
    index: int
    content: str
    page: int | None = None



_SENTENCE = re.compile(r"(?<=[.!?])\s+")
# Coarsest boundary first: never cut a line if a line break will do, never cut a
# sentence if a sentence break will do, and only cut inside a word as a last resort.
_SEPARATORS = ((re.compile(r"\n"), "\n"), (_SENTENCE, " "), (re.compile(r" "), " "))


def _split_long(text: str, max_chars: int) -> list[str]:
    """Split text that is too long for one chunk, at the coarsest boundary available."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")

    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    for pattern, joiner in _SEPARATORS:
        pieces = [p.strip() for p in pattern.split(text) if p.strip()]
        if len(pieces) < 2:
            continue  # this separator doesn't occur: try a finer one

        parts: list[str] = []
        current = ""
        for piece in pieces:
            # A piece that is still too long is split again, with finer separators.
            for sub in _split_long(piece, max_chars) if len(piece) > max_chars else [piece]:
                if current and len(current) + len(joiner) + len(sub) > max_chars:
                    parts.append(current)
                    current = sub
                else:
                    current = f"{current}{joiner}{sub}" if current else sub
        if current:
            parts.append(current)
        return parts

    # No separator at all (e.g. one enormous token): hard cut.
    return [text[i : i + max_chars] for i in range(0, len(text), max_chars)]


def _build_units(
    pages: list[ExtractedPage],
    max_chars: int
) -> list[tuple[int | None, str]]:

    if max_chars <= 0:
        raise ValueError("max_chars must be positive")

    units: list[tuple[int | None, str]] = []

    for page in pages:

        paragraphs = re.split(r"\n{2,}", page.text)

        for paragraph in paragraphs:

            paragraph = paragraph.strip()

            if not paragraph:
                continue

            parts = _split_long(paragraph, max_chars)

            for part in parts:
                units.append((page.page, part))

    return units


def _merge_units(
    units: list[tuple[int | None, str]],
    max_chars: int,
) -> list[tuple[int | None, str]]:
    """Greedily merge paragraph units into chunk cores of at most max_chars.

    A core's page is the page of its first unit (the "start page" used for citations).
    """
    cores: list[tuple[int | None, str]] = []
    current_page: int | None = None
    current = ""

    for page, text in units:
        if current and len(current) + 2 + len(text) > max_chars:  # +2 for "\n\n"
            cores.append((current_page, current))
            current = ""

        if not current:
            current_page = page
            current = text
        else:
            current = f"{current}\n\n{text}"

    if current:
        cores.append((current_page, current))

    return cores


_TAIL_BOUNDARIES = (re.compile(r"\n+"), _SENTENCE, re.compile(r"\s+"))


def _overlap_tail(text: str, overlap: int) -> str:
    """Overlap for the next chunk: the end of `text`, starting at a clean boundary.

    Prefers starting at a line, then a sentence, then a word. To reach a line or
    sentence start the overlap may grow up to 3x `overlap`; it never shrinks below
    half of it (words: never below `overlap`).
    """
    if overlap <= 0:
        return ""
    if len(text) <= overlap:
        return text.strip()

    window = text[-overlap * 3 :]
    for boundary, min_size in zip(_TAIL_BOUNDARIES, (overlap // 2, overlap // 2, overlap)):
        best = None
        for m in boundary.finditer(window):
            if len(window) - m.end() >= min_size:
                best = m.end()  # keep the latest boundary that still leaves enough text
        if best is not None:
            return window[best:].strip()
    return window[-overlap:].strip()


def chunk_pages(
    pages: list[ExtractedPage],
    max_chars: int | None = None,
    overlap: int | None = None,
) -> list[Chunk]:
    max_chars = settings.chunk_max_char if max_chars is None else max_chars
    overlap = settings.chunk_overlap_char if overlap is None else overlap

    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if not 0 <= overlap < max_chars:
        raise ValueError("overlap must be >= 0 and smaller than max_chars")

    units = _build_units(pages, max_chars)
    cores = _merge_units(units, max_chars)

    chunks: list[Chunk] = []
    for i, (page, core) in enumerate(cores):
        content = core
        if i > 0:
            # Overlap comes from the previous *core*, not the previous chunk,
            # otherwise the overlap text would snowball from chunk to chunk.
            tail = _overlap_tail(cores[i - 1][1], overlap)
            if tail:
                content = f"{tail}\n\n{core}"
        chunks.append(Chunk(index=i, content=content, page=page))

    return chunks
