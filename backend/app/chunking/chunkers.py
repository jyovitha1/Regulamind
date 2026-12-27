import re
import uuid
from typing import Iterable


HEADING_PATTERN = re.compile(
    r"^\s*(?:"
    r"(?:[0-9]+(?:\.[0-9]+)*[.\s]+)|"
    r"(?:[A-Z][A-Z0-9\s/&()'-]{3,}:?)"
    r")",
)


def fixed_window(text: str, chunk_size: int = 1000, overlap: int = 150) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # Keep numeric dose/quantity expressions intact when a window boundary falls inside them.
            quantity_pattern = re.compile(
                r"\b\d+(?:[.,]\d+)?\s*(?:mg(?:/kg)?|mcg|µg|ml|mL|l|g|iu|dose(?:s)?|tablets?)\b",
                re.I,
            )
            for quantity in quantity_pattern.finditer(text):
                if quantity.start() < end < quantity.end():
                    end = quantity.end()
                    break
        chunks.append({"text": text[start:end].strip(), "section_title": None})
        if end == len(text):
            break
        start = end - overlap
    return [chunk for chunk in chunks if chunk["text"]]


def fixed_window_pages(pages: Iterable[tuple[int, str]], chunk_size: int = 1000, overlap: int = 150) -> list[dict]:
    page_list = list(pages)
    boundaries: list[tuple[int, int, int]] = []
    cursor = 0
    for page_number, text in page_list:
        boundaries.append((cursor, cursor + len(text), page_number))
        cursor += len(text) + 1
    text = "\n".join(page_text for _, page_text in page_list)
    chunks = fixed_window(text, chunk_size, overlap)
    result = []
    for index, chunk in enumerate(chunks):
        start = 0
        if index:
            start = index * (chunk_size - overlap)
        page_number = next(
            (number for lower, upper, number in boundaries if lower <= start < upper),
            page_list[0][0] if page_list else 1,
        )
        result.append({**chunk, "page_number": page_number})
    return result


def _looks_like_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 160:
        return False
    if HEADING_PATTERN.match(stripped):
        words = stripped.split()
        return len(words) <= 18
    return False


def structure_aware(pages: Iterable[tuple[int, str]], chunk_size: int = 1000, overlap: int = 150) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    sections: list[dict] = []
    current_title: str | None = None
    current_page = 1
    current_parts: list[str] = []

    def flush():
        text = "\n".join(current_parts).strip()
        if text:
            sections.append(
                {"text": text, "section_title": current_title, "page_number": current_page}
            )

    for page_number, page_text in pages:
        for raw_line in page_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if _looks_like_heading(line):
                flush()
                current_parts = []
                current_title = line
                current_page = page_number
            else:
                if not current_parts:
                    current_page = page_number
                current_parts.append(line)
    flush()

    chunks = []
    for section in sections:
        windows = fixed_window(section["text"], chunk_size, overlap)
        for window in windows:
            chunks.append(
                {
                    "text": window["text"],
                    "section_title": section["section_title"],
                    "page_number": section["page_number"],
                }
            )
    return chunks


def new_chunk_id() -> str:
    return str(uuid.uuid4())
