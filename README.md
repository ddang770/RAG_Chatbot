<div align="center">

# RAG Chatbot

### A document-grounded question-answering system powered by OpenRouter, FastAPI, and PostgreSQL with pgvector.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2017-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![pgvector](https://img.shields.io/badge/Vector%20Search-pgvector-336791)](https://github.com/pgvector/pgvector)
[![OpenRouter](https://img.shields.io/badge/AI-OpenRouter-6B5CE7)](https://openrouter.ai/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## Overview

**RAG Chatbot** is a web-based document question-answering application built with **Retrieval-Augmented Generation (RAG)**. Users can upload business documents and ask natural-language questions about their contents. Instead of relying on a language model's general knowledge, the application retrieves relevant passages from the uploaded documents and supplies those passages as the evidence for answer generation.

The backend is built with **FastAPI** as a standalone REST API server. Document text and embeddings are stored in **PostgreSQL with the pgvector extension**, while **OpenRouter** provides both embedding generation and chat completion. Interactive API testing is available out of the box via FastAPI's built-in Swagger UI (`/docs`) and ReDoc (`/redoc`).

A key design goal is **grounded answering**: when the available document context does not contain enough evidence, the assistant is instructed to say that it cannot answer from the provided documents rather than inventing a response from general knowledge.

> **Important:** RAG reduces unsupported answers, but an LLM can still make mistakes. Always validate important or business-critical answers against the original source documents.

## Key Features

- **Multi-format document ingestion** — upload PDF, DOCX, XLSX, XLS, and PPTX files.
- **Automated text extraction** — extract text from supported file formats and prepare it for indexing.
- **Configurable text chunking** — split extracted content into overlapping chunks to preserve useful context across boundaries.
- **Vector embeddings** — generate document and query embeddings through OpenRouter.
- **Semantic retrieval** — retrieve the most relevant document chunks using cosine similarity in pgvector.
- **Context-grounded responses** — generate answers using retrieved document passages as the factual context.
- **Strict abstention behavior** — return a predefined response when no chunks are available; instruct the model to abstain when retrieved context does not support an answer.
- **Source references** — include source labels in generated answers and return retrieved source information through the API.
- **Persistent conversations** — create, list, rename, retrieve, and delete chat sessions, with messages stored in PostgreSQL.
- **Admin document management API** — upload single/batch documents, inspect chunks, search/paginate, rename, replace, bulk-delete, and view corpus statistics (with optional `X-Admin-Key` protection).
- **Local-first data storage** — keep documents, vectors, and conversation history in a local PostgreSQL instance.
- **Configurable OpenRouter integration** — choose chat and embedding models through environment variables, with request pacing and retry handling for transient API failures.

## Technology Stack

| Layer | Technologies | Responsibility |
|---|---|---|
| Backend API | Python, FastAPI, Uvicorn | REST API, request validation, application orchestration |
| LLM integration | OpenRouter, OpenAI-compatible Python SDK | Chat completion and embedding requests |
| Database | PostgreSQL 17 | Persistent document metadata, chunks, sessions, and messages |
| Vector search | pgvector, `pgvector-python`, Psycopg 3 | Vector storage and cosine-distance retrieval |
| Document processing | pypdf, python-docx, openpyxl, xlrd, python-pptx | Extract text from supported file formats |
| Text processing | Custom chunking pipeline, tiktoken | Normalize and split document text; estimate token counts |
| Frontend | HTML5, CSS3, Vanilla JavaScript | Single-page browser interface and API communication |
| Infrastructure | Docker, Docker Compose | Run PostgreSQL with the pgvector extension |
| Testing | pytest, HTTPX | Unit and API-level regression tests |

### Why this stack?

- **FastAPI** provides a lightweight Python API framework with request validation and automatically generated API documentation.
- **PostgreSQL + pgvector** keeps relational application data and vector data in one database, reducing infrastructure complexity.
- **OpenRouter** provides a unified OpenAI-compatible interface to configurable chat and embedding models.
- **Docker Compose** makes the database environment reproducible across development machines.
- **Vanilla JavaScript** keeps the frontend simple: no Node.js build pipeline or separate frontend server is required.

## System Architecture

```mermaid
flowchart TB
    U[User] --> UI[Web UI<br/>HTML · CSS · JavaScript]
    UI --> API[FastAPI Application]

    subgraph Ingestion["Document ingestion"]
        UP[Upload document] --> EX[Text extraction]
        EX --> CH[Text chunking]
        CH --> EMB1[OpenRouter Embeddings]
        EMB1 --> VS[(PostgreSQL + pgvector)]
    end

    API --> UP

    subgraph QA["Question answering"]
        Q[User question] --> EMB2[OpenRouter Query Embedding]
        EMB2 --> RET[Vector similarity search]
        RET --> CTX[Retrieved document context]
        CTX --> LLM[OpenRouter Chat Completion]
        LLM --> ANS[Grounded answer + source labels]
    end

    API --> Q
    VS --> RET
    ANS --> API
    API --> UI

    API <--> HIST[(Chat sessions and messages)]
```

### Request lifecycle

#### 1. Document ingestion

1. A user uploads a supported document through the web interface or the upload API.
2. The backend extracts text from the file.
3. The text is divided into chunks using the configured chunk size and overlap.
4. OpenRouter generates an embedding for each chunk.
5. The chunk text, document title, chunk index, and embedding are stored in PostgreSQL.

#### 2. Question answering

1. The user submits a question.
2. The backend generates an embedding for the question through OpenRouter.
3. pgvector compares the query vector with stored document vectors using cosine distance.
4. The top-k matching chunks are retrieved and assembled into the prompt context.
5. OpenRouter generates an answer under instructions that restrict factual claims to the supplied document context.
6. The API returns the answer and source information. For session-based chat, the user and assistant messages are also persisted.

#### 3. Unsupported questions

The application does not intentionally switch to a general-purpose chat response when retrieval is empty or has a low similarity score. If no chunks are retrieved, the backend returns:

```text
I don't have enough information to answer that from the provided document.
```

When chunks are retrieved, they are passed to the grounded-answer prompt. The model is instructed to return the same abstention message if those passages do not explicitly support an answer. This is a prompt-based safeguard, not a formal guarantee of factual correctness.

## Project Structure

```text
RAG_Chatbot/
├── app/
│   ├── chatbot/
│   │   └── openrouter_client.py   # OpenRouter chat completion and prompts
│   ├── database/
│   │   ├── postgres.py            # PostgreSQL connection management
│   │   ├── vector_store.py        # Store and search document embeddings
│   │   └── chat_store.py          # Persistent sessions and messages
│   ├── ingestion/
│   │   ├── document_processor.py  # Multi-format text extraction
│   │   ├── pdf_processor.py       # PDF processing utilities
│   │   ├── chunker.py             # Text chunking
│   │   └── embedder.py            # OpenRouter embedding requests
│   ├── retrieval/
│   │   └── retriever.py           # Query embedding and semantic retrieval
│   ├── config.py                  # Environment-based configuration
│   └── main.py                    # FastAPI application and API routes
├── scripts/
│   ├── init_db.sql                # Document table and pgvector setup
│   ├── init_chat_history.sql      # Chat session/message schema
│   └── ingest_pdf.py              # Optional command-line PDF ingestion
├── static/
│   ├── css/
│   │   └── style.css              # Interface styles
│   ├── js/
│   │   └── app.js                 # Frontend behavior and API calls
│   └── index.html                 # Single-page application
├── tests/
│   ├── fixtures/                  # Regression-test documents
│   ├── conftest.py
│   ├── test_document_processor.py
│   ├── test_main.py
│   ├── test_postgres.py
│   └── test_vector_store.py
├── .env.example                   # Environment variable template
├── .gitignore
├── docker-compose.yml             # Local PostgreSQL + pgvector service
├── requirements.txt
├── LICENSE
└── README.md
```

## Getting Started

### Prerequisites

Install the following before running the project:

- **Python 3.10 or later**
- **Docker Desktop** with Docker Compose (or Docker Engine with the Compose plugin)
- **OpenRouter API key** with access to the configured chat and embedding models
- **Git** (optional, for cloning the repository)

No local LLM runtime, Supabase project, Node.js installation, or separate frontend build tool is required.

### 1. Get the source code

```bash
git clone <YOUR_REPOSITORY_URL>
cd RAG_Chatbot
```

If you already have the source code, open a terminal in the project root.

### 2. Configure environment variables

Create a local `.env` file from the example:

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux**
```bash
cp .env.example .env
```

Open `.env` and configure at least:

```dotenv
# OpenRouter
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_CHAT_MODEL=nvidia/nemotron-3-ultra-550b-a55b:free
OPENROUTER_EMBEDDING_MODEL=nvidia/nemotron-3-embed-1b:free
EMBEDDING_DIMENSION=2048

# Local PostgreSQL
POSTGRES_PASSWORD=replace_with_a_strong_local_password
DATABASE_URL=postgresql://rag_user:replace_with_a_strong_local_password@localhost:5432/rag_chatbot
```

The `POSTGRES_PASSWORD` value and the password inside `DATABASE_URL` must match.

Additional settings and their defaults:

| Variable | Default | Description |
|---|---:|---|
| `OPENROUTER_RPM` | `10` | Client-side OpenRouter request pacing |
| `OPENROUTER_TIMEOUT` | `90` | API request timeout in seconds |
| `OPENROUTER_MAX_RETRIES` | `3` | Retry attempts for supported transient API failures |
| `CHUNK_SIZE` | `1000` | Maximum target chunk size in characters |
| `CHUNK_OVERLAP` | `200` | Overlap between adjacent chunks in characters |
| `TOP_K` | `5` | Number of chunks retrieved for a question |
| `ADMIN_API_KEY` | *(empty)* | Optional API key (`X-Admin-Key` header) protecting `/api/admin/*` endpoints |
| `CORS_ORIGINS` | local dev ports | Comma-separated frontend origins allowed by CORS |
| `EMBEDDING_DIMENSION` | `2048` | Embedding size; must match the selected model and database schema |

> **Security:** `.env` contains credentials. Never commit it, paste it into public issue trackers, or include it in screenshots. Use `.env.example` for safe configuration templates.

### 3. Start PostgreSQL with pgvector

Start the database service:

```bash
docker compose up -d
```

Check the container status:

```bash
docker compose ps
```

Wait until the PostgreSQL container reports a healthy status.

Initialize the document and vector tables:

**Windows PowerShell**
```powershell
Get-Content .\scripts\init_db.sql | docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot
```

Initialize chat session and message tables:

```powershell
Get-Content .\scripts\init_chat_history.sql | docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot
```

**macOS / Linux**
```bash
docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot < scripts/init_db.sql
docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot < scripts/init_chat_history.sql
```

The SQL scripts are designed to be safe to run again.

### 4. Create a Python virtual environment

**Windows PowerShell**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Run the application

From the project root, start FastAPI:

```bash
uvicorn app.main:app --reload
```

Open the API server in your browser:

- **API root info:** http://127.0.0.1:8000
- **Interactive API documentation (Swagger UI):** http://127.0.0.1:8000/docs
- **Alternative API documentation (ReDoc):** http://127.0.0.1:8000/redoc
- **Health check:** http://127.0.0.1:8000/api/health

## Using the Application

1. Open the web interface.
2. Upload one or more supported documents.
3. Wait for the backend to extract, chunk, embed, and store the document content.
4. Start a new chat session or open an existing session.
5. Ask questions about information contained in the uploaded documents.
6. Review the answer and its source references.
7. Manage documents and chat sessions through the interface.

### Optional: ingest a PDF from the command line

The project includes a one-shot PDF ingestion script. It runs the extraction, chunking, embedding, and storage pipeline without requiring the FastAPI server to be running:

```bash
python scripts/ingest_pdf.py path/to/document.pdf
```

The database and OpenRouter service must still be available.

## API Overview

The backend exposes the following main endpoints:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | API metadata and docs links |
| `GET` | `/docs` | FastAPI Swagger UI interactive API tester |
| `GET` | `/redoc` | FastAPI ReDoc API documentation |
| `GET` | `/api/health` | Check API availability |
| `POST` | `/api/upload` | Upload and index a document |
| `GET` | `/api/documents` | List indexed documents |
| `DELETE` | `/api/documents/{title}` | Delete a document and its chunks |
| `GET` | `/api/admin/documents/stats` | Get overall document & chunk statistics |
| `GET` | `/api/admin/documents` | List documents with search & pagination |
| `GET` | `/api/admin/documents/{title}` | Get single document metadata |
| `GET` | `/api/admin/documents/{title}/chunks` | Inspect paginated chunks of a document |
| `POST` | `/api/admin/documents/upload` | Admin upload single document (`overwrite` option) |
| `POST` | `/api/admin/documents/upload-batch` | Admin batch upload multiple documents |
| `PUT` | `/api/admin/documents/{title}` | Replace an existing document's file |
| `PATCH` | `/api/admin/documents/{title}` | Rename a document |
| `DELETE` | `/api/admin/documents/{title}` | Delete a single document |
| `POST` | `/api/admin/documents/bulk-delete` | Bulk delete multiple documents |
| `POST` | `/api/chat` | Send a stateless question |
| `POST` | `/api/chat/sessions` | Create a chat session |
| `GET` | `/api/chat/sessions` | List chat sessions |
| `GET` | `/api/chat/sessions/{session_id}` | Get a chat session |
| `GET` | `/api/chat/sessions/{session_id}/messages` | Retrieve session messages |
| `POST` | `/api/chat/sessions/{session_id}/messages` | Send a message in a session |
| `PATCH` | `/api/chat/sessions/{session_id}` | Update a session title |
| `DELETE` | `/api/chat/sessions/{session_id}` | Delete a chat session |

For request schemas, response models, and interactive endpoint testing, run the application and visit `/docs`.

## Configuration and Design Notes

### Embedding model consistency

The embedding model used for document ingestion must be compatible with the embedding model used for query processing.

If `OPENROUTER_EMBEDDING_MODEL` changes, **re-embed and re-ingest all existing documents**. Vectors produced by different embedding models should not be mixed, even when they have the same dimensionality.

The configured `EMBEDDING_DIMENSION` must match:
1. The actual output dimension of the selected embedding model.
2. The `VECTOR(n)` dimension declared in `scripts/init_db.sql`.

If the dimension changes, update the database schema and rebuild the stored embeddings accordingly.

### Vector similarity

The retrieval layer uses cosine distance through pgvector's `<=>` operator. The current default embedding dimension is 2048. The project uses exact cosine search for this configuration rather than creating an HNSW or IVFFlat index, because the standard pgvector `vector` index dimension limit is lower than 2048.

Exact search is straightforward and suitable for small or moderate document collections, but query latency can increase as the number of stored chunks grows. Larger deployments may require a different embedding dimension, indexing strategy, or retrieval architecture.

### Strict RAG behavior

The application separates **retrieval** from **answer generation**:

- Retrieval finds candidate chunks; a similarity score alone does not establish that a chunk contains the answer.
- Retrieved chunks are passed to a system prompt that restricts factual claims to the supplied context.
- Conversation history helps interpret follow-up questions but is not treated as a factual source.
- If retrieval returns no chunks, the backend abstains without calling the chat model.
- If retrieved chunks do not contain the requested information, the model is instructed to use the configured abstention response.

This design avoids a general-chat fallback that could otherwise produce plausible but unsupported answers. It does not eliminate all LLM hallucinations; evaluate the system with representative questions and verify important answers against their sources.

## Testing

Run the automated test suite from the project root:

```bash
pytest -q
```

The tests cover:

- Supported file-type detection and document text extraction.
- PostgreSQL connection and vector-store behavior.
- Vector parameter adaptation and similarity-search query construction.
- Strict RAG behavior when retrieval returns no chunks or low-similarity chunks.
- Session-based chat behavior.
- PDF extraction and chunking regression checks using the included AetherVN policy fixture.

The automated suite uses mocks where appropriate and does not replace a live integration test. A full environment check also requires a running PostgreSQL/pgvector container and valid OpenRouter credentials.

## Limitations

- **Scanned PDFs:** PDF processing extracts embedded text. Image-only or scanned PDFs may require OCR preprocessing, which is not included.
- **Model dependency:** both embedding and chat generation depend on OpenRouter availability, model access, rate limits, and provider behavior.
- **Answer reliability:** prompt-based grounding improves behavior but cannot guarantee that every generated answer is correct.
- **Exact vector search:** the current 2048-dimensional setup does not use an approximate vector index; performance may degrade with very large collections.
- **Access control:** the current application does not implement user authentication or multi-tenant authorization. Do not expose it directly to an untrusted public network without adding appropriate security controls.
- **Document parsing:** extraction quality depends on the structure and readability of the source file.

## Data Persistence and Cleanup

PostgreSQL data is stored in the Docker volume `rag_postgres_data`. Restarting or recreating the container does not remove this volume.

To stop the database:

```bash
docker compose down
```

To remove the container **and permanently delete the database volume and its data**:

```bash
docker compose down -v
```

Only run the second command when you intentionally want to delete all indexed documents, embeddings, chat sessions, and messages.

## Troubleshooting

| Problem | What to check |
|---|---|
| Database connection refused | Confirm Docker is running and `docker compose ps` shows PostgreSQL as healthy. |
| Password authentication failed | Ensure `POSTGRES_PASSWORD` and the password in `DATABASE_URL` match. If the database volume was initialized with an older password, changing `.env` alone does not update the existing database role password. |
| `OPENROUTER_API_KEY is not configured` | Check that `.env` exists in the project root and contains a valid key. |
| OpenRouter timeout or rate limit | Check provider/model availability, account limits, `OPENROUTER_TIMEOUT`, and `OPENROUTER_RPM`. |
| Vector dimension mismatch | Confirm the embedding model output dimension, `EMBEDDING_DIMENSION`, and SQL `VECTOR(n)` definition agree. Re-ingest documents after changing models or dimensions. |
| No useful answer | Confirm the document was uploaded successfully, inspect the extracted source content, and ask a question directly supported by the document. |

## Contributing

Contributions and suggestions are welcome.

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/your-feature`.
3. Make your changes and add or update tests.
4. Run `pytest -q`.
5. Commit your changes with a descriptive commit message.
6. Open a pull request describing the change and its motivation.

Please do not include API keys, database credentials, private documents, or other sensitive data in commits or test fixtures.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE) for details.
