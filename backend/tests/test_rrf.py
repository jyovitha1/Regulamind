from io import BytesIO

import pymupdf
from fastapi.testclient import TestClient

import app.api.routes as routes
from app.main import app
from app.retrieval.rrf import reciprocal_rank_fusion


client = TestClient(app)


def test_rrf_combines_and_deduplicates_rankings():
    bm25 = [
        {"chunk_id": "a", "text": "A", "score": 4.0},
        {"chunk_id": "b", "text": "B", "score": 2.0},
    ]
    vector = [
        {"chunk_id": "b", "text": "B", "similarity": 0.9},
        {"chunk_id": "c", "text": "C", "similarity": 0.8},
    ]

    results = reciprocal_rank_fusion([bm25, vector], k=60, top_k=5)

    assert len(results) == 3
    assert results[0]["chunk_id"] == "b"
    assert set(results[0]["source_rankings"]) == {"ranking_0", "ranking_1"}
    assert all(result["rrf_score"] > 0 for result in results)


def test_rrf_hybrid_api(monkeypatch):
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Hazard identification and risk analysis evidence.")
    output = BytesIO()
    pdf.save(output)
    pdf.close()

    upload = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("hybrid-test.pdf", output.getvalue(), "application/pdf")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]
    chunks = client.post(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware", "chunk_size": 300, "overlap": 50},
    )
    assert chunks.status_code == 200

    def fake_embeddings(values):
        return [[0.0] * 383 + [1.0] for _ in values]

    monkeypatch.setattr(routes.embedding_service, "encode", fake_embeddings)
    monkeypatch.setattr(
        routes.vector_index,
        "search",
        lambda query_embedding, top_k=5, document_id=None: [
            {
                "chunk_id": routes.chunk_repository.list_for_document(document_id)[0]["id"],
                "text": "Hazard identification and risk analysis evidence.",
                "metadata": {"document_id": document_id},
                "similarity": 0.9,
            }
        ][:top_k],
    )

    response = client.post(
        "/api/search/hybrid",
        json={"query": "hazard risk", "top_k": 5, "document_id": document_id},
    )
    assert response.status_code == 200
    assert response.json()["mode"] == "hybrid"
    assert response.json()["results"]

    client.delete(f"/api/documents/{document_id}")
