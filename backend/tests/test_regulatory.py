from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def upload_document(filename: str, text: str) -> str:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    output = BytesIO()
    document.save(output)
    document.close()
    response = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": (filename, output.getvalue(), "application/pdf")},
    )
    assert response.status_code == 200
    document_id = response.json()["id"]
    chunks = client.post(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware", "chunk_size": 500, "overlap": 50},
    )
    assert chunks.status_code == 200
    return document_id


def test_requirement_extraction_version_comparison_review_and_evaluation():
    base_id = upload_document(
        "base.pdf",
        "Section 1. Sponsors must submit the report within 30 days.",
    )
    candidate_id = upload_document(
        "candidate.pdf",
        "Section 1. Sponsors must submit the report within 60 days.",
    )

    extracted = client.post(f"/api/documents/{base_id}/requirements/extract")
    assert extracted.status_code == 200
    assert extracted.json()["requirement_count"] >= 1

    comparison = client.post(
        "/api/documents/compare-versions",
        json={"base_document_id": base_id, "candidate_document_id": candidate_id},
    )
    assert comparison.status_code == 200
    assert comparison.json()["finding_count"] >= 1
    finding_id = comparison.json()["findings"][0]["id"]

    review = client.post(
        "/api/requirements/review",
        json={
            "finding_id": finding_id,
            "document_ids": [base_id, candidate_id],
            "decision": "accepted",
            "reviewer": "tester",
        },
    )
    assert review.status_code == 200

    evaluation = client.post(
        "/api/evaluation/run",
        json={"expected_findings": [], "predicted_findings": []},
    )
    assert evaluation.status_code == 200
    assert evaluation.json()["precision"] == 0.0

    client.delete(f"/api/documents/{base_id}")
    client.delete(f"/api/documents/{candidate_id}")
