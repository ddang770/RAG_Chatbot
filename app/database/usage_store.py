"""Persistent token usage tracking and aggregation in PostgreSQL."""

from __future__ import annotations

import logging
from typing import Any

from app import config
from app.database.postgres import get_connection

logger = logging.getLogger("rag_chatbot.usage")

_TABLE_READY = False

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS token_usage_logs (
    id BIGSERIAL PRIMARY KEY,
    operation TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_tokens INT NOT NULL DEFAULT 0,
    completion_tokens INT NOT NULL DEFAULT 0,
    total_tokens INT NOT NULL DEFAULT 0,
    estimated_cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    context_chunks_used INT NOT NULL DEFAULT 0,
    context_chunks_dropped INT NOT NULL DEFAULT 0,
    context_tokens_saved INT NOT NULL DEFAULT 0,
    cached BOOLEAN NOT NULL DEFAULT FALSE,
    session_id BIGINT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_token_usage_created_at ON token_usage_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_token_usage_operation ON token_usage_logs(operation);
"""


def _ensure_table(cur) -> None:
    global _TABLE_READY
    if not _TABLE_READY:
        cur.execute(_CREATE_TABLE_SQL)
        _TABLE_READY = True


def estimate_cost_usd(
    *,
    operation: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    if operation.startswith("embedding"):
        return round((prompt_tokens / 1_000_000.0) * config.EMBEDDING_COST_PER_1M, 8)
    input_cost = (prompt_tokens / 1_000_000.0) * config.CHAT_INPUT_COST_PER_1M
    output_cost = (completion_tokens / 1_000_000.0) * config.CHAT_OUTPUT_COST_PER_1M
    return round(input_cost + output_cost, 8)


def record_token_usage(
    *,
    operation: str,
    model: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int | None = None,
    context_chunks_used: int = 0,
    context_chunks_dropped: int = 0,
    context_tokens_saved: int = 0,
    cached: bool = False,
    session_id: int | None = None,
) -> None:
    """Persist a single token usage record. Never raises on logging failures."""
    safe_prompt = max(0, int(prompt_tokens))
    safe_completion = max(0, int(completion_tokens))
    safe_total = max(0, int(total_tokens if total_tokens is not None else safe_prompt + safe_completion))
    cost = estimate_cost_usd(
        operation=operation,
        prompt_tokens=safe_prompt,
        completion_tokens=safe_completion,
    )

    try:
        with get_connection() as conn, conn.cursor() as cur:
            _ensure_table(cur)
            cur.execute(
                """INSERT INTO token_usage_logs (
                       operation, model, prompt_tokens, completion_tokens, total_tokens,
                       estimated_cost_usd, context_chunks_used, context_chunks_dropped,
                       context_tokens_saved, cached, session_id
                   )
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    operation,
                    model,
                    safe_prompt,
                    safe_completion,
                    safe_total,
                    cost,
                    max(0, int(context_chunks_used)),
                    max(0, int(context_chunks_dropped)),
                    max(0, int(context_tokens_saved)),
                    bool(cached),
                    session_id,
                ),
            )
    except Exception as exc:
        logger.warning("Could not persist token usage log (%s)", type(exc).__name__)


def get_usage_summary(days: int = 30, recent_limit: int = 20) -> dict[str, Any]:
    """Return aggregated token usage statistics and recent logs."""
    safe_days = max(1, min(int(days), 365))
    safe_recent = max(1, min(int(recent_limit), 100))

    with get_connection() as conn, conn.cursor() as cur:
        _ensure_table(cur)

        cur.execute(
            """SELECT COUNT(*) AS total_requests,
                      COALESCE(SUM(prompt_tokens), 0) AS total_prompt_tokens,
                      COALESCE(SUM(completion_tokens), 0) AS total_completion_tokens,
                      COALESCE(SUM(total_tokens), 0) AS total_tokens,
                      COALESCE(SUM(context_tokens_saved), 0) AS total_tokens_saved,
                      COALESCE(SUM(CASE WHEN cached THEN 1 ELSE 0 END), 0) AS cache_hits,
                      COALESCE(SUM(estimated_cost_usd), 0) AS estimated_cost_usd
               FROM token_usage_logs
               WHERE created_at >= NOW() - (%s || ' days')::INTERVAL""",
            (safe_days,),
        )
        summary_row = dict(cur.fetchone())

        cur.execute(
            """SELECT operation,
                      COUNT(*) AS requests,
                      COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                      COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                      COALESCE(SUM(total_tokens), 0) AS total_tokens,
                      COALESCE(SUM(context_tokens_saved), 0) AS tokens_saved,
                      COALESCE(SUM(estimated_cost_usd), 0) AS estimated_cost_usd
               FROM token_usage_logs
               WHERE created_at >= NOW() - (%s || ' days')::INTERVAL
               GROUP BY operation
               ORDER BY total_tokens DESC""",
            (safe_days,),
        )
        by_operation = [dict(r) for r in cur.fetchall()]

        cur.execute(
            """SELECT model,
                      COUNT(*) AS requests,
                      COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                      COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                      COALESCE(SUM(total_tokens), 0) AS total_tokens,
                      COALESCE(SUM(estimated_cost_usd), 0) AS estimated_cost_usd
               FROM token_usage_logs
               WHERE created_at >= NOW() - (%s || ' days')::INTERVAL
               GROUP BY model
               ORDER BY total_tokens DESC""",
            (safe_days,),
        )
        by_model = [dict(r) for r in cur.fetchall()]

        cur.execute(
            """SELECT id, operation, model, prompt_tokens, completion_tokens, total_tokens,
                      estimated_cost_usd, context_chunks_used, context_chunks_dropped,
                      context_tokens_saved, cached, session_id, created_at
               FROM token_usage_logs
               WHERE created_at >= NOW() - (%s || ' days')::INTERVAL
               ORDER BY created_at DESC, id DESC
               LIMIT %s""",
            (safe_days, safe_recent),
        )
        recent = [dict(r) for r in cur.fetchall()]

    return {
        "days": safe_days,
        "summary": {
            "total_requests": int(summary_row["total_requests"]),
            "total_prompt_tokens": int(summary_row["total_prompt_tokens"]),
            "total_completion_tokens": int(summary_row["total_completion_tokens"]),
            "total_tokens": int(summary_row["total_tokens"]),
            "total_tokens_saved": int(summary_row["total_tokens_saved"]),
            "cache_hits": int(summary_row["cache_hits"]),
            "estimated_cost_usd": round(float(summary_row["estimated_cost_usd"]), 6),
        },
        "by_operation": by_operation,
        "by_model": by_model,
        "recent": recent,
    }


def clear_usage_logs() -> int:
    """Delete all recorded token usage logs."""
    with get_connection() as conn, conn.cursor() as cur:
        _ensure_table(cur)
        cur.execute("DELETE FROM token_usage_logs")
        return cur.rowcount
