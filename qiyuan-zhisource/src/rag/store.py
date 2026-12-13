"""SQLite 持久化：文档、chunk 与统计信息。

选 SQLite 而不是向量数据库，是为了让 Demo 零外部服务、可单文件备份；
检索索引在进程内构建，重启后从 SQLite 重建，规模 < 1 万 chunk 时足够快。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.rag.chunker import Chunk

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_sha ON documents(sha256);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    idx INTEGER NOT NULL,
    section TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    char_start INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
"""


@dataclass(frozen=True)
class DocumentInfo:
    id: str
    title: str
    source: str
    sha256: str
    created_at: str
    chunk_count: int = 0


class Store:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ---- 文档 -----------------------------------------------------
    def upsert_document(
        self,
        *,
        doc_id: str,
        title: str,
        source: str,
        sha256: str,
        chunks: Sequence[Chunk],
    ) -> None:
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._conn() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            conn.execute(
                "INSERT INTO documents (id, title, source, sha256, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (doc_id, title, source, sha256, created_at),
            )
            conn.executemany(
                "INSERT INTO chunks (id, doc_id, idx, section, text, char_start) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        chunk.id,
                        chunk.doc_id,
                        chunk.index,
                        chunk.section,
                        chunk.text,
                        chunk.char_start,
                    )
                    for chunk in chunks
                ],
            )

    def get_by_sha(self, sha256: str) -> DocumentInfo | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id, title, source, sha256, created_at "
                "FROM documents WHERE sha256 = ? LIMIT 1",
                (sha256,),
            ).fetchone()
        if row is None:
            return None
        return DocumentInfo(
            id=row["id"],
            title=row["title"],
            source=row["source"],
            sha256=row["sha256"],
            created_at=row["created_at"],
        )

    def list_documents(self) -> list[DocumentInfo]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT d.id, d.title, d.source, d.sha256, d.created_at, "
                "COUNT(c.id) AS chunk_count "
                "FROM documents d LEFT JOIN chunks c ON c.doc_id = d.id "
                "GROUP BY d.id ORDER BY d.created_at DESC, d.id"
            ).fetchall()
        return [
            DocumentInfo(
                id=row["id"],
                title=row["title"],
                source=row["source"],
                sha256=row["sha256"],
                created_at=row["created_at"],
                chunk_count=row["chunk_count"],
            )
            for row in rows
        ]

    def delete_document(self, doc_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    def clear(self) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM documents")

    # ---- 检索数据 -------------------------------------------------
    def load_chunks(self) -> list[Chunk]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT c.id, c.doc_id, d.title, d.source, c.idx, c.section, "
                "c.text, c.char_start "
                "FROM chunks c JOIN documents d ON d.id = c.doc_id "
                "ORDER BY c.doc_id, c.idx"
            ).fetchall()
        return [
            Chunk(
                id=row["id"],
                doc_id=row["doc_id"],
                title=row["title"],
                source=row["source"],
                index=row["idx"],
                section=row["section"],
                text=row["text"],
                char_start=row["char_start"],
            )
            for row in rows
        ]

    def stats(self) -> dict[str, int]:
        with self._conn() as conn:
            documents = conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"]
            chunks = conn.execute("SELECT COUNT(*) AS n FROM chunks").fetchone()["n"]
        return {"documents": documents, "chunks": chunks}
