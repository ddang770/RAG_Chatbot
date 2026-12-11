import logging
import time
from collections import deque

import httpx

from app.config import (OPENROUTER_API_KEY, OPENROUTER_BASE_URL,
                        OPENROUTER_EMBEDDING_MODEL, OPENROUTER_TIMEOUT,
                        OPENROUTER_MAX_RETRIES, EMBEDDING_DIMENSION)

logger = logging.getLogger("rag_chatbot.embedder")
_embedding_times: deque[float] = deque(maxlen=25)
_min_interval = 60.0 / 25


def _rate_limit() -> None:
    now = time.monotonic()
    if _embedding_times:
        delay = _min_interval - (now - _embedding_times[-1])
        if delay > 0:
            time.sleep(delay)
    if len(_embedding_times) == _embedding_times.maxlen:
        delay = 60.0 - (time.monotonic() - _embedding_times[0])
        if delay > 0:
            time.sleep(delay)
    _embedding_times.append(time.monotonic())


def _call_embeddings(texts: list[str]) -> list[list[float]]:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")
    payload = {"model": OPENROUTER_EMBEDDING_MODEL,
               "input": texts if len(texts) > 1 else texts[0]}
    timeout = httpx.Timeout(OPENROUTER_TIMEOUT, connect=15.0)
    for attempt in range(OPENROUTER_MAX_RETRIES + 1):
        try:
            _rate_limit()
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    f"{OPENROUTER_BASE_URL.rstrip('/')}/embeddings",
                    headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}",
                             "Content-Type": "application/json"},
                    json=payload,
                )
            if response.status_code in (408, 429) or response.status_code >= 500:
                response.raise_for_status()
            response.raise_for_status()
            data = response.json()
            items = sorted(data.get("data", []), key=lambda item: item["index"])
            vectors = [item["embedding"] for item in items]
            if len(vectors) != len(texts):
                raise RuntimeError("OpenRouter embedding response count mismatch")
            for vector in vectors:
                if len(vector) != EMBEDDING_DIMENSION:
                    raise RuntimeError(
                        f"Embedding dimension mismatch: configured {EMBEDDING_DIMENSION}, received {len(vector)}"
                    )
            return vectors
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            retryable = status is None or status in (408, 429) or status >= 500
            if not retryable or attempt >= OPENROUTER_MAX_RETRIES:
                logger.error("OpenRouter embedding request failed (%s, status=%s)", type(exc).__name__, status)
                raise RuntimeError("OpenRouter embedding service is temporarily unavailable") from exc
            wait = min(2 ** attempt, 8)
            logger.warning("Embedding request temporary failure (%s); retry %d/%d in %ds",
                           type(exc).__name__, attempt + 1, OPENROUTER_MAX_RETRIES, wait)
            time.sleep(wait)
    raise RuntimeError("OpenRouter embedding request failed")


_MAX_BATCH_SIZE = 96


def embed_text(text: str) -> list[float]:
    return _call_embeddings([text])[0]


def embed_batch(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    result: list[list[float]] = []
    for start in range(0, len(texts), _MAX_BATCH_SIZE):
        result.extend(_call_embeddings(texts[start:start + _MAX_BATCH_SIZE]))
    return result
