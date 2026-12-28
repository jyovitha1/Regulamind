from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def make_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "1. INTRODUCTION\n"
        "This regulatory section contains evidence for testing.\n"
        "2. SAFETY INFORMATION\n"
        "The safety information is preserved across the structure-aware chunk.",
    )
    output = BytesIO()
    document.save(output)
    document.close()
    return output.getvalue()


def test_fixed_and_structure_aware_chunkers():
    from app.chunking.chunkers import fixed_window_pages, structure_aware

    pages = [(1, "1. INTRODUCTION\nIntroduction text.\n2. SAFETY\nSafety text.")]
    fixed = fixed_window_pages(pages, chunk_size=20, overlap=5)
    structured = structure_aware(pages, chunk_size=20, overlap=5)

    assert fixed
    assert all(chunk["page_number"] == 1 for chunk in fixed)
    assert structured
    assert any(chunk["section_title"] for chunk in structured)


def test_generate_and_list_document_chunks():
    upload = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("chunk-test.pdf", make_pdf(), "application/pdf")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]

    for strategy in ("fixed_window", "structure_aware"):
        response = client.post(
            f"/api/documents/{document_id}/chunks",
            params={"strategy": strategy, "chunk_size": 300, "overlap": 50},
        )
        assert response.status_code == 200
        assert response.json()["strategy"] == strategy
        assert response.json()["chunk_count"] > 0

    chunks = client.get(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware"},
    )
    assert chunks.status_code == 200
    assert chunks.json()
    assert all(chunk["document_category"] == "EPAR" for chunk in chunks.json())
    assert all(chunk["page_number"] is not None for chunk in chunks.json())

    client.delete(f"/api/documents/{document_id}")


def test_fixed_window_does_not_split_dose_quantity():
    from app.chunking.chunkers import fixed_window

    text = "The recommended dose is 125 mg/kg once daily."
    chunks = fixed_window(text, chunk_size=24, overlap=3)
    assert "125 mg/kg" in " ".join(chunk["text"] for chunk in chunks)


def test_dose_lines_are_not_headings_and_pages_are_tracked():
    from app.chunking.chunkers import structure_aware

    chunks = structure_aware(
        [
            (1, "4.2 Posology and method of administration\nThe starting dose is\n0.25 mg once weekly."),
            (2, "4.3\nContraindications\nHypersensitivity to the active substance."),
        ]
    )

    assert "0.25 mg once weekly." in chunks[0]["text"]
    assert chunks[0]["section_title"].startswith("4.2")
    assert chunks[1]["section_title"] == "4.3 Contraindications"
    assert chunks[1]["page_number"] == 2
