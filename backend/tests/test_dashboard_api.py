from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

import app.api.routes as routes
from app.main import app


client = TestClient(app)


def make_pdf(text: str) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    output = BytesIO()
    document.save(output)
    document.close()
    return output.getvalue()


def upload_document(name: str, text: str) -> str:
    response = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": (name, make_pdf(text), "application/pdf")},
    )
    assert response.status_code == 200
    document_id = response.json()["id"]
    chunks = client.post(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware", "chunk_size": 300, "overlap": 50},
    )
    assert chunks.status_code == 200
    return document_id


async def fake_generate(system_prompt: str, user_prompt: str) -> str:
    if "potential gaps" in system_prompt.lower():
        return '{"findings":[{"title":"Review requested","severity":"medium","status":"AI-generated potential gap","description":"Evidence should be reviewed","evidence_source_numbers":[1]}]}'
    return '{"similarities":[{"text":"Both discuss safety","evidence_source_numbers":[1]}],"differences":[],"conflicts":[],"caveats":["Verify against source documents"]}'


def test_comparison_gap_and_audit(monkeypatch):
    monkeypatch.setattr(routes.groq_client, "generate", fake_generate)
    document_a = upload_document("dashboard-a.pdf", "Safety evidence A: contraindication requires review.")
    document_b = upload_document("dashboard-b.pdf", "Safety evidence B: contraindication is documented.")

    comparison = client.post(
        "/api/documents/compare",
        json={"document_ids": [document_a, document_b]},
    )
    assert comparison.status_code == 200
    assert comparison.json()["disclaimer"].startswith("AI-generated")
    assert comparison.json()["evidence"]

    gap = client.post(
        "/api/documents/gap-analysis",
        json={"document_id": document_a, "reference_document_id": document_b},
    )
    assert gap.status_code == 200
    assert gap.json()["classification"].startswith("AI-generated")
    assert gap.json()["findings"]

    audit = client.get("/api/audit")
    assert audit.status_code == 200
    assert any(record["activity_type"] == "comparison" for record in audit.json())
    assert any(record["activity_type"] == "gap_analysis" for record in audit.json())

    client.delete(f"/api/documents/{document_a}")
    client.delete(f"/api/documents/{document_b}")


def test_missing_document_comparison():
    response = client.post(
        "/api/documents/compare",
        json={"document_ids": ["missing-a", "missing-b"]},
    )
    assert response.status_code == 404
