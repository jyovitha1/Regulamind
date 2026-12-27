import hashlib
from pathlib import Path

import pymupdf


MAX_PDF_SIZE_BYTES = 25 * 1024 * 1024


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def validate_pdf(content: bytes) -> pymupdf.Document:
    if len(content) > MAX_PDF_SIZE_BYTES:
        raise ValueError("PDF exceeds the 25 MB upload limit")
    if not content.startswith(b"%PDF-"):
        raise ValueError("Uploaded file is not a valid PDF")

    try:
        document = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise ValueError("Uploaded file could not be opened as a PDF") from exc
    if document.page_count == 0:
        document.close()
        raise ValueError("PDF contains no pages")
    if document.is_encrypted:
        document.close()
        raise ValueError("Encrypted PDFs are not supported")
    return document


def save_pdf(storage_directory: Path, stored_filename: str, content: bytes) -> Path:
    storage_directory.mkdir(parents=True, exist_ok=True)
    destination = storage_directory / stored_filename
    destination.write_bytes(content)
    return destination
