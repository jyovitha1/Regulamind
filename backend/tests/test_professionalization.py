from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def upload_pdf(name: str = "page-verification.pdf") -> str:
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Contraindication evidence for severe hypersensitivity.")
    output = BytesIO()
    pdf.save(output)
    pdf.close()
    response = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": (name, output.getvalue(), "application/pdf")},
    )
    assert response.status_code == 200
    document_id = response.json()["id"]
    chunks = client.post(
        f"/api/documents/{document_id}/chunks",
        params={"chunk_size": 300, "overlap": 50},
    )
    assert chunks.status_code == 200
    return document_id


def test_citation_page_verification_and_pdf_export():
    document_id = upload_pdf()
    chunks = client.get(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware"},
    )
    assert chunks.status_code == 200
    chunk = chunks.json()[0]

    verification = client.post(
        f"/api/documents/{document_id}/verify-citation",
        params={"chunk_id": chunk["id"], "page_number": chunk["page_number"]},
    )
    assert verification.status_code == 200
    assert verification.json()["page_in_range"] is True

    report = client.post(
        "/api/reports/pdf",
        json={
            "title": "Test report",
            "content": {"summary": "Source-backed test"},
            "disclaimer": "AI-generated test report",
        },
    )
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("application/pdf")
    assert report.content.startswith(b"%PDF")

    client.delete(f"/api/documents/{document_id}")


def test_audit_filters_and_missing_document():
    audit = client.get("/api/audit", params={"activity_type": "chat", "search": "none"})
    assert audit.status_code == 200

    missing = client.post(
        "/api/documents/missing/verify-citation",
        params={"chunk_id": "missing", "page_number": 1},
    )
    assert missing.status_code == 404
