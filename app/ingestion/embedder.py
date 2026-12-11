import logging
import time
import random
from collections import deque

import httpx

from app.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_EMBEDDING_MODEL,
)

logger = logging.getLogger("rag_chatbot.embedder")

_HTTP_TIMEOUT = 90.0
_MAX_RETRIES = 3

# ── Rate limiting (free-tier friendly) ─────────────────────
# Stay polite — ~30 RPM is safe for free models.
_embedding_times: deque[float] = deque(maxlen=25)
_MIN_INTERVAL = 60.0 / 25  # ~2.4 seconds between calls


def _rate_limit():
    """Throttle requests to avoid rate limits on free-tier models."""
    now = time.monotonic()

    if _embedding_times:
        elapsed = now - _embedding_times[-1]
        if elapsed < _MIN_INTERVAL:
            time.sleep(_MIN_INTERVAL - elapsed)
            now = time.monotonic()

    if len(_embedding_times) >= _embedding_times.maxlen:
        earliest = _embedding_times[0]
        if now - earliest < 60:
            time.sleep(60.0 - (now - earliest))

    _embedding_times.append(time.monotonic())


def _call_embeddings(texts: list[str]) -> list[list[float]]:
    """Call OpenRouter embeddings with bounded retries for transient failures."""
    payload = {
        "model": OPENROUTER_EMBEDDING_MODEL,
        "input": texts if len(texts) > 1 else texts[0],
    }

    for attempt in range(_MAX_RETRIES + 1):
        _rate_limit()
        try:
            with httpx.Client(timeout=httpx.Timeout(_HTTP_TIMEOUT, connect=20.0)) as client:
                resp = client.post(
                    f"{OPENROUTER_BASE_URL.rstrip('/')}/embeddings",
                    headers={
                        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            if resp.status_code in (408, 429) or resp.status_code >= 500:
                resp.raise_for_status()
            resp.raise_for_status()
            data = resp.json()
            break
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
            if attempt >= _MAX_RETRIES:
                logger.warning("Embedding API connection failed after %d attempts", _MAX_RETRIES + 1)
                raise RuntimeError(
                    "Embedding service is temporarily unreachable. Please try again shortly."
                ) from None
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if (status not in (408, 429) and status < 500) or attempt >= _MAX_RETRIES:
                logger.warning("Embedding API returned HTTP %s", status)
                raise RuntimeError(
                    f"Embedding service returned HTTP {status}. Please try again later."
                ) from None

        if attempt < _MAX_RETRIES:
            time.sleep(min(2 ** attempt + random.random(), 8.0))
    else:
        raise RuntimeError("Embedding service is temporarily unavailable.")

    if not isinstance(data, dict) or "data" not in data:
        logger.warning("Embedding API returned an unexpected response structure")
        raise RuntimeError("Embedding service returned an unexpected response.")

    sorted_items = sorted(data["data"], key=lambda x: x["index"])
    return [item["embedding"] for item in sorted_items]


# ── Public API ───────────────────────────────────────────

_MAX_BATCH_SIZE = 96  # OpenRouter free embedding limit


def embed_text(text: str) -> list[float]:
    """
    Generate an embedding vector for a single text string.

    Uses OpenRouter with a free embedding model (nemotron-3-embed-1b).

    Args:
        text: The text to embed.

    Returns:
        A list of floats (2048-dimensional vector).
    """
    return _call_embeddings([text])[0]


def embed_batch(texts: list[str]) -> list[list[float]]:
    """
    Generate embedding vectors for a batch of texts.

    Automatically splits large batches to respect the OpenRouter
    free-model limit of 96 inputs per request.

    Args:
        texts: List of text strings to embed.

    Returns:
        List of embedding vectors (each 2048-dim).
    """
    if len(texts) <= _MAX_BATCH_SIZE:
        return _call_embeddings(texts)

    # Split into sub-batches and merge results
    logger.info("Large batch of %d texts — splitting into sub-batches of %d", len(texts), _MAX_BATCH_SIZE)
    all_embeddings: list[list[float]] = []
    for start in range(0, len(texts), _MAX_BATCH_SIZE):
        sub = texts[start:start + _MAX_BATCH_SIZE]
        all_embeddings.extend(_call_embeddings(sub))
    return all_embeddings
