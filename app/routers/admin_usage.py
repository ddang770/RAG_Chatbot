from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app import config
from app.database.usage_store import clear_usage_logs, get_usage_summary
from app.routers.admin_documents import verify_admin_key

router = APIRouter(
    prefix="/api/admin/usage",
    tags=["Admin - Token Usage"],
    dependencies=[Depends(verify_admin_key)],
)


class UsageSummaryTotals(BaseModel):
    total_requests: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_tokens_saved: int
    cache_hits: int
    estimated_cost_usd: float


class UsageRecentItem(BaseModel):
    id: int
    operation: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    context_chunks_used: int
    context_chunks_dropped: int
    context_tokens_saved: int
    cached: bool
    session_id: int | None = None
    created_at: datetime | str | None = None


class OptimizationConfigInfo(BaseModel):
    chat_model: str
    embedding_model: str
    top_k: int
    max_context_tokens: int
    max_history_messages: int
    max_history_msg_chars: int
    max_output_tokens: int
    context_max_similarity_drop: float
    query_embedding_cache_size: int


class AdminUsageResponse(BaseModel):
    days: int
    summary: UsageSummaryTotals
    by_operation: list[dict[str, Any]]
    by_model: list[dict[str, Any]]
    recent: list[UsageRecentItem]
    optimization_config: OptimizationConfigInfo


@router.get("", response_model=AdminUsageResponse)
def admin_get_usage(
    days: int = Query(default=30, ge=1, le=365, description="Lookback window in days"),
    recent_limit: int = Query(default=20, ge=1, le=100, description="Number of recent usage logs"),
):
    """Return aggregated token usage, cost estimates, savings, and active optimization settings."""
    data = get_usage_summary(days=days, recent_limit=recent_limit)
    return AdminUsageResponse(
        days=data["days"],
        summary=UsageSummaryTotals(**data["summary"]),
        by_operation=data["by_operation"],
        by_model=data["by_model"],
        recent=[UsageRecentItem(**item) for item in data["recent"]],
        optimization_config=OptimizationConfigInfo(
            chat_model=config.OPENROUTER_CHAT_MODEL,
            embedding_model=(
                f"local/{config.LOCAL_EMBEDDING_MODEL}"
                if config.EMBEDDING_PROVIDER == "local"
                else config.OPENROUTER_EMBEDDING_MODEL
            ),
            top_k=config.TOP_K,
            max_context_tokens=config.MAX_CONTEXT_TOKENS,
            max_history_messages=config.MAX_HISTORY_MESSAGES,
            max_history_msg_chars=config.MAX_HISTORY_MSG_CHARS,
            max_output_tokens=config.MAX_OUTPUT_TOKENS,
            context_max_similarity_drop=config.CONTEXT_MAX_SIMILARITY_DROP,
            query_embedding_cache_size=config.QUERY_EMBEDDING_CACHE_SIZE,
        ),
    )


@router.delete("")
def admin_reset_usage():
    """Clear all stored token usage logs."""
    deleted = clear_usage_logs()
    return {"message": "Token usage logs cleared.", "records_deleted": deleted}
