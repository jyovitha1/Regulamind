from io import BytesIO
from pathlib import Path
import tempfile
import shutil
import gc

import pymupdf
from fastapi.testclient import TestClient
import chromadb

import app.api.routes as routes
from app.retrieval.vector import VectorIndex
from app.main import app


client = TestClient(app)


def make_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "1. INTRODUCTION\nVector retrieval introduction and regulatory evidence.\n"
        "2. SAFETY\nSafety section contains contraindication evidence.",
    )
    output = BytesIO()
    document.save(output)
    document.close()
    return output.getvalue()


def fake_embedding(values: list[str]) -> list[list[float]]:
    vectors = []
    for value in values:
        lowered = value.lower()
        vector = [0.0] * 384
        vector[0] = 1.0 if "safety" in lowered or "contradication" in lowered else 0.0
        vector[1] = 1.0 if "regulatory" in lowered or "evidence" in lowered else 0.0
        vector[2] = 1.0
        vectors.append(vector)
    return vectors


def test_fake_embeddings_cover_configured_dimension():
    embeddings = fake_embedding(["regulatory evidence"])
    assert len(embeddings) == 1
    assert len(embeddings[0]) == 384


def test_vector_index_and_search():
    routes.embedding_service.encode = fake_embedding
    upload = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("vector-test.pdf", make_pdf(), "application/pdf")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]

    chunks = client.post(
        f"/api/documents/{document_id}/chunks",
        params={"strategy": "structure_aware", "chunk_size": 300, "overlap": 50},
    )
    assert chunks.status_code == 200

    indexed = client.post(
        f"/api/documents/{document_id}/index",
        params={"strategy": "structure_aware"},
    )
    assert indexed.status_code == 200
    assert indexed.json()["indexed_chunks"] > 0

    search = client.post(
        "/api/search/vector",
        json={"query": "regulatory evidence", "top_k": 3, "document_id": document_id},
    )
    assert search.status_code == 200
    assert search.json()["mode"] == "vector"
    assert search.json()["results"]
    assert all(
        result["metadata"]["document_id"] == document_id
        for result in search.json()["results"]
    )

    client.delete(f"/api/documents/{document_id}")


def test_existing_collection_dimension_mismatch_is_recreated():
    directory = tempfile.mkdtemp()
    try:
        persist_directory = Path(directory)
        chroma_client = chromadb.PersistentClient(path=str(persist_directory))
        old_collection = chroma_client.create_collection(
            "regulamind_chunks",
            metadata={"hnsw:space": "cosine"},
        )
        old_collection.upsert(
            ids=["old-chunk"],
            embeddings=[[0.0] * 4],
            documents=["old"],
            metadatas=[{"document_id": "old-document"}],
        )

        vector_index = VectorIndex(persist_directory, expected_dimension=384)
        vector_index._ensure_backend()

        assert vector_index.collection_recreated is True
        assert vector_index.collection.count() == 0
        assert vector_index.collection.metadata["regulamind_embedding_dimension"] == "384"
    finally:
        gc.collect()
        shutil.rmtree(directory, ignore_errors=True)


def test_document_process_is_retrievable_and_has_chunks():
    routes.embedding_service.encode = fake_embedding
    upload = client.post(
        "/api/documents/upload",
        data={"document_type": "EPAR"},
        files={"file": ("process-test.pdf", make_pdf(), "application/pdf")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]

    processed = client.post(f"/api/documents/{document_id}/process")
    assert processed.status_code == 200
    assert processed.json()["processing_status"] == "processed"
    assert processed.json()["chunk_count"] > 0

    chunks = client.get(f"/api/documents/{document_id}/chunks")
    assert chunks.status_code == 200
    assert len(chunks.json()) > 0

    client.delete(f"/api/documents/{document_id}")
