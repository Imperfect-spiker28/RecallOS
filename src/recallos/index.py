"""SQLite index and BM25-weighted TF-IDF search with source citations."""

from __future__ import annotations

import math
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from .ingest import chunk_lines, collect_files, sha256_text

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]{2,}")
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "all", "any", "use", "using",
}


@dataclass
class SearchHit:
    score: float
    source: str
    start_line: int
    end_line: int
    citation: str
    snippet: str


def tokenize(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text) if t.lower() not in _STOPWORDS]


class RecallIndex:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE NOT NULL,
                    sha256 TEXT NOT NULL,
                    indexed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doc_id INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    start_line INTEGER NOT NULL,
                    end_line INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    token_count INTEGER NOT NULL,
                    FOREIGN KEY (doc_id) REFERENCES documents(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS terms (
                    term TEXT NOT NULL,
                    chunk_id INTEGER NOT NULL,
                    tf INTEGER NOT NULL,
                    PRIMARY KEY (term, chunk_id),
                    FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_terms_term ON terms(term);
                """
            )
            conn.execute("PRAGMA foreign_keys = ON")
            conn.commit()

    def ingest_path(self, target: str | Path, max_lines: int = 24, overlap: int = 4) -> Dict[str, int]:
        files = collect_files(target)
        indexed = 0
        skipped = 0
        chunks_written = 0
        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            for file_path in files:
                resolved = str(file_path.resolve())
                content = file_path.read_text(encoding="utf-8", errors="replace")
                digest = sha256_text(content)

                existing = conn.execute(
                    "SELECT id, sha256 FROM documents WHERE path = ?", (resolved,)
                ).fetchone()
                if existing and existing["sha256"] == digest:
                    skipped += 1
                    continue

                if existing:
                    conn.execute("DELETE FROM documents WHERE id = ?", (existing["id"],))

                cur = conn.execute(
                    "INSERT INTO documents (path, sha256, indexed_at) VALUES (?, ?, ?)",
                    (resolved, digest, now),
                )
                doc_id = int(cur.lastrowid)

                for chunk in chunk_lines(content, max_lines=max_lines, overlap=overlap):
                    tokens = tokenize(chunk.text)
                    c_cur = conn.execute(
                        """
                        INSERT INTO chunks (doc_id, chunk_index, start_line, end_line, text, token_count)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (doc_id, chunk.chunk_index, chunk.start_line, chunk.end_line, chunk.text, len(tokens)),
                    )
                    chunk_id = int(c_cur.lastrowid)
                    tf_map: Dict[str, int] = {}
                    for tok in tokens:
                        tf_map[tok] = tf_map.get(tok, 0) + 1
                    conn.executemany(
                        "INSERT INTO terms (term, chunk_id, tf) VALUES (?, ?, ?)",
                        [(term, chunk_id, tf) for term, tf in tf_map.items()],
                    )
                    chunks_written += 1

                indexed += 1
            conn.commit()

        return {"files_indexed": indexed, "files_skipped": skipped, "chunks_written": chunks_written}

    def query(self, question: str, top_k: int = 5) -> List[SearchHit]:
        q_tokens = tokenize(question)
        if not q_tokens:
            return []

        with self._connect() as conn:
            total_chunks_row = conn.execute("SELECT COUNT(*) AS n, AVG(token_count) AS avg_len FROM chunks").fetchone()
            total_chunks = int(total_chunks_row["n"] or 0)
            if total_chunks == 0:
                return []
            avg_len = float(total_chunks_row["avg_len"] or 1.0)

            scores: Dict[int, float] = {}
            k1 = 1.5
            b = 0.75

            for term in set(q_tokens):
                postings = conn.execute(
                    """
                    SELECT t.chunk_id, t.tf, c.token_count
                    FROM terms t
                    JOIN chunks c ON c.id = t.chunk_id
                    WHERE t.term = ?
                    """,
                    (term,),
                ).fetchall()
                df = len(postings)
                if df == 0:
                    continue
                idf = math.log(1.0 + (total_chunks - df + 0.5) / (df + 0.5))
                for row in postings:
                    cid = int(row["chunk_id"])
                    tf = float(row["tf"])
                    dl = float(row["token_count"] or 1.0)
                    denom = tf + k1 * (1.0 - b + b * (dl / max(avg_len, 1.0)))
                    bm25 = idf * ((tf * (k1 + 1.0)) / max(denom, 1e-6))
                    scores[cid] = scores.get(cid, 0.0) + bm25

            if not scores:
                return []

            ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:top_k]
            hits: List[SearchHit] = []
            for cid, score in ranked:
                row = conn.execute(
                    """
                    SELECT c.start_line, c.end_line, c.text, d.path
                    FROM chunks c
                    JOIN documents d ON d.id = c.doc_id
                    WHERE c.id = ?
                    """,
                    (cid,),
                ).fetchone()
                if row:
                    citation = f"{row['path']}:{row['start_line']}-{row['end_line']}"
                    hits.append(
                        SearchHit(
                            score=round(score, 4),
                            source=row["path"],
                            start_line=int(row["start_line"]),
                            end_line=int(row["end_line"]),
                            citation=citation,
                            snippet=row["text"],
                        )
                    )
            return hits

    def stats(self) -> Dict[str, int]:
        with self._connect() as conn:
            docs = int(conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
            chunks = int(conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])
            terms = int(conn.execute("SELECT COUNT(DISTINCT term) FROM terms").fetchone()[0])
        return {"documents": docs, "chunks": chunks, "unique_terms": terms}
