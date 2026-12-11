import logging
from contextlib import contextmanager
from typing import Iterator

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from app.config import DATABASE_URL

logger = logging.getLogger("rag_chatbot.database")


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    """Open a short-lived PostgreSQL connection with pgvector registered."""
    conn = psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=10,
    )
    try:
        # Register the pgvector type on every connection. Connections are
        # short-lived, so registration must not be assumed to persist.
        register_vector(conn)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
