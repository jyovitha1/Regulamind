from pathlib import Path
import math


class VectorIndex:
    def __init__(
        self,
        persist_directory: Path,
        collection_name: str = "regulamind_chunks",
        expected_dimension: int | None = None,
    ):
        persist_directory.mkdir(parents=True, exist_ok=True)
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.expected_dimension = expected_dimension
        self.client = None
        self.collection = None
        self._fallback: dict[str, dict] = {}
        self.collection_recreated = False
        self.dimension_marker = "regulamind_embedding_dimension"

    def _ensure_backend(self) -> None:
        if self.collection is not None or self.client is not None:
            return
        try:
            import chromadb

            self.client = chromadb.PersistentClient(path=str(self.persist_directory))
            if self.expected_dimension is None or self.expected_dimension <= 0:
                raise RuntimeError("Vector index requires a positive embedding dimension")

            existing = None
            try:
                existing = self.client.get_collection(name=self.collection_name)
            except Exception:
                existing = None

            if existing is not None:
                metadata = dict(existing.metadata or {})
                stored_dimension = metadata.get(self.dimension_marker)
                actual_dimension = None
                if existing.count():
                    peek = existing.peek(limit=1)
                    embeddings = peek.get("embeddings")
                    if embeddings is not None and len(embeddings):
                        actual_dimension = len(embeddings[0])

                mismatch = (
                    stored_dimension is not None
                    and int(stored_dimension) != self.expected_dimension
                ) or (
                    actual_dimension is not None
                    and actual_dimension != self.expected_dimension
                )

                if mismatch:
                    self.client.delete_collection(name=self.collection_name)
                    existing = None
                    self.collection_recreated = True
                elif stored_dimension is None:
                    # Legacy collections have no dimension marker. Recreate when empty:
                    # dimension cannot be inferred safely from an empty collection.
                    if existing.count() == 0:
                        self.client.delete_collection(name=self.collection_name)
                        existing = None
                        self.collection_recreated = True
                    else:
                        existing.modify(
                            metadata={
                                "hnsw:space": "cosine",
                                self.dimension_marker: str(self.expected_dimension),
                            }
                        )

            if existing is None:
                existing = self.client.create_collection(
                    name=self.collection_name,
                    metadata={
                        "hnsw:space": "cosine",
                        self.dimension_marker: str(self.expected_dimension),
                    },
                )
            self.collection = existing
        except (ImportError, OSError):
            self.client = object()

    def validate_embeddings(self, embeddings: list[list[float]]) -> None:
        if not embeddings:
            raise RuntimeError("Cannot index an empty embedding list")
        for embedding in embeddings:
            if len(embedding) != self.expected_dimension:
                raise RuntimeError(
                    f"Embedding dimension mismatch: expected {self.expected_dimension}, "
                    f"got {len(embedding)}"
                )

    def upsert(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict],
    ) -> None:
        if not ids:
            return
        self.validate_embeddings(embeddings)
        self._ensure_backend()
        if self.collection is None:
            for chunk_id, embedding, document, metadata in zip(ids, embeddings, documents, metadatas):
                self._fallback[chunk_id] = {
                    "embedding": embedding,
                    "document": document,
                    "metadata": metadata,
                }
            return
        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        document_id: str | None = None,
    ) -> list[dict]:
        self._ensure_backend()
        if self.collection is None:
            def cosine(left: list[float], right: list[float]) -> float:
                dot = sum(a * b for a, b in zip(left, right))
                left_norm = math.sqrt(sum(a * a for a in left))
                right_norm = math.sqrt(sum(b * b for b in right))
                return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0

            ranked = [
                (chunk_id, record)
                for chunk_id, record in self._fallback.items()
                if not document_id or record["metadata"].get("document_id") == document_id
            ]
            ranked.sort(
                key=lambda item: cosine(query_embedding, item[1]["embedding"]),
                reverse=True,
            )
            return [
                {
                    "chunk_id": chunk_id,
                    "text": record["document"],
                    "metadata": record["metadata"],
                    "distance": 1 - cosine(query_embedding, record["embedding"]),
                    "similarity": cosine(query_embedding, record["embedding"]),
                }
                for chunk_id, record in ranked[:top_k]
            ]
        where = {"document_id": document_id} if document_id else None
        if self.collection is None or self.collection.count() == 0:
            return []
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, max(1, self.collection.count())),
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        return [
            {
                "chunk_id": chunk_id,
                "text": document,
                "metadata": metadata,
                "distance": distance,
                "similarity": 1 - distance,
            }
            for chunk_id, document, metadata, distance in zip(
                ids, documents, metadatas, distances
            )
        ]

    def delete_document(self, document_id: str) -> None:
        self._ensure_backend()
        if self.collection is None:
            to_delete = [
                chunk_id
                for chunk_id, record in self._fallback.items()
                if record["metadata"].get("document_id") == document_id
            ]
            for chunk_id in to_delete:
                del self._fallback[chunk_id]
            return
        try:
            self.collection.delete(where={"document_id": document_id})
        except Exception:
            # Collection deletion by metadata is unsupported by some backends/versions.
            raise
