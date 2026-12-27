import sqlite3
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    section_title TEXT,
    page_number INTEGER,
    text TEXT NOT NULL,
    document_category TEXT NOT NULL,
    strategy TEXT NOT NULL,
    embedding TEXT,
    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
);
"""


class ChunkRepository:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        with sqlite3.connect(self.database_path) as connection:
            connection.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def replace_document_chunks(self, document_id: str, chunks: list[dict]) -> int:
        with self._connect() as connection:
            strategy = chunks[0]["strategy"] if chunks else None
            if not strategy:
                return 0
            connection.execute(
                "DELETE FROM chunks WHERE document_id = ? AND strategy = ?",
                (document_id, strategy),
            )
            connection.executemany(
                """
                INSERT INTO chunks (
                    id, document_id, section_title, page_number, text,
                    document_category, strategy, embedding
                ) VALUES (
                    :id, :document_id, :section_title, :page_number, :text,
                    :document_category, :strategy, :embedding
                )
                """,
                chunks,
            )
            total = connection.execute(
                "SELECT COUNT(*) FROM chunks WHERE document_id = ?", (document_id,)
            ).fetchone()[0]
            connection.execute(
                "UPDATE documents SET chunk_count = ?, processing_status = 'processed' WHERE id = ?",
                (total, document_id),
            )
        return len(chunks)

    def list_for_document(self, document_id: str, strategy: str | None = None) -> list[dict]:
        query = "SELECT * FROM chunks WHERE document_id = ?"
        parameters: tuple = (document_id,)
        if strategy:
            query += " AND strategy = ?"
            parameters = (document_id, strategy)
        query += " ORDER BY rowid"
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]
