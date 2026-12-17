import secrets
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Security, UploadFile
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app import config
from app.database.vector_store import (
    delete_document,
    delete_documents_bulk,
    document_exists,
    get_document_chunks,
    get_document_detail,
    get_documents_stats,
    list_documents_admin,
    rename_document,
)
from app.ingestion.service import ingest_upload_file, sanitize_filename
from app.routers.admin_auth import bearer_scheme, verify_admin_token

admin_key_header = APIKeyHeader(name="X-Admin-Key", auto_error=False)


def verify_admin_key(
    api_key: str | None = Security(admin_key_header),
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> None:
    """
    Authorize admin access via Bearer token (from /api/admin/auth/login) or X-Admin-Key.
    If an invalid Bearer token is presented, always reject with 401.
    If ADMIN_API_KEY is configured, require either a valid Bearer token or X-Admin-Key.
    """
    if credentials and credentials.scheme.lower() == "bearer":
        if verify_admin_token(credentials.credentials):
            return
        raise HTTPException(status_code=401, detail="Invalid or expired admin token")

    expected = config.ADMIN_API_KEY
    if not expected:
        return
    if not api_key or not secrets.compare_digest(api_key, expected):
        raise HTTPException(status_code=403, detail="Invalid or missing admin API key")


router = APIRouter(
    prefix="/api/admin/documents",
    tags=["Admin - Documents"],
    dependencies=[Depends(verify_admin_key)],
)


# ── Schemas ──────────────────────────────────────────────


class AdminDocumentSummary(BaseModel):
    title: str
    chunk_count: int
    total_characters: int
    created_at: datetime | str | None = None


class AdminDocumentListResponse(BaseModel):
    documents: list[AdminDocumentSummary]
    total: int
    limit: int
    offset: int


class AdminDocumentStatsResponse(BaseModel):
    total_documents: int
    total_chunks: int
    total_characters: int
    latest_upload_at: datetime | str | None = None


class AdminChunkItem(BaseModel):
    id: int
    chunk_index: int
    content: str
    char_count: int
    created_at: datetime | str | None = None


class AdminDocumentChunksResponse(BaseModel):
    title: str
    total_chunks: int
    limit: int
    offset: int
    chunks: list[AdminChunkItem]


class AdminUploadResponse(BaseModel):
    message: str
    filename: str
    chunks_created: int
    replaced: bool


class AdminBatchUploadItem(BaseModel):
    filename: str
    status: str
    chunks_created: int = 0
    replaced: bool = False
    error: str | None = None


class AdminBatchUploadResponse(BaseModel):
    uploaded: list[AdminBatchUploadItem]
    failed: list[AdminBatchUploadItem]
    total_files: int
    total_chunks_created: int


class AdminRenameRequest(BaseModel):
    new_title: str = Field(..., min_length=1, description="New document title")


class AdminRenameResponse(BaseModel):
    message: str
    old_title: str
    new_title: str
    chunks_updated: int


class AdminDeleteResponse(BaseModel):
    message: str
    title: str
    chunks_deleted: int


class AdminBulkDeleteRequest(BaseModel):
    titles: list[str] = Field(..., min_length=1, description="List of document titles to delete")


class AdminBulkDeleteResponse(BaseModel):
    deleted_documents: list[str]
    not_found_documents: list[str]
    total_chunks_deleted: int


# ── Routes ───────────────────────────────────────────────


@router.get("/stats", response_model=AdminDocumentStatsResponse)
def admin_document_stats():
    """Return aggregate statistics for all indexed documents."""
    stats = get_documents_stats()
    return AdminDocumentStatsResponse(**stats)


@router.get("", response_model=AdminDocumentListResponse)
def admin_list_documents(
    search: str | None = Query(default=None, description="Case-insensitive substring search on document title"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    """List indexed documents with pagination, search, chunk counts, and character counts."""
    docs, total = list_documents_admin(search=search, limit=limit, offset=offset)
    return AdminDocumentListResponse(
        documents=[AdminDocumentSummary(**doc) for doc in docs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/upload", response_model=AdminUploadResponse)
def admin_upload_document(
    file: UploadFile = File(...),
    overwrite: bool = Query(
        default=True,
        description="If false, return 409 Conflict when a document with the same filename already exists.",
    ),
):
    """Upload and index a single document (PDF, DOCX, XLSX, XLS, PPTX)."""
    clean_name = sanitize_filename(file.filename)
    already_exists = bool(clean_name) and document_exists(clean_name)
    if already_exists and not overwrite:
        raise HTTPException(
            status_code=409,
            detail=f"Document '{clean_name}' already exists. Pass overwrite=true to replace it.",
        )

    title, count = ingest_upload_file(file)
    action = "replaced" if already_exists else "uploaded"
    return AdminUploadResponse(
        message=f"'{title}' {action} successfully ({count} chunks).",
        filename=title,
        chunks_created=count,
        replaced=already_exists,
    )


@router.post("/upload-batch", response_model=AdminBatchUploadResponse)
def admin_upload_documents_batch(
    files: list[UploadFile] = File(...),
    overwrite: bool = Query(
        default=True,
        description="If false, skip files whose filename already exists and report them in failed.",
    ),
):
    """Upload and index multiple documents in a single request."""
    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required")

    uploaded: list[AdminBatchUploadItem] = []
    failed: list[AdminBatchUploadItem] = []
    total_chunks = 0

    for upload in files:
        clean_name = sanitize_filename(upload.filename) or "(unnamed)"
        try:
            already_exists = bool(upload.filename) and document_exists(clean_name)
            if already_exists and not overwrite:
                failed.append(
                    AdminBatchUploadItem(
                        filename=clean_name,
                        status="failed",
                        error=f"Document '{clean_name}' already exists.",
                    )
                )
                continue

            title, count = ingest_upload_file(upload)
            total_chunks += count
            uploaded.append(
                AdminBatchUploadItem(
                    filename=title,
                    status="uploaded",
                    chunks_created=count,
                    replaced=already_exists,
                )
            )
        except HTTPException as exc:
            failed.append(
                AdminBatchUploadItem(
                    filename=clean_name,
                    status="failed",
                    error=str(exc.detail),
                )
            )
        except Exception as exc:
            failed.append(
                AdminBatchUploadItem(
                    filename=clean_name,
                    status="failed",
                    error=f"Processing error ({type(exc).__name__})",
                )
            )

    return AdminBatchUploadResponse(
        uploaded=uploaded,
        failed=failed,
        total_files=len(files),
        total_chunks_created=total_chunks,
    )


@router.post("/bulk-delete", response_model=AdminBulkDeleteResponse)
def admin_bulk_delete_documents(body: AdminBulkDeleteRequest):
    """Delete multiple documents and all their chunks in one operation."""
    result: dict[str, Any] = delete_documents_bulk(body.titles)
    return AdminBulkDeleteResponse(**result)


@router.get("/{title}/chunks", response_model=AdminDocumentChunksResponse)
def admin_get_document_chunks(
    title: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    """Inspect paginated text chunks belonging to a specific document."""
    chunks, total = get_document_chunks(title, limit=limit, offset=offset)
    if total == 0:
        raise HTTPException(status_code=404, detail="Document not found")
    return AdminDocumentChunksResponse(
        title=title,
        total_chunks=total,
        limit=limit,
        offset=offset,
        chunks=[AdminChunkItem(**chunk) for chunk in chunks],
    )


@router.get("/{title}", response_model=AdminDocumentSummary)
def admin_get_document(title: str):
    """Get metadata and summary statistics for a single document."""
    doc = get_document_detail(title)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return AdminDocumentSummary(**doc)


@router.put("/{title}", response_model=AdminUploadResponse)
def admin_replace_document(title: str, file: UploadFile = File(...)):
    """Replace an existing document's content and embeddings while keeping its title."""
    if not document_exists(title):
        raise HTTPException(status_code=404, detail="Document not found")

    stored_title, count = ingest_upload_file(file, target_title=title)
    return AdminUploadResponse(
        message=f"'{stored_title}' replaced successfully ({count} chunks).",
        filename=stored_title,
        chunks_created=count,
        replaced=True,
    )


@router.patch("/{title}", response_model=AdminRenameResponse)
def admin_rename_document(title: str, body: AdminRenameRequest):
    """Rename an existing document across all its stored chunks."""
    new_title = sanitize_filename(body.new_title)
    if not new_title:
        raise HTTPException(status_code=400, detail="New document title cannot be empty")

    try:
        updated = rename_document(title, new_title)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if updated == 0:
        raise HTTPException(status_code=404, detail="Document not found")

    return AdminRenameResponse(
        message=f"Document '{title}' renamed to '{new_title}'.",
        old_title=title,
        new_title=new_title,
        chunks_updated=updated,
    )


@router.delete("/{title}", response_model=AdminDeleteResponse)
def admin_delete_document(title: str):
    """Delete a single document and all its chunks."""
    count = delete_document(title)
    if count == 0:
        raise HTTPException(status_code=404, detail="Document not found")
    return AdminDeleteResponse(
        message=f"Document '{title}' deleted.",
        title=title,
        chunks_deleted=count,
    )
