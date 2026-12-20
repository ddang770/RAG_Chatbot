"""Context and conversation-history optimization to reduce LLM token usage."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

import tiktoken

from app import config


@lru_cache(maxsize=1)
def _encoder():
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Count approximate tokens using tiktoken cl100k_base."""
    if not text:
        return 0
    return len(_encoder().encode(text))


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _word_set(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def _is_near_duplicate(candidate: str, kept_sets: list[set[str]], threshold: float = 0.82) -> bool:
    cand_words = _word_set(candidate)
    if not cand_words:
        return True
    for existing in kept_sets:
        if not existing:
            continue
        inter = len(cand_words & existing)
        union = len(cand_words | existing)
        if union > 0 and (inter / union) >= threshold:
            return True
    return False


def _trim_to_token_budget(text: str, max_tokens: int) -> str:
    """Truncate text cleanly to fit within max_tokens, preferring sentence boundaries."""
    if max_tokens <= 0:
        return ""
    enc = _encoder()
    tokens = enc.encode(text)
    if len(tokens) <= max_tokens:
        return text
    truncated = enc.decode(tokens[:max_tokens])
    last_end = max(truncated.rfind("."), truncated.rfind("!"), truncated.rfind("?"))
    if last_end > len(truncated) * 0.55:
        return truncated[: last_end + 1].strip()
    return truncated.rstrip(" ,;:-") + "..."


def optimize_context_chunks(
    chunks: list[dict[str, Any]],
    *,
    max_context_tokens: int | None = None,
    max_similarity_drop: float | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """
    Deduplicate, relevance-prune, and budget-pack retrieved document chunks.

    Guarantees that if ``chunks`` is non-empty, at least the highest-ranked
    chunk is preserved (trimmed if needed to fit the token budget).
    """
    if not chunks:
        return [], {
            "original_chunks": 0,
            "kept_chunks": 0,
            "dropped_chunks": 0,
            "original_tokens": 0,
            "optimized_tokens": 0,
            "tokens_saved": 0,
        }

    token_budget = max(
        150,
        int(max_context_tokens if max_context_tokens is not None else config.MAX_CONTEXT_TOKENS),
    )
    sim_drop = float(
        max_similarity_drop
        if max_similarity_drop is not None
        else config.CONTEXT_MAX_SIMILARITY_DROP
    )

    original_tokens = sum(count_tokens(str(c.get("content", ""))) for c in chunks)
    best_similarity = max(float(c.get("similarity", 0.0)) for c in chunks)

    optimized: list[dict[str, Any]] = []
    kept_word_sets: list[set[str]] = []
    used_tokens = 0

    for idx, chunk in enumerate(chunks):
        raw_content = _normalize_whitespace(str(chunk.get("content", "")))
        if not raw_content:
            continue

        sim = float(chunk.get("similarity", 0.0))

        # Always keep the top chunk (#0); prune weaker tail chunks that drop sharply.
        if idx > 0 and sim_drop > 0 and (best_similarity - sim) > sim_drop:
            continue

        # Drop near-duplicate chunks to avoid paying twice for overlapping text.
        if idx > 0 and _is_near_duplicate(raw_content, kept_word_sets):
            continue

        chunk_tokens = count_tokens(raw_content)
        remaining = token_budget - used_tokens

        if chunk_tokens <= remaining:
            optimized.append({**chunk, "content": raw_content})
            kept_word_sets.append(_word_set(raw_content))
            used_tokens += chunk_tokens
        elif idx == 0 or remaining >= 90:
            trimmed = _trim_to_token_budget(raw_content, remaining)
            if trimmed:
                optimized.append({**chunk, "content": trimmed})
                kept_word_sets.append(_word_set(trimmed))
                used_tokens += count_tokens(trimmed)
            break
        else:
            break

    tokens_saved = max(0, original_tokens - used_tokens)
    return optimized, {
        "original_chunks": len(chunks),
        "kept_chunks": len(optimized),
        "dropped_chunks": max(0, len(chunks) - len(optimized)),
        "original_tokens": original_tokens,
        "optimized_tokens": used_tokens,
        "tokens_saved": tokens_saved,
    }


def optimize_chat_history(
    chat_history: list[dict[str, str]] | None,
    *,
    max_messages: int | None = None,
    max_msg_chars: int | None = None,
) -> tuple[list[dict[str, str]], int]:
    """
    Keep only the most recent conversation turns and cap per-message length.

    Returns ``(trimmed_messages, tokens_saved)``.
    """
    if not chat_history:
        return [], 0

    valid = [
        {"role": m["role"], "content": _normalize_whitespace(m["content"])}
        for m in chat_history
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]
    if not valid:
        return [], 0

    original_tokens = sum(count_tokens(m["content"]) for m in valid)
    limit = max(0, int(max_messages if max_messages is not None else config.MAX_HISTORY_MESSAGES))
    char_cap = max(80, int(max_msg_chars if max_msg_chars is not None else config.MAX_HISTORY_MSG_CHARS))

    recent = valid[-limit:] if limit > 0 else []
    trimmed: list[dict[str, str]] = []
    for msg in recent:
        content = msg["content"]
        if len(content) > char_cap:
            content = content[:char_cap].rstrip(" ,;:-") + "..."
        trimmed.append({"role": msg["role"], "content": content})

    final_tokens = sum(count_tokens(m["content"]) for m in trimmed)
    return trimmed, max(0, original_tokens - final_tokens)
