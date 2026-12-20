"""Unit tests for context optimization, embedding cache, and Admin Token Usage API."""

from fastapi.testclient import TestClient

from app import config
from app.ingestion import embedder
from app.main import app
from app.retrieval.context_optimizer import (
    count_tokens,
    optimize_chat_history,
    optimize_context_chunks,
)
from app.routers import admin_usage


def test_context_optimizer_deduplicates_and_prunes_low_similarity_chunks():
    chunks = [
        {"id": 1, "title": "a.docx", "content": "Classic Side Part 7/3 phù hợp mặt vuông và mặt trái xoan.", "similarity": 0.88},
        {"id": 2, "title": "a.docx", "content": "Classic Side Part 7/3 phù hợp mặt vuông và mặt trái xoan.", "similarity": 0.86},
        {"id": 3, "title": "b.docx", "content": "Textured Crop hợp mặt tròn và tóc mỏng.", "similarity": 0.80},
        {"id": 4, "title": "c.docx", "content": "Nội dung ít liên quan có điểm tương đồng thấp.", "similarity": 0.45},
    ]

    kept, stats = optimize_context_chunks(chunks, max_context_tokens=1000, max_similarity_drop=0.15)

    assert [c["id"] for c in kept] == [1, 3]
    assert stats["kept_chunks"] == 2
    assert stats["dropped_chunks"] == 2
    assert stats["tokens_saved"] > 0


def test_context_optimizer_enforces_token_budget_and_keeps_top_chunk():
    long_text = " ".join(["Cẩm nang chăm sóc tóc nam chuyên sâu tại The Crown Barber House."] * 40)
    chunks = [
        {"id": 10, "title": "a.docx", "content": long_text, "similarity": 0.22},
        {"id": 11, "title": "b.docx", "content": long_text, "similarity": 0.21},
    ]

    kept, stats = optimize_context_chunks(chunks, max_context_tokens=180, max_similarity_drop=0.15)

    assert len(kept) == 1
    assert kept[0]["id"] == 10
    assert count_tokens(kept[0]["content"]) <= 185
    assert stats["tokens_saved"] > 0


def test_history_optimizer_applies_sliding_window_and_char_cap():
    history = [
        {"role": "user", "content": f"Câu hỏi số {i}: " + ("chi tiết " * 60)}
        for i in range(10)
    ]

    trimmed, saved = optimize_chat_history(history, max_messages=4, max_msg_chars=120)

    assert len(trimmed) == 4
    assert all(len(m["content"]) <= 123 for m in trimmed)
    assert "Câu hỏi số 9" in trimmed[-1]["content"]
    assert saved > 0


def test_embed_query_uses_lru_cache_on_repeated_queries(monkeypatch):
    embedder.clear_query_embedding_cache()
    calls = {"count": 0}
    recorded = []

    def fake_call(texts, *, operation="embedding_query"):
        calls["count"] += 1
        return [[0.5] * 4]

    monkeypatch.setattr(embedder, "_call_embeddings", fake_call)
    monkeypatch.setattr(embedder, "record_token_usage", lambda **kwargs: recorded.append(kwargs))
    monkeypatch.setattr(config, "QUERY_EMBEDDING_CACHE_SIZE", 16)

    vec1, hit1 = embedder.embed_query("Mặt tròn cắt kiểu gì?")
    vec2, hit2 = embedder.embed_query("  mặt   tròn cắt kiểu gì? ")

    assert hit1 is False
    assert hit2 is True
    assert vec1 == vec2
    assert calls["count"] == 1
    assert recorded[-1]["cached"] is True
    assert recorded[-1]["total_tokens"] == 0


def test_admin_usage_endpoints(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_API_KEY", "")
    monkeypatch.setattr(
        admin_usage,
        "get_usage_summary",
        lambda days=30, recent_limit=20: {
            "days": days,
            "summary": {
                "total_requests": 12,
                "total_prompt_tokens": 6400,
                "total_completion_tokens": 1800,
                "total_tokens": 8200,
                "total_tokens_saved": 3150,
                "cache_hits": 4,
                "estimated_cost_usd": 0.0021,
            },
            "by_operation": [
                {
                    "operation": "chat_session",
                    "requests": 8,
                    "prompt_tokens": 6000,
                    "completion_tokens": 1800,
                    "total_tokens": 7800,
                    "tokens_saved": 3100,
                    "estimated_cost_usd": 0.0021,
                }
            ],
            "by_model": [],
            "recent": [
                {
                    "id": 1,
                    "operation": "chat_session",
                    "model": "test-model",
                    "prompt_tokens": 750,
                    "completion_tokens": 220,
                    "total_tokens": 970,
                    "estimated_cost_usd": 0.0002,
                    "context_chunks_used": 3,
                    "context_chunks_dropped": 1,
                    "context_tokens_saved": 380,
                    "cached": False,
                    "session_id": 5,
                    "created_at": "2026-12-20T10:00:00Z",
                }
            ],
        },
    )
    monkeypatch.setattr(admin_usage, "clear_usage_logs", lambda: 12)

    client = TestClient(app)
    resp = client.get("/api/admin/usage?days=7")
    assert resp.status_code == 200
    body = resp.json()
    assert body["days"] == 7
    assert body["summary"]["total_tokens"] == 8200
    assert body["summary"]["total_tokens_saved"] == 3150
    assert body["optimization_config"]["max_context_tokens"] == config.MAX_CONTEXT_TOKENS

    reset = client.delete("/api/admin/usage")
    assert reset.status_code == 200
    assert reset.json()["records_deleted"] == 12


def test_openrouter_chat_auto_falls_back_when_primary_model_fails(monkeypatch):
    from types import SimpleNamespace
    import httpx
    from openai import APIConnectionError
    from app.chatbot import openrouter_client

    tried = []

    def fake_create(*, model, messages, max_tokens=None):
        tried.append(model)
        if model == "primary-down":
            raise APIConnectionError(request=httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions"))
        return SimpleNamespace(
            model=model,
            choices=[SimpleNamespace(message=SimpleNamespace(content="Tư vấn thành công từ model dự phòng."))],
            usage=SimpleNamespace(prompt_tokens=120, completion_tokens=30, total_tokens=150),
        )

    monkeypatch.setattr(config, "OPENROUTER_CHAT_MODEL", "primary-down")
    monkeypatch.setattr(config, "OPENROUTER_CHAT_FALLBACK_MODELS", ["backup-healthy"])
    monkeypatch.setattr(openrouter_client, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(openrouter_client, "_rate_limit", lambda: None)
    monkeypatch.setattr(openrouter_client.time, "sleep", lambda _: None)
    monkeypatch.setattr(openrouter_client._client.chat.completions, "create", fake_create)

    answer, usage, used_model = openrouter_client._chat_with_usage([{"role": "user", "content": "Hi"}])

    assert "model dự phòng" in answer
    assert used_model == "backup-healthy"
    assert usage["total_tokens"] == 150
    assert tried == ["primary-down", "primary-down", "backup-healthy"]


def test_to_plain_text_strips_source_citation_brackets():
    from app.main import to_plain_text

    raw = "Ưu tiên tăng chiều cao phần đỉnh đầu [Source 1][Source 2][Source 3]. Xem thêm [Nguồn 1, 2]!"
    cleaned = to_plain_text(raw)
    assert cleaned == "Ưu tiên tăng chiều cao phần đỉnh đầu. Xem thêm!"
