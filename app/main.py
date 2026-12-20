import logging
import re
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("rag_chatbot")
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.chatbot.openrouter_client import (
    ask_openrouter,
    ask_openrouter_detailed,
    ask_openrouter_with_history,
)
from app.config import CORS_ORIGIN_REGEX, CORS_ORIGINS, TOP_K
from app.database.chat_store import (
    add_message,
    create_session,
    delete_session,
    get_messages,
    get_session,
    list_sessions,
    update_session_title,
)
from app.database.vector_store import (
    delete_document,
    list_documents,
    search_similar,
)
from app.ingestion.embedder import embed_batch as _default_embed_batch
from app.ingestion.embedder import embed_query
from app.ingestion.service import ingest_upload_file
from app.routers.admin_auth import router as admin_auth_router
from app.routers.admin_documents import router as admin_documents_router
from app.routers.admin_usage import router as admin_usage_router

embed_batch = _default_embed_batch

app = FastAPI(
    title="RAG Chatbot API",
    description="Backend API server for document-grounded RAG chat and admin document management.",
    version="1.2.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow external frontends (configured via CORS_ORIGINS / CORS_ORIGIN_REGEX)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin_auth_router)
app.include_router(admin_documents_router)
app.include_router(admin_usage_router)


# ── Global Exception Handler ──────────────────────────────


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch unhandled exceptions and return a JSON error instead of a bare 500."""
    logger.error("Unhandled exception on %s %s (%s)", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "The request could not be completed. Please check the backend logs and try again."},
    )


# ── Schemas ──────────────────────────────────────────────


class ChatRequest(BaseModel):
    query: str
    top_k: int = TOP_K
    mentioned_docs: list[str] | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict[str, Any]]
    usage: dict[str, Any] | None = None


class UploadResponse(BaseModel):
    message: str
    filename: str
    chunks_created: int


class DocumentInfo(BaseModel):
    title: str


class DeleteResponse(BaseModel):
    message: str
    chunks_deleted: int


# ── Session Schemas ──────────────────────────────────────


class SessionCreateRequest(BaseModel):
    title: str = "New Chat"


class SessionUpdateRequest(BaseModel):
    title: str


class SessionMessageRequest(BaseModel):
    query: str
    top_k: int = TOP_K
    mentioned_docs: list[str] | None = None


class SessionMessageResponse(BaseModel):
    role: str
    content: str
    sources: list[dict[str, Any]]
    created_at: str | None = None
    usage: dict[str, Any] | None = None


# ── Response Formatting ──────────────────────────────────


def to_plain_text(answer: str) -> str:
    """Remove common Markdown syntax from a model response before returning it."""
    answer = re.sub(r"```(?:[a-zA-Z0-9_+-]+)?\n?", "", answer)
    answer = answer.replace("```", "")
    answer = re.sub(r"!\[([^]]*)\]\([^)]*\)", r"\1", answer)
    answer = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", answer)
    answer = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", answer)
    answer = re.sub(r"(?m)^\s*[-*+]\s+", "", answer)
    answer = re.sub(r"(?m)^\s*\d+[.)]\s+", "", answer)
    answer = re.sub(r"(?m)^\s*>\s?", "", answer)
    answer = re.sub(r"(?m)^\s*([-*_])(?:\s*\1){2,}\s*$", "", answer)
    answer = re.sub(r"(\*\*|__)(.*?)\1", r"\2", answer)
    answer = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", answer)
    answer = re.sub(r"(?<!_)_([^_\n]+)_(?!_)", r"\1", answer)
    answer = re.sub(r"`([^`]+)`", r"\1", answer)
    answer = re.sub(r"\s*\[(?:Source|Nguồn)\s*\d+(?:\s*[,;\-–]\s*\d+)*\]", "", answer, flags=re.IGNORECASE)
    answer = re.sub(r"[ \t]+([.,;:!?])", r"\1", answer)
    return re.sub(r"\n{3,}", "\n\n", answer).strip()


def resolve_document_references(
    query: str,
    mentioned_docs: list[str] | None,
) -> tuple[list[str] | None, str]:
    """Find uploaded filenames written directly in a query and remove them for retrieval."""
    titles = list(mentioned_docs or [])
    retrieval_query = query

    for document in list_documents():
        title = document.get("title", "")
        if title and re.search(re.escape(title), query, flags=re.IGNORECASE):
            if title not in titles:
                titles.append(title)
            retrieval_query = re.sub(re.escape(title), "", retrieval_query, flags=re.IGNORECASE)

    retrieval_query = re.sub(r"\s{2,}", " ", retrieval_query).strip(" ,:;-.?")
    return (titles or None), (retrieval_query or query)


# ── Helpers ────────────────────────────────────────────────


NO_CONTEXT_ANSWER = "I don't have enough information to answer that from the provided document."


def _embed_for_search(query: str) -> tuple[list[float], bool]:
    """Use cached query embeddings in production while preserving test monkeypatching."""
    if embed_batch is _default_embed_batch:
        return embed_query(query)
    return embed_batch([query])[0], False


def _answer_with_fallback(
    query: str,
    results: list[dict[str, Any]],
    chat_history: list[dict[str, str]] | None = None,
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """Generate a document-grounded answer with optimized context and token tracking."""
    operation = "chat_session" if chat_history is not None else "chat"
    answer, kept_chunks, usage_meta = ask_openrouter_detailed(
        query,
        results,
        chat_history=chat_history,
        operation=operation,
    )
    answer = to_plain_text(answer)
    sources = [
        {"id": r["id"], "content": r["content"], "similarity": r["similarity"]}
        for r in kept_chunks
    ]
    return answer, sources, usage_meta


# ── Endpoints ────────────────────────────────────────────


# ── System Endpoints ─────────────────────────────────────


@app.get("/", tags=["System"])
def root():
    """API root information and documentation links."""
    return {
        "service": "RAG Chatbot API",
        "version": "1.2.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["System"])
def health():
    """Health check endpoint."""
    return {"status": "ok", "service": "RAG Chatbot API", "version": "1.2.0"}


# ── Document Endpoints ───────────────────────────────────


@app.post("/api/upload", response_model=UploadResponse, tags=["Documents"])
def upload_document(file: UploadFile = File(...)):
    """
    Upload a document — extracts text, chunks it, embeds via OpenRouter,
    and stores in local PostgreSQL + pgvector.

    Supported formats: PDF, DOCX, XLSX, XLS, PPTX
    """
    title, count = ingest_upload_file(file)
    return UploadResponse(
        message=f"'{title}' processed successfully ({count} chunks).",
        filename=title,
        chunks_created=count,
    )


@app.get("/api/documents", tags=["Documents"])
def get_documents():
    """List all uploaded documents with chunk counts."""
    docs = list_documents()
    return {"documents": docs}


@app.delete("/api/documents/{title:path}", response_model=DeleteResponse, tags=["Documents"])
def remove_document(title: str):
    """Delete a document and all its chunks."""
    count = delete_document(title)
    if count == 0:
        raise HTTPException(status_code=404, detail="Document not found")
    return DeleteResponse(
        message=f"Document '{title}' deleted.",
        chunks_deleted=count,
    )


# ── Stateless Chat Endpoint (legacy) ─────────────────────


@app.post("/api/chat", response_model=ChatResponse, tags=["Chat"])
def chat(request: ChatRequest):
    """
    Ask a question using document context only. If no chunks exist, abstain;
    never answer from general model knowledge.
    """
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    query = request.query.strip()
    filter_titles, retrieval_query = resolve_document_references(query, request.mentioned_docs)
    query_vector, emb_cached = _embed_for_search(retrieval_query)
    results = search_similar(
        query_vector,
        top_k=request.top_k,
        filter_titles=filter_titles,
    )

    if not results:
        # Strict document QA: never use pretrained general knowledge as fallback.
        return ChatResponse(answer=NO_CONTEXT_ANSWER, sources=[], usage={"embedding_cached": emb_cached})

    # Similarity thresholds are model- and corpus-dependent. Keep retrieved
    # candidates and let the grounded prompt abstain if they lack evidence.
    ans_result = _answer_with_fallback(query, results)
    if len(ans_result) == 3:
        answer, sources, usage = ans_result
        usage = {**usage, "embedding_cached": emb_cached}
    else:
        answer, sources = ans_result
        usage = None

    return ChatResponse(
        answer=answer,
        sources=sources,
        usage=usage,
    )


# ── Chat Session Endpoints ───────────────────────────────


@app.post("/api/chat/sessions", tags=["Chat Sessions"])
def api_create_session(body: SessionCreateRequest):
    """Create a new chat session."""
    session = create_session(title=body.title)
    return {"session": session}


@app.get("/api/chat/sessions", tags=["Chat Sessions"])
def api_list_sessions():
    """List all chat sessions, newest first."""
    sessions = list_sessions()
    return {"sessions": sessions}


@app.get("/api/chat/sessions/{session_id}", tags=["Chat Sessions"])
def api_get_session(session_id: int):
    """Get a single session by id."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session": session}


@app.get("/api/chat/sessions/{session_id}/messages", tags=["Chat Sessions"])
def api_get_messages(session_id: int):
    """Get all messages for a session, oldest first."""
    msgs = get_messages(session_id)
    return {"messages": msgs}


@app.post("/api/chat/sessions/{session_id}/messages", response_model=SessionMessageResponse, tags=["Chat Sessions"])
def api_send_message(session_id: int, body: SessionMessageRequest):
    """
    Send a message in a session — performs RAG and saves both user message
    and assistant response to the database.
    """
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    # Verify session exists
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    query = body.query.strip()
    filter_titles, retrieval_query = resolve_document_references(query, body.mentioned_docs)

    # 1. Save the user message immediately
    add_message(session_id=session_id, role="user", content=query)

    # 2. Retrieve relevant chunks (RAG)
    query_vector, emb_cached = _embed_for_search(retrieval_query)
    results = search_similar(
        query_vector,
        top_k=body.top_k,
        filter_titles=filter_titles,
    )

    usage: dict[str, Any] | None = None
    if not results:
        # No retrieved document chunks: abstain rather than use general knowledge.
        answer = NO_CONTEXT_ANSWER
        sources: list[dict[str, Any]] = []
    else:
        # History can clarify follow-up questions, but is not a factual source.
        history = get_messages(session_id)
        chat_history = [
            {"role": m["role"], "content": m["content"]}
            for m in history[:-1]
            if m["role"] in ("user", "assistant")
        ]

        # Always answer from retrieved document context, regardless of a
        # hard-coded similarity threshold. The system prompt enforces abstention
        # when the answer is not supported by that context.
        ans_result = _answer_with_fallback(query, results, chat_history)
        if len(ans_result) == 3:
            answer, sources, usage = ans_result
            usage = {**usage, "embedding_cached": emb_cached}
        else:
            answer, sources = ans_result

    # 4. Save the assistant response
    saved = add_message(
        session_id=session_id,
        role="assistant",
        content=answer,
        sources=sources,
    )

    # 5. Auto-title: update session title from first exchange
    if session.get("title", "").strip() in ("New Chat", "", None):
        # Use first ~50 chars of the query as the session title
        new_title = query.strip()[:60]
        if len(query.strip()) > 60:
            new_title += "..."
        update_session_title(session_id, new_title)

    return SessionMessageResponse(
        role="assistant",
        content=answer,
        sources=sources,
        created_at=saved.get("created_at"),
        usage=usage,
    )


@app.patch("/api/chat/sessions/{session_id}", tags=["Chat Sessions"])
def api_update_session(session_id: int, body: SessionUpdateRequest):
    """Rename a chat session."""
    session = update_session_title(session_id, body.title)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session": session}


@app.delete("/api/chat/sessions/{session_id}", tags=["Chat Sessions"])
def api_delete_session(session_id: int):
    """Delete a session and all its messages."""
    success = delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"message": "Session deleted"}
