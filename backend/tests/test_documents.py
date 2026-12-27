from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

from app.api.routes import DOCUMENT_STORAGE
from app.main import app


client = TestClient(app)


def make_pdf(text: str = "Regulatory text") -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    output = BytesIO()
    document.save(output)
    document.close()
    return output.getvalue()


def test_upload_list_get_and_delete_document():
    pdf = make_pdf()
    upload = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("sample.pdf", pdf, "application/pdf")},
    )

    assert upload.status_code == 200
    record = upload.json()
    assert record["filename"] == "sample.pdf"
    assert record["document_type"] == "EPAR"
    assert record["page_count"] == 1

    listing = client.get("/api/documents")
    assert listing.status_code == 200
    assert any(item["id"] == record["id"] for item in listing.json())

    detail = client.get(f"/api/documents/{record['id']}")
    assert detail.status_code == 200
    assert detail.json()["sha256"] == record["sha256"]

    deletion = client.delete(f"/api/documents/{record['id']}")
    assert deletion.status_code == 200
    assert deletion.json()["deleted"] is True
    assert not (DOCUMENT_STORAGE / record["stored_filename"]).exists()


def test_duplicate_document_is_rejected():
    pdf = make_pdf("Duplicate test")
    first = client.post(
        "/api/documents/upload",
        data={"document_type": "SmPC"},
        files={"file": ("duplicate.pdf", pdf, "application/pdf")},
    )
    second = client.post(
        "/api/documents/upload",
        data={"document_type": "SmPC"},
        files={"file": ("duplicate-copy.pdf", pdf, "application/pdf")},
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["detail"]["document_id"] == first.json()["id"]
    client.delete(f"/api/documents/{first.json()['id']}")


def test_non_pdf_is_rejected():
    response = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("notes.txt", b"not a pdf", "text/plain")},
    )
    assert response.status_code == 422
