from typing import Any
from psycopg.types.json import Jsonb

from app.database.postgres import get_connection


def create_session(title: str = "New Chat") -> dict[str, Any]:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO chat_sessions (title) VALUES (%s) RETURNING *", (title,))
        return dict(cur.fetchone())


def list_sessions(limit: int = 50) -> list[dict[str, Any]]:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, title, created_at, updated_at FROM chat_sessions ORDER BY updated_at DESC LIMIT %s", (limit,))
        return [dict(r) for r in cur.fetchall()]


def get_session(session_id: int) -> dict[str, Any] | None:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM chat_sessions WHERE id = %s", (session_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def update_session_title(session_id: int, title: str) -> dict[str, Any] | None:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE chat_sessions SET title = %s, updated_at = NOW() WHERE id = %s RETURNING *", (title, session_id))
        row = cur.fetchone()
        return dict(row) if row else None


def delete_session(session_id: int) -> bool:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM chat_sessions WHERE id = %s", (session_id,))
        return cur.rowcount > 0


def add_message(session_id: int, role: str, content: str,
                sources: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO chat_messages (session_id, role, content, sources)
               VALUES (%s, %s, %s, %s) RETURNING id, role, content, sources, created_at""",
            (session_id, role, content, Jsonb(sources) if sources is not None else None),
        )
        row = dict(cur.fetchone())
        if row.get("created_at") is not None:
            row["created_at"] = row["created_at"].isoformat()
        return row


def get_messages(session_id: int) -> list[dict[str, Any]]:
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id, role, content, sources, created_at
                       FROM chat_messages WHERE session_id = %s ORDER BY created_at, id""", (session_id,))
        return [dict(r) for r in cur.fetchall()]
