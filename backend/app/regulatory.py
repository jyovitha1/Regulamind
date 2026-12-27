import re
import sqlite3
import uuid
from pathlib import Path
from difflib import SequenceMatcher


REQUIREMENT_PATTERN = re.compile(r"\b(must|shall|should|may)\b", re.I)


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text)
    return [item.strip() for item in re.split(r"(?<=[.!?])\s+", text) if item.strip()]


def extract_requirements(chunks: list[dict]) -> list[dict]:
    requirements = []
    for chunk in chunks:
        for sentence in split_sentences(chunk["text"]):
            match = REQUIREMENT_PATTERN.search(sentence)
            if not match:
                continue
            requirements.append({
                "id": str(uuid.uuid4()),
                "document_id": chunk["document_id"],
                "section": chunk.get("section_title") or "Unsectioned",
                "page_number": chunk.get("page_number"),
                "chunk_id": chunk["id"],
                "sentence": sentence,
                "modal_verb": match.group(1).lower(),
            })
    return requirements


def compare_requirements(base: list[dict], candidate: list[dict]) -> list[dict]:
    base_by_text = {item["sentence"]: item for item in base}
    candidate_by_text = {item["sentence"]: item for item in candidate}
    findings = []

    for sentence, current in base_by_text.items():
        if sentence in candidate_by_text:
            continue
        closest = max(
            candidate_by_text,
            key=lambda text: SequenceMatcher(None, sentence.lower(), text.lower()).ratio(),
            default=None,
        )
        if closest and SequenceMatcher(None, sentence.lower(), closest.lower()).ratio() >= 0.72:
            findings.append({
                "id": str(uuid.uuid4()),
                "status": "changed",
                "base_requirement": current,
                "candidate_requirement": candidate_by_text[closest],
                "base_text": sentence,
                "candidate_text": closest,
            })
        else:
            findings.append({
                "id": str(uuid.uuid4()),
                "status": "removed",
                "base_requirement": current,
                "candidate_requirement": None,
                "base_text": sentence,
                "candidate_text": None,
            })

    for sentence, current in candidate_by_text.items():
        if sentence in base_by_text:
            continue
        closest = max(
            base_by_text,
            key=lambda text: SequenceMatcher(None, sentence.lower(), text.lower()).ratio(),
            default=None,
        )
        if closest and SequenceMatcher(None, sentence.lower(), closest.lower()).ratio() >= 0.72:
            continue
        findings.append({
            "id": str(uuid.uuid4()),
            "status": "added",
            "base_requirement": None,
            "candidate_requirement": current,
            "base_text": None,
            "candidate_text": sentence,
        })
    return findings


SCHEMA = """
CREATE TABLE IF NOT EXISTS regulatory_requirements (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    section TEXT NOT NULL,
    page_number INTEGER,
    chunk_id TEXT NOT NULL,
    sentence TEXT NOT NULL,
    modal_verb TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requirement_reviews (
    id TEXT PRIMARY KEY,
    finding_id TEXT NOT NULL,
    document_ids TEXT NOT NULL,
    decision TEXT NOT NULL,
    reviewer TEXT,
    rationale TEXT,
    created_at TEXT NOT NULL
);
"""


class RegulatoryRepository:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        with sqlite3.connect(self.database_path) as connection:
            connection.executescript(SCHEMA)

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def replace_requirements(self, document_id: str, requirements: list[dict]):
        with self._connect() as connection:
            connection.execute("DELETE FROM regulatory_requirements WHERE document_id = ?", (document_id,))
            connection.executemany(
                """
                INSERT INTO regulatory_requirements
                (id, document_id, section, page_number, chunk_id, sentence, modal_verb)
                VALUES (:id, :document_id, :section, :page_number, :chunk_id, :sentence, :modal_verb)
                """,
                requirements,
            )

    def list_requirements(self, document_id: str):
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM regulatory_requirements WHERE document_id = ? ORDER BY rowid",
                (document_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def add_review(self, finding_id: str, document_ids: list[str], decision: str,
                   reviewer: str | None, rationale: str | None, created_at: str):
        review_id = str(uuid.uuid4())
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO requirement_reviews
                (id, finding_id, document_ids, decision, reviewer, rationale, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (review_id, finding_id, ",".join(document_ids), decision, reviewer, rationale, created_at),
            )
        return review_id
