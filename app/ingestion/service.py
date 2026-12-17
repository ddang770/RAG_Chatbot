import shutil
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.config import CHUNK_OVERLAP, CHUNK_SIZE
from app.database.vector_store import store_chunks
from app.ingestion.chunker import chunk_text
from app.ingestion.document_processor import extract_text, is_supported
from app.ingestion.embedder import embed_batch

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


def sanitize_filename(filename: str | None) -> str:
    """Strip client-supplied path components and surrounding whitespace."""
    return (filename or "").replace("\\", "/").split("/")[-1].strip()


def ingest_upload_file(
    file: UploadFile,
    *,
    target_title: str | None = None,
    upload_dir: Path = UPLOAD_DIR,
) -> tuple[str, int]:
    """
    Validate, extract, chunk, embed, and store an uploaded document.

    Returns ``(title, chunks_created)``.
    """
    if not file.filename or not is_supported(file.filename):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Supported formats: PDF, DOCX, XLSX, XLS, PPTX",
        )

    original_filename = sanitize_filename(file.filename)
    if not original_filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    upload_dir.mkdir(exist_ok=True)
    unique_name = f"{uuid.uuid4()}_{original_filename}"
    tmp_path = upload_dir / unique_name

    with open(tmp_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        text = extract_text(str(tmp_path), original_filename)
        if not text.strip():
            raise HTTPException(
                status_code=400,
                detail="Could not extract any text from the file. It may be scanned, image-only, or empty.",
            )

        chunks = chunk_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="Text was extracted but no chunks were created.",
            )

        embeddings = embed_batch(chunks)
        title = target_title.strip() if target_title and target_title.strip() else original_filename
        count = store_chunks(chunks, embeddings, title)
        return title, count
    finally:
        if tmp_path.exists():
            tmp_path.unlink()
