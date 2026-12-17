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


def document_exists(title: str) -> bool:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM documents WHERE title = %s LIMIT 1", (title,))
        return cur.fetchone() is not None


def list_documents_admin(
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    safe_limit = max(1, min(int(limit), 200))
    safe_offset = max(0, int(offset))
    search_term = (search or "").strip()

    with get_connection() as conn, conn.cursor() as cur:
        if search_term:
            like_pattern = f"%{search_term}%"
            cur.execute(
                "SELECT COUNT(DISTINCT title) AS total FROM documents WHERE title ILIKE %s",
                (like_pattern,),
            )
            total = int(cur.fetchone()["total"])
            cur.execute(
                """SELECT title,
                          COUNT(*) AS chunk_count,
                          COALESCE(SUM(LENGTH(content)), 0) AS total_characters,
                          MAX(created_at) AS created_at
                   FROM documents
                   WHERE title ILIKE %s
                   GROUP BY title
                   ORDER BY MAX(created_at) DESC
                   LIMIT %s OFFSET %s""",
                (like_pattern, safe_limit, safe_offset),
            )
        else:
            cur.execute("SELECT COUNT(DISTINCT title) AS total FROM documents")
            total = int(cur.fetchone()["total"])
            cur.execute(
                """SELECT title,
                          COUNT(*) AS chunk_count,
                          COALESCE(SUM(LENGTH(content)), 0) AS total_characters,
                          MAX(created_at) AS created_at
                   FROM documents
                   GROUP BY title
                   ORDER BY MAX(created_at) DESC
                   LIMIT %s OFFSET %s""",
                (safe_limit, safe_offset),
            )
        return [dict(row) for row in cur.fetchall()], total


def get_document_detail(title: str) -> dict[str, Any] | None:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT title,
                      COUNT(*) AS chunk_count,
                      COALESCE(SUM(LENGTH(content)), 0) AS total_characters,
                      MAX(created_at) AS created_at
               FROM documents
               WHERE title = %s
               GROUP BY title""",
            (title,),
        )
        row = cur.fetchone()
        return dict(row) if row else None


def get_document_chunks(
    title: str,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    safe_limit = max(1, min(int(limit), 200))
    safe_offset = max(0, int(offset))

    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS total FROM documents WHERE title = %s", (title,))
        total = int(cur.fetchone()["total"])
        cur.execute(
            """SELECT id,
                      chunk_index,
                      content,
                      LENGTH(content) AS char_count,
                      created_at
               FROM documents
               WHERE title = %s
               ORDER BY chunk_index ASC
               LIMIT %s OFFSET %s""",
            (title, safe_limit, safe_offset),
        )
        return [dict(row) for row in cur.fetchall()], total


def rename_document(old_title: str, new_title: str) -> int:
    clean_new = new_title.strip()
    if not clean_new:
        raise ValueError("New document title cannot be empty")
    if old_title == clean_new:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total FROM documents WHERE title = %s", (old_title,))
            return int(cur.fetchone()["total"])

    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM documents WHERE title = %s LIMIT 1", (clean_new,))
        if cur.fetchone() is not None:
            raise FileExistsError(f"Document '{clean_new}' already exists")
        cur.execute(
            "UPDATE documents SET title = %s WHERE title = %s",
            (clean_new, old_title),
        )
        return cur.rowcount


def delete_documents_bulk(titles: list[str]) -> dict[str, Any]:
    unique_titles = list(dict.fromkeys(t.strip() for t in titles if t and t.strip()))
    if not unique_titles:
        return {
            "deleted_documents": [],
            "not_found_documents": [],
            "total_chunks_deleted": 0,
        }

    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "DELETE FROM documents WHERE title = ANY(%s) RETURNING title",
            (unique_titles,),
        )
        rows = cur.fetchall()
        deleted_set = {row["title"] for row in rows}
        deleted_docs = [t for t in unique_titles if t in deleted_set]
        not_found_docs = [t for t in unique_titles if t not in deleted_set]
        return {
            "deleted_documents": deleted_docs,
            "not_found_documents": not_found_docs,
            "total_chunks_deleted": len(rows),
        }


def get_documents_stats() -> dict[str, Any]:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT COUNT(DISTINCT title) AS total_documents,
                      COUNT(*) AS total_chunks,
                      COALESCE(SUM(LENGTH(content)), 0) AS total_characters,
                      MAX(created_at) AS latest_upload_at
               FROM documents"""
        )
        row = cur.fetchone()
        return {
            "total_documents": int(row["total_documents"]),
            "total_chunks": int(row["total_chunks"]),
            "total_characters": int(row["total_characters"]),
            "latest_upload_at": row["latest_upload_at"],
        }
