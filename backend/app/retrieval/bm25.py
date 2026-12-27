import math
import re
from collections import Counter


TOKEN_PATTERN = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?")


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_PATTERN.findall(text)]


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.documents: dict[str, dict] = {}

    def rebuild(self, chunks: list[dict]) -> None:
        self.documents = {}
        self.tokenized = {}
        tokenized = self.tokenized
        lengths = []
        for chunk in chunks:
            chunk_id = chunk["id"]
            tokens = tokenize(chunk["text"])
            tokenized[chunk_id] = tokens
            lengths.append(len(tokens))
            self.documents[chunk_id] = chunk

        if not lengths:
            self.average_length = 0
            self.document_frequencies = {}
            return

        self.average_length = sum(lengths) / len(lengths)
        document_frequencies: Counter[str] = Counter()
        for tokens in tokenized.values():
            document_frequencies.update(set(tokens))

        self.document_frequencies = dict(document_frequencies)

    def search(self, query: str, top_k: int = 5, document_id: str | None = None) -> list[dict]:
        if not getattr(self, "tokenized", None):
            return []

        query_terms = set(tokenize(query))
        total_documents = len(self.tokenized)
        scored = []
        for chunk_id, tokens in self.tokenized.items():
            chunk = self.documents[chunk_id]
            if document_id and chunk.get("document_id") != document_id:
                continue

            frequencies = Counter(tokens)
            length = len(tokens)
            score = 0.0
            for term in query_terms:
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                document_frequency = self.document_frequencies.get(term, 0)
                inverse_document_frequency = math.log(
                    1 + (total_documents - document_frequency + 0.5)
                    / (document_frequency + 0.5)
                )
                normalization = 1 - self.b + self.b * (
                    length / self.average_length if self.average_length else 1
                )
                score += inverse_document_frequency * (
                    frequency * (self.k1 + 1) / (frequency + self.k1 * normalization)
                )

            if score > 0:
                scored.append((score, chunk_id))

        scored.sort(key=lambda item: (-item[0], item[1]))
        results = []
        for score, chunk_id in scored[:top_k]:
            chunk = self.documents[chunk_id]
            results.append(
                {
                    "chunk_id": chunk_id,
                    "text": chunk["text"],
                    "metadata": {
                        "document_id": chunk["document_id"],
                        "document_category": chunk["document_category"],
                        "section_title": chunk["section_title"] or "",
                        "page_number": chunk["page_number"] or 0,
                        "strategy": chunk["strategy"],
                    },
                    "score": score,
                }
            )
        return results
