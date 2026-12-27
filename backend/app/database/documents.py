import sqlite3
import uuid
from pathlib import Path
from typing import Optional


SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    stored_filename TEXT NOT NULL,
    document_type TEXT NOT NULL,
    upload_timestamp TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    processing_status TEXT NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL UNIQUE,
    file_size INTEGER NOT NULL
);
"""


class DocumentRepository:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.database_path) as connection:
            connection.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def create(self, record: dict) -> dict:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO documents (
                    id, filename, stored_filename, document_type, upload_timestamp,
                    page_count, processing_status, chunk_count, sha256, file_size
                ) VALUES (
                    :id, :filename, :stored_filename, :document_type, :upload_timestamp,
                    :page_count, :processing_status, :chunk_count, :sha256, :file_size
                )
                """,
                record,
            )
        return self.get(record["id"])

    def get(self, document_id: str) -> Optional[dict]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return dict(row) if row else None

    def list(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM documents ORDER BY upload_timestamp DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def find_by_sha256(self, sha256: str) -> Optional[dict]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE sha256 = ?", (sha256,)
            ).fetchone()
        return dict(row) if row else None

    def update_processing(self, document_id: str, status: str, chunk_count: int = 0) -> Optional[dict]:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE documents
                SET processing_status = ?, chunk_count = ?
                WHERE id = ?
                """,
                (status, chunk_count, document_id),
            )
        return self.get(document_id)

    def delete(self, document_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM documents WHERE id = ?", (document_id,)
            )
        return cursor.rowcount > 0


def new_document_id() -> str:
    return str(uuid.uuid4())
