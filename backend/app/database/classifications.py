import sqlite3
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS classifications (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    label TEXT NOT NULL,
    confidence REAL NOT NULL,
    scores TEXT NOT NULL
);
"""


class ClassificationRepository:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        with sqlite3.connect(self.database_path) as connection:
            connection.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def replace_chunk(self, chunk_id: str, document_id: str, label: str, confidence: float, scores: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO classifications (chunk_id, document_id, label, confidence, scores)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(chunk_id) DO UPDATE SET
                    document_id=excluded.document_id,
                    label=excluded.label,
                    confidence=excluded.confidence,
                    scores=excluded.scores
                """,
                (chunk_id, document_id, label, confidence, scores),
            )

    def list(self, document_id: str | None = None, label: str | None = None) -> list[dict]:
        query = "SELECT * FROM classifications WHERE 1 = 1"
        parameters: list = []
        if document_id:
            query += " AND document_id = ?"
            parameters.append(document_id)
        if label:
            query += " AND label = ?"
            parameters.append(label)
        query += " ORDER BY rowid"
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]
