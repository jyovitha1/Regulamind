from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

from app.main import app
from app.regulatory import compare_requirements, extract_requirements


client = TestClient(app)


def test_table_requirements_and_section_matching():
    base = [{
        "id": "b1",
        "document_id": "base",
        "section": "3. Submission",
        "page_number": 4,
        "chunk_id": "c1",
        "text": "Requirement | Limit\nSubmission | Sponsors must submit within 30 days",
        "sentence": "Sponsors must submit within 30 days",
    }]
    base_requirements = extract_requirements([{
        "id": "c1",
        "document_id": "base",
        "section_title": "3. Submission",
        "page_number": 4,
        "text": "Requirement | Limit\nSubmission | Sponsors must submit within 30 days",
    }])
    candidate_requirements = [{
        "id": "c2",
        "document_id": "candidate",
        "section": "3 Submission",
        "page_number": 5,
        "chunk_id": "c2",
        "sentence": "Sponsors must submit within 60 days",
    }]

    assert any(item["source_type"] == "table" for item in base_requirements)
    findings = compare_requirements(base_requirements, candidate_requirements)
    assert findings
    assert findings[0]["status"] in {"changed", "removed"}


def test_evaluation_metrics_normalize_text():
    response = client.post(
        "/api/evaluation/run",
        json={
            "expected_findings": [{"base_text": "A must do X", "candidate_text": "A must do Y", "status": "changed"}],
            "predicted_findings": [{"base_text": "  A must do X ", "candidate_text": "A must do Y", "status": "CHANGED"}],
        },
    )
    assert response.status_code == 200
    assert response.json()["true_positives"] == 1
    assert response.json()["precision"] == 1.0
    assert response.json()["f1"] == 1.0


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
