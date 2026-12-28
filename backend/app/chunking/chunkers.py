import re
import uuid
from typing import Iterable


# "4.2 Posology" or "4. CLINICAL PARTICULARS": section number, then a capitalised title.
NUMBERED_HEADING = re.compile(r"^(?:1?\d(?:\.\d{1,2})+\.?|1?\d\.)\s+[A-Z][A-Za-z].*$")
# A section number alone on its line; the title follows on the next line.
NUMBER_ONLY = re.compile(r"^(?:1?\d(?:\.\d{1,2})+\.?|1?\d\.)$")
# A whole line in capitals, at least two words.
CAPS_HEADING = re.compile(r"^[A-Z][A-Z0-9/&()'\-]*(?:\s+[A-Z0-9/&()'\-]+)+:?$")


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
    if not stripped or len(stripped) > 160 or len(stripped.split()) > 18:
        return False
    if stripped.endswith((".", ",", ";")):
        return False
    return bool(NUMBERED_HEADING.match(stripped) or CAPS_HEADING.match(stripped))


def _is_split_title(line: str) -> bool:
    return (
        line[:1].isupper()
        and len(line) <= 120
        and len(line.split()) <= 14
        and not line.endswith((".", ",", ";"))
    )


def structure_aware(pages: Iterable[tuple[int, str]], chunk_size: int = 1000, overlap: int = 150) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    lines = [
        (page_number, raw.strip())
        for page_number, page_text in pages
        for raw in page_text.splitlines()
        if raw.strip()
    ]

    # Each section keeps its own lines and the page every line came from.
    sections: list[tuple[str | None, list[tuple[int, str]]]] = [(None, [])]
    index = 0
    while index < len(lines):
        page_number, line = lines[index]
        following = lines[index + 1][1] if index + 1 < len(lines) else ""
        if NUMBER_ONLY.match(line) and _is_split_title(following):
            sections.append((f"{line} {following}", [(page_number, line), lines[index + 1]]))
            index += 2
            continue
        if _looks_like_heading(line):
            sections.append((line, []))
        sections[-1][1].append((page_number, line))
        index += 1

    chunks = []
    for title, section_lines in sections:
        if not section_lines:
            continue
        text = "\n".join(line for _, line in section_lines)
        spans, cursor = [], 0
        for page_number, line in section_lines:
            spans.append((cursor, cursor + len(line), page_number))
            cursor += len(line) + 1
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            touched = [page for low, high, page in spans if low < end and high > start]
            body = text[start:end].strip()
            if body and touched:
                chunks.append(
                    {
                        "text": body,
                        "section_title": title,
                        "page_number": touched[0],
                        "page_end": touched[-1],
                    }
                )
            if end == len(text):
                break
            start = end - overlap
    return chunks


def new_chunk_id() -> str:
    return str(uuid.uuid4())
