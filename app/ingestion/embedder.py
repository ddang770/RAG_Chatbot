import logging
import threading
import time
from collections import OrderedDict, deque

import httpx

from app import config
from app.config import (
    EMBEDDING_DIMENSION,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_EMBEDDING_MODEL,
    OPENROUTER_MAX_RETRIES,
    OPENROUTER_TIMEOUT,
)
from app.database.usage_store import record_token_usage
from app.retrieval.context_optimizer import count_tokens

logger = logging.getLogger("rag_chatbot.embedder")
_embedding_times: deque[float] = deque(maxlen=25)
_min_interval = 60.0 / 25
_query_cache: OrderedDict[str, list[float]] = OrderedDict()

_local_model = None
_local_model_name: str | None = None
_local_lock = threading.Lock()


def active_embedding_model_name() -> str:
    if config.EMBEDDING_PROVIDER == "local":
        return f"local/{config.LOCAL_EMBEDDING_MODEL}"
    return config.OPENROUTER_EMBEDDING_MODEL


def _get_local_embedder():
    global _local_model, _local_model_name
    target = config.LOCAL_EMBEDDING_MODEL
    if _local_model is not None and _local_model_name == target:
        return _local_model
    with _local_lock:
        if _local_model is not None and _local_model_name == target:
            return _local_model
        from fastembed import TextEmbedding

        logger.info("Loading local ONNX embedding model: %s", target)
        _local_model = TextEmbedding(model_name=target)
        _local_model_name = target
        return _local_model


def _format_local_inputs(texts: list[str], *, operation: str) -> list[str]:
    """Apply asymmetric E5 prefixes ('query: ' / 'passage: ') when using E5 models."""
    if "e5" not in config.LOCAL_EMBEDDING_MODEL.lower():
        return texts
    prefix = "query: " if operation == "embedding_query" else "passage: "
    return [t if t.startswith(("query: ", "passage: ")) else f"{prefix}{t}" for t in texts]


def _embed_local(texts: list[str], *, operation: str = "embedding_document") -> list[list[float]]:
    model = _get_local_embedder()
    prepared = _format_local_inputs(texts, operation=operation)
    vectors = [vec.tolist() for vec in model.embed(prepared)]
    if len(vectors) != len(texts):
        raise RuntimeError("Local embedding count mismatch")
    expected_dim = config.EMBEDDING_DIMENSION
    for vector in vectors:
        if len(vector) != expected_dim:
            raise RuntimeError(
                f"Embedding dimension mismatch: configured {expected_dim}, received {len(vector)}"
            )

    saved_api_tokens = sum(count_tokens(t) for t in texts)
    record_token_usage(
        operation=operation,
        model=active_embedding_model_name(),
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        context_tokens_saved=saved_api_tokens,
        cached=False,
    )
    return vectors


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


def _call_openrouter_embeddings(
    texts: list[str], *, operation: str = "embedding_document"
) -> list[list[float]]:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")
    payload = {
        "model": OPENROUTER_EMBEDDING_MODEL,
        "input": texts if len(texts) > 1 else texts[0],
    }
    timeout = httpx.Timeout(OPENROUTER_TIMEOUT, connect=15.0)
    for attempt in range(OPENROUTER_MAX_RETRIES + 1):
        try:
            _rate_limit()
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    f"{OPENROUTER_BASE_URL.rstrip('/')}/embeddings",
                    headers={
                        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                    },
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

            usage_data = data.get("usage") or {}
            prompt_tokens = usage_data.get("prompt_tokens")
            total_tokens = usage_data.get("total_tokens")
            if prompt_tokens is None:
                prompt_tokens = sum(count_tokens(t) for t in texts)
            if total_tokens is None:
                total_tokens = prompt_tokens

            record_token_usage(
                operation=operation,
                model=OPENROUTER_EMBEDDING_MODEL,
                prompt_tokens=int(prompt_tokens),
                completion_tokens=0,
                total_tokens=int(total_tokens),
                cached=False,
            )
            return vectors
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            resp = getattr(exc, "response", None)
            status = getattr(resp, "status_code", None)
            body_preview = ""
            if resp is not None:
                try:
                    body_preview = resp.text[:400].strip()
                except Exception:
                    body_preview = ""
            retryable = status is None or status in (408, 429) or status >= 500
            if not retryable or attempt >= OPENROUTER_MAX_RETRIES:
                logger.error(
                    "OpenRouter embedding request failed (%s, status=%s, model=%s): %s",
                    type(exc).__name__,
                    status,
                    OPENROUTER_EMBEDDING_MODEL,
                    body_preview or "no response body",
                )
                raise RuntimeError(
                    f"OpenRouter embedding error (HTTP {status or 'network'}): "
                    f"{body_preview or 'service temporarily unavailable'}"
                ) from exc
            wait = min(2 ** attempt, 8)
            logger.warning(
                "Embedding request temporary failure (%s, status=%s); retry %d/%d in %ds",
                type(exc).__name__,
                status,
                attempt + 1,
                OPENROUTER_MAX_RETRIES,
                wait,
            )
            time.sleep(wait)
    raise RuntimeError("OpenRouter embedding request failed")


def _call_embeddings(texts: list[str], *, operation: str = "embedding_document") -> list[list[float]]:
    if config.EMBEDDING_PROVIDER == "local":
        return _embed_local(texts, operation=operation)
    return _call_openrouter_embeddings(texts, operation=operation)


_MAX_BATCH_SIZE = 96


def clear_query_embedding_cache() -> None:
    _query_cache.clear()


def embed_query(text: str) -> tuple[list[float], bool]:
    """
    Embed a search query with an in-memory LRU cache to avoid redundant
    embedding calls for repeated queries. Returns ``(vector, cache_hit)``.
    """
    cache_key = " ".join((text or "").lower().split())
    max_size = max(0, int(config.QUERY_EMBEDDING_CACHE_SIZE))

    if max_size > 0 and cache_key in _query_cache:
        _query_cache.move_to_end(cache_key)
        saved_tokens = count_tokens(text)
        record_token_usage(
            operation="embedding_query",
            model=active_embedding_model_name(),
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            context_tokens_saved=saved_tokens,
            cached=True,
        )
        return _query_cache[cache_key], True

    vector = _call_embeddings([text], operation="embedding_query")[0]
    if max_size > 0:
        _query_cache[cache_key] = vector
        while len(_query_cache) > max_size:
            _query_cache.popitem(last=False)
    return vector, False


def embed_text(text: str) -> list[float]:
    return _call_embeddings([text], operation="embedding_query")[0]


def embed_batch(texts: list[str], *, operation: str = "embedding_document") -> list[list[float]]:
    if not texts:
        return []
    result: list[list[float]] = []
    for start in range(0, len(texts), _MAX_BATCH_SIZE):
        result.extend(_call_embeddings(texts[start : start + _MAX_BATCH_SIZE], operation=operation))
    return result
