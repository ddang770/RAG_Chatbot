# RAG Chatbot — OpenRouter + Local PostgreSQL/pgvector

A document question-answering application. Documents are extracted, split into chunks, embedded through OpenRouter, and stored in a **local PostgreSQL database with pgvector**. All chat generation (RAG and general chat) also uses **OpenRouter only**. No Supabase and no local LLM are used.

## Architecture

1. FastAPI receives document uploads and chat questions.
2. OpenRouter Embeddings creates vectors for document chunks and user queries.
3. Local PostgreSQL + pgvector stores documents, vectors, sessions, and messages.
4. pgvector performs cosine-similarity retrieval.
5. OpenRouter Chat generates the answer. If OpenRouter is unavailable after retries, the request returns a safe error; it does not switch to another model/provider.

## Requirements

- Python 3.10+
- Docker Desktop with Docker Compose
- An OpenRouter API key and access to the configured chat and embedding models

## Setup

### 1. Configure environment

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set `OPENROUTER_API_KEY`. Set a private `POSTGRES_PASSWORD` and make sure `DATABASE_URL` uses the same password. Never commit or share `.env`.

### 2. Start local PostgreSQL + pgvector

```powershell
docker compose up -d
```

Wait until the container is healthy, then initialize the database:

```powershell
Get-Content .\scripts\init_db.sql | docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot
Get-Content .\scripts\init_chat_history.sql | docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot
```

The SQL scripts are safe to run again. The Docker volume persists data across container restarts. To permanently delete the local database, `docker compose down -v` will remove the volume; do not run this unless you intend to delete all stored documents and chat history.

### 3. Install Python dependencies

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Run the API

```powershell
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000.

## Environment variables

| Variable | Purpose |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter key for chat + embeddings |
| `OPENROUTER_CHAT_MODEL` | OpenRouter chat model ID |
| `OPENROUTER_EMBEDDING_MODEL` | OpenRouter embedding model ID |
| `EMBEDDING_DIMENSION` | Must match embedding model output and SQL vector dimension (default 2048) |
| `OPENROUTER_TIMEOUT` | Request timeout in seconds |
| `OPENROUTER_MAX_RETRIES` | Retry count for transient connection, timeout, 429 and server errors |
| `OPENROUTER_RPM` | Client-side request pacing |
| `DATABASE_URL` | Local PostgreSQL connection string |
| `POSTGRES_PASSWORD` | Password used by Docker Compose for the local database |

## Important notes

- **No Supabase:** the backend connects directly to local PostgreSQL.
- **No local LLM:** every generated answer is sent to OpenRouter. If OpenRouter fails after retries, the API returns an error instead of silently using another provider.
- **Embeddings also require OpenRouter availability.** Retrieval cannot proceed if the embedding endpoint is unavailable.
- Chat is strict document QA: it never uses general model knowledge as a fallback. A similarity threshold must not route a document question to general chat; low-scoring retrieved chunks are still passed to the grounded prompt, which must abstain if they do not contain evidence.
- If you change the embedding model, delete and re-ingest all documents. Vectors created by different embedding models are not comparable even if they have the same dimension.
- The default embedding dimension is 2048. If you change the embedding model, verify its actual output dimension and update both `EMBEDDING_DIMENSION` and `VECTOR(n)` in `scripts/init_db.sql`. Existing vectors must be re-embedded when changing models/dimensions.
- 2048-dimensional `vector` values are queried using exact cosine distance. The standard pgvector HNSW/IVFFlat `vector` indexes have a 2000-dimension limit, so this project intentionally does not create one for the default dimension.
- Never expose `.env`, API keys, database passwords, or unredacted request headers in logs/screenshots.

## Tests

Run the automated test suite from the project root:

```powershell
pytest -q
```

The unit tests mock PostgreSQL connections where appropriate, so they do not delete or modify your real database. They verify vector parameter adaptation, SQL parameter ordering, document extraction, strict-RAG fallback behavior, and that the supplied AetherVN policy PDF retains all facts used in its four sample questions. A live end-to-end test still requires your Docker PostgreSQL/pgvector service and valid OpenRouter credentials.

## Supported document formats

PDF, DOCX, XLSX, XLS, PPTX. Legacy `.xls` extraction uses `xlrd`; `.xlsx` extraction uses `openpyxl`.
