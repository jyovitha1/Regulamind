from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

from app.main import app
from app.retrieval.bm25 import BM25Index, tokenize


client = TestClient(app)


def make_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "1. INTRODUCTION\nContraindications are described in the regulatory evidence.\n"
        "2. DOSAGE\nRecommended dosage is documented separately.",
    )
    output = BytesIO()
    document.save(output)
    document.close()
    return output.getvalue()


def test_bm25_tokenization_and_ranking():
    chunks = [
        {
            "id": "one",
            "document_id": "doc",
            "text": "Contraindications and regulatory evidence",
            "document_category": "EPAR",
            "section_title": "Introduction",
            "page_number": 1,
            "strategy": "structure_aware",
        },
        {
            "id": "two",
            "document_id": "doc",
            "text": "Dosage and administration",
            "document_category": "EPAR",
            "section_title": "Dosage",
            "page_number": 2,
            "strategy": "structure_aware",
        },
    ]
    index = BM25Index()
    index.rebuild(chunks)

    assert "contraindications" in tokenize("Contraindications!")
    results = index.search("contraindications evidence", top_k=2)
    assert results
    assert results[0]["chunk_id"] == "one"
    assert results[0]["score"] > 0


def test_bm25_api_with_document_filter():
    upload = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("bm25-test.pdf", make_pdf(), "application/pdf")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]

    chunks = client.post(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware", "chunk_size": 300, "overlap": 50},
    )
    assert chunks.status_code == 200

    search = client.post(
        "/api/search/bm25",
        json={"query": "contraindications", "top_k": 5, "document_id": document_id},
    )
    assert search.status_code == 200
    assert search.json()["mode"] == "bm25"
    assert search.json()["results"]
    assert all(
        result["metadata"]["document_id"] == document_id
        for result in search.json()["results"]
    )

    client.delete(f"/api/documents/{document_id}")


def test_bm25_rebuild_empty_clears_previous_documents():
    index = BM25Index()
    index.rebuild(
        [
            {
                "id": "one",
                "document_id": "doc",
                "text": "Contraindications and regulatory evidence",
                "document_category": "EPAR",
                "section_title": "Introduction",
                "page_number": 1,
                "strategy": "structure_aware",
            }
        ]
    )

    index.rebuild([])

    assert index.documents == {}
    assert index.search("contraindications") == []
