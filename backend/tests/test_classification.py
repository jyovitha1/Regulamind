from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

from app.classification.modality import MODALITY_LABELS, classify_text
from app.main import app


client = TestClient(app)


def test_classifier_six_labels_and_deterministic_prediction():
    assert len(MODALITY_LABELS) == 6
    prediction = classify_text(
        "The clinical trial efficacy endpoint in patients showed pharmacodynamic results."
    )
    assert prediction["label"] == "Clinical Evidence"
    assert 0 <= prediction["confidence"] <= 1

    unknown = classify_text("Unrelated prose with no regulatory vocabulary.")
    assert unknown["label"] == "Other Regulatory Content"
    assert unknown["confidence"] == 0


def make_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "1. SAFETY\nAdverse reaction warnings and contraindications are presented.",
    )
    output = BytesIO()
    document.save(output)
    document.close()
    return output.getvalue()


def test_document_classification_api():
    upload = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("classification-test.pdf", make_pdf(), "application/pdf")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]

    chunks = client.post(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware", "chunk_size": 300, "overlap": 50},
    )
    assert chunks.status_code == 200

    classification = client.post(
        f"/api/documents/{document_id}/classify",
        params={"strategy": "structure_aware"},
    )
    assert classification.status_code == 200
    assert classification.json()["classified_chunks"] > 0

    predictions = client.get("/api/classifications", params={"document_id": document_id})
    assert predictions.status_code == 200
    assert predictions.json()
    assert all(item["label"] in MODALITY_LABELS for item in predictions.json())

    client.delete(f"/api/documents/{document_id}")
