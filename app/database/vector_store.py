from math import isfinite
from typing import Any, Sequence

from pgvector import Vector

from app.config import EMBEDDING_DIMENSION
from app.database.postgres import get_connection


def _to_vector(values: Sequence[float], *, label: str) -> Vector:
    """Validate and adapt a Python embedding to pgvector's VECTOR type."""
    if len(values) != EMBEDDING_DIMENSION:
        raise ValueError(
            f"{label} dimension mismatch: expected {EMBEDDING_DIMENSION}, got {len(values)}"
        )
    try:
        normalized = [float(value) for value in values]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must contain only numeric values") from exc
    if not all(isfinite(value) for value in normalized):
        raise ValueError(f"{label} must contain only finite values")
    return Vector(normalized)


def store_chunks(chunks: list[str], embeddings: list[list[float]], title: str) -> int:
    if len(chunks) != len(embeddings):
        raise ValueError("Chunks and embeddings must have the same length")
    if not chunks:
        return 0
    if not title or not title.strip():
        raise ValueError("Document title cannot be empty")

    rows = []
    for index, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        if not isinstance(chunk, str) or not chunk.strip():
            raise ValueError(f"Chunk at index {index} cannot be empty")
        rows.append((title, index, chunk, _to_vector(embedding, label=f"Embedding at index {index}")))

    with get_connection() as conn, conn.cursor() as cur:
        # Re-uploading a document with the same filename replaces its old
        # chunks atomically; a failed insert rolls the deletion back.
        cur.execute("DELETE FROM documents WHERE title = %s", (title,))
        cur.executemany(
            """INSERT INTO documents (title, chunk_index, content, embedding)
               VALUES (%s, %s, %s, %s)""",
            rows,
        )
    return len(rows)


def search_similar(
    query_embedding: list[float],
    top_k: int = 5,
    filter_titles: list[str] | None = None,
) -> list[dict[str, Any]]:
    query_vector = _to_vector(query_embedding, label="Query embedding")
    limit = max(1, min(int(top_k), 50))

    with get_connection() as conn, conn.cursor() as cur:
        sql = """SELECT id, title, content, chunk_index,
                        1 - (embedding <=> %s) AS similarity
                 FROM documents WHERE embedding IS NOT NULL"""
        params: list[Any] = [query_vector]
        if filter_titles:
            sql += " AND title = ANY(%s)"
            params.append(filter_titles)
        sql += " ORDER BY embedding <=> %s LIMIT %s"
        # Both placeholders must receive pgvector.Vector, not a Python list
        # (which Psycopg adapts as double precision[]).
        params.extend([query_vector, limit])
        cur.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]


def list_documents() -> list[dict[str, Any]]:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT title, COUNT(*) AS chunk_count,
                      MAX(created_at) AS created_at
               FROM documents GROUP BY title ORDER BY MAX(created_at) DESC"""
        )
        return [dict(row) for row in cur.fetchall()]


def delete_document(title: str) -> int:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM documents WHERE title = %s", (title,))
        return cur.rowcount
