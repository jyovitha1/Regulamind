import sqlite3
import uuid
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_history (
    id TEXT PRIMARY KEY,
    activity_type TEXT NOT NULL,
    document_ids TEXT NOT NULL,
    query TEXT,
    result TEXT NOT NULL,
    citations TEXT NOT NULL,
    verification TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class AuditRepository:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        with sqlite3.connect(self.database_path) as connection:
            connection.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def create(
        self,
        activity_type: str,
        document_ids: list[str],
        query: str | None,
        result: str,
        citations: str,
        verification: str,
        created_at: str,
    ) -> dict:
        record_id = str(uuid.uuid4())
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO audit_history (
                    id, activity_type, document_ids, query, result,
                    citations, verification, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record_id,
                    activity_type,
                    ",".join(document_ids),
                    query,
                    result,
                    citations,
                    verification,
                    created_at,
                ),
            )
        return self.get(record_id)

    def get(self, record_id: str) -> dict:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM audit_history WHERE id = ?", (record_id,)
            ).fetchone()
        return dict(row)

    def list(
        self,
        limit: int = 100,
        search: str | None = None,
        activity_type: str | None = None,
        document_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict]:
        conditions = []
        parameters: list = []
        if search:
            conditions.append("(query LIKE ? OR result LIKE ? OR citations LIKE ?)")
            pattern = f"%{search}%"
            parameters.extend([pattern, pattern, pattern])
        if activity_type:
            conditions.append("activity_type = ?")
            parameters.append(activity_type)
        if document_id:
            conditions.append("(',' || document_ids || ',') LIKE ?")
            parameters.append(f"%,{document_id},%")
        if date_from:
            conditions.append("created_at >= ?")
            parameters.append(date_from if "T" in date_from else f"{date_from}T00:00:00")
        if date_to:
            conditions.append("created_at <= ?")
            parameters.append(date_to if "T" in date_to else f"{date_to}T23:59:59")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_history" + where +
                " ORDER BY created_at DESC LIMIT ?",
                [*parameters, limit],
            ).fetchall()
        return [dict(row) for row in rows]
