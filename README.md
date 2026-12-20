<div align="center">

# RAG Chatbot Platform

### Hệ thống hỏi-đáp tài liệu chuẩn RAG (FastAPI + PostgreSQL/pgvector + Local FastEmbed + OpenRouter Auto-Fallback) đi kèm Admin Portal quản lý tri thức, tối ưu Context/Token và Frontend tích hợp Widget Chat.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React%2019%20%2B%20Vite-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2017%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![OpenRouter](https://img.shields.io/badge/LLM-OpenRouter%20Auto--Fallback-6B5CE7)](https://openrouter.ai/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## Tổng quan

**RAG Chatbot Platform** là hệ thống hỏi-đáp dựa trên tài liệu nội bộ (**Retrieval-Augmented Generation**), thiết kế theo kiến trúc tách biệt **Backend API** và **Frontend**:

1. **Backend REST API (FastAPI):**
   - Hỗ trợ nạp và trích xuất văn bản đa định dạng (`PDF`, `DOCX`, `XLSX`, `XLS`, `PPTX`).
   - Tách chunk thông minh, tạo vector embedding **chạy offline trên CPU bằng `fastembed`** (`intfloat/multilingual-e5-large`, 1024 chiều — miễn phí, độ chính xác đa ngôn ngữ cao, không phụ thuộc mạng ngoài).
   - Lưu trữ và truy xuất tương đồng cosine tốc độ cao trên **PostgreSQL + pgvector (HNSW index)**.
   - Sinh câu trả lời bám sát tài liệu (strict RAG) qua **OpenRouter** với cơ chế **tự động fallback nhiều model** khi provider quá tải.
   - Tích hợp sẵn bộ **tối ưu Context & Token** cùng hệ thống **theo dõi lịch sử tiêu thụ token** trong PostgreSQL.
2. **Frontend & Admin Portal (ReactJS + Vite — JavaScript thuần):**
   - **Widget Bubble Chat (`/`):** Giao diện chat nổi minh họa tích hợp trực tiếp với RAG Session API, hỗ trợ lưu lịch sử hội thoại, xem trích dẫn nguồn tham khảo và hiển thị số token từng lượt trả lời.
   - **Admin Portal (`/admin`):** Trang quản trị bảo vệ bằng Bearer token (mặc định `admin` / `123456`) giúp upload đa file kéo-thả, tìm kiếm, kiểm tra chunks, đổi tên, thay thế, xóa hàng loạt tài liệu và theo dõi bảng thống kê Token & chi phí.

---

## Tính năng chính

- **Strict RAG (Trả lời bám sát tài liệu):** Chỉ trả lời dựa trên ngữ cảnh trích xuất được từ kho tài liệu; tự động từ chối trả lời khi không đủ căn cứ, hạn chế tối đa suy diễn ngoài tài liệu và chống prompt injection trong dữ liệu đầu vào.
- **Embedding Local CPU độ chính xác cao:** Sử dụng `intfloat/multilingual-e5-large` (`1024` chiều) qua `fastembed` (ONNX Runtime), tự động áp dụng tiền tố bất đối xứng `query: ` / `passage: ` chuẩn dòng E5; đồng thời hỗ trợ chuyển đổi linh hoạt sang OpenRouter Embeddings qua `.env`.
- **Chat LLM ổn định với Multi-Model Fallback:** Dùng `openrouter/free` làm model chính và tự động chuyển sang danh sách model dự phòng (`OPENROUTER_CHAT_FALLBACK_MODELS`) khi gặp lỗi `429/500/503` hoặc timeout.
- **Tối ưu Context & tiết kiệm Token:**
  - Lọc bỏ chunk trùng lặp gần giống nhau và cắt các chunk đuôi bị tụt độ tương đồng mạnh (`CONTEXT_MAX_SIMILARITY_DROP`).
  - Đóng gói ngữ cảnh theo ngân sách token (`MAX_CONTEXT_TOKENS`) và giới hạn cửa sổ trượt lịch sử hội thoại (`MAX_HISTORY_MESSAGES`).
  - Hệ thống prompt gọn nhẹ, không cắt ngang câu trả lời (`MAX_OUTPUT_TOKENS=0`).
  - LRU Cache cho vector câu hỏi lặp lại (`QUERY_EMBEDDING_CACHE_SIZE`).
- **Theo dõi Token & Chi phí:** Ghi log `prompt_tokens`, `completion_tokens`, `total_tokens`, token tiết kiệm, lượt trúng cache và chi phí ước tính (USD) vào bảng `token_usage_logs`; xem báo cáo tổng hợp qua API `/api/admin/usage` hoặc giao diện `/admin`.
- **Bộ Admin API đầy đủ & Swagger UI:** Tài liệu tương tác mặc định của FastAPI tại `/docs` và `/redoc`.

---

## Kiến trúc hệ thống

```mermaid
flowchart TB
    subgraph FE["Frontend Client (ReactJS + Vite · :5173)"]
        CW["Chat Widget (/)"]
        ADM["Admin Portal (/admin)"]
    end

    API["FastAPI REST Server (:8000)\n/docs · /api/chat · /api/admin/*"]

    subgraph ING["Document Ingestion Pipeline"]
        UP["Upload PDF / DOCX / XLSX / PPTX"] --> EX["Text Extraction & Chunking"]
        EX --> L_EMB["Local FastEmbed ONNX\n(multilingual-e5-large · 1024d)"]
        L_EMB --> PG[("PostgreSQL 17 + pgvector\nHNSW Index")]
    end

    subgraph RAG["Retrieval & Generation Pipeline"]
        Q["User Query"] --> Q_EMB["LRU Cached Query Embedding"]
        Q_EMB --> RET["pgvector Cosine Search"]
        RET --> OPT["Context & History Optimizer"]
        OPT --> LLM["OpenRouter Auto-Fallback LLM"]
        LLM --> LOG[("token_usage_logs")]
    end

    CW --> API
    ADM --> API
    API --> UP
    API --> Q
    PG --> RET
    API <--> HIST[("chat_sessions & chat_messages")]
```

---

## Cấu trúc dự án

```text
RAG_Chatbot/
├── app/
│   ├── chatbot/
│   │   └── openrouter_client.py     # Chat LLM, auto-fallback & ghi nhận token
│   ├── database/
│   │   ├── postgres.py              # Kết nối PostgreSQL & đăng ký pgvector
│   │   ├── vector_store.py          # Lưu, tìm kiếm vector & truy vấn quản trị tài liệu
│   │   ├── chat_store.py            # Lưu trữ phiên chat & tin nhắn
│   │   └── usage_store.py           # Lưu & tổng hợp thống kê token
│   ├── ingestion/
│   │   ├── document_processor.py    # Trích xuất text PDF, DOCX, XLSX, XLS, PPTX
│   │   ├── chunker.py               # Chia nhỏ văn bản có overlap
│   │   ├── embedder.py              # Local FastEmbed (E5) + LRU cache + OpenRouter
│   │   └── service.py               # Service nạp tài liệu dùng chung
│   ├── retrieval/
│   │   ├── retriever.py             # Truy xuất ngữ nghĩa
│   │   └── context_optimizer.py     # Lọc trùng, cắt nhiễu, nén context & lịch sử
│   ├── routers/
│   │   ├── admin_auth.py            # Đăng nhập Admin & HMAC-SHA256 Bearer token
│   │   ├── admin_documents.py       # API quản lý tài liệu (/api/admin/documents/*)
│   │   └── admin_usage.py           # API thống kê token (/api/admin/usage)
│   ├── config.py                    # Cấu hình hệ thống từ .env
│   └── main.py                      # Khởi tạo FastAPI, CORS & routes
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   ├── ragApi.js            # Client gọi API chat & health
│   │   │   └── adminApi.js          # Client gọi API admin auth, documents & usage
│   │   ├── components/
│   │   │   ├── ChatBubble.jsx       # Widget chat nổi tích hợp RAG
│   │   │   ├── AdminPage.jsx        # Trang đăng nhập & quản lý tài liệu (/admin)
│   │   │   └── AdminUsageTab.jsx    # Tab thống kê Token & cấu hình tối ưu
│   │   ├── App.jsx                  # Giao diện demo & điều hướng / và /admin
│   │   └── index.css
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── scripts/
│   ├── init_db.sql                  # Schema documents + VECTOR(1024) + HNSW index
│   ├── init_chat_history.sql        # Schema chat_sessions & chat_messages
│   ├── init_token_usage.sql         # Schema token_usage_logs
│   └── ingest_pdf.py                # CLI nạp tài liệu PDF trực tiếp
├── tests/                           # Bộ unit tests (pytest)
├── .env.example
├── docker-compose.yml               # PostgreSQL 17 + pgvector
├── requirements.txt
└── README.md
```

---

## Hướng dẫn cài đặt & khởi chạy

### Yêu cầu hệ thống
- **Python 3.10+**
- **Node.js 18+** & **npm** (nếu chạy Frontend & Admin UI)
- **Docker Desktop** (chạy PostgreSQL + pgvector)
- **OpenRouter API Key** (đăng ký miễn phí tại [openrouter.ai](https://openrouter.ai/))

### 1. Cấu hình biến môi trường

```powershell
Copy-Item .env.example .env
```

Mở `.env` và cấu hình `OPENROUTER_API_KEY`, `POSTGRES_PASSWORD`, `DATABASE_URL`. Các tham số chính:

| Biến môi trường | Mặc định | Mô tả |
|---|---|---|
| `OPENROUTER_API_KEY` | *(bắt buộc)* | API key OpenRouter cho Chat LLM |
| `OPENROUTER_CHAT_MODEL` | `openrouter/free` | Model chat chính (auto-router free) |
| `OPENROUTER_CHAT_FALLBACK_MODELS` | `google/gemma-4-26b-a4b-it:free,...` | Danh sách model dự phòng tự động chuyển khi lỗi |
| `EMBEDDING_PROVIDER` | `local` | `local` (FastEmbed CPU offline) hoặc `openrouter` |
| `LOCAL_EMBEDDING_MODEL` | `intfloat/multilingual-e5-large` | Model embedding đa ngôn ngữ local |
| `EMBEDDING_DIMENSION` | `1024` | Số chiều vector (phải khớp `VECTOR(1024)` trong DB) |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `200` | Độ dài chunk và độ chồng lấp (ký tự) |
| `TOP_K` | `4` | Số chunk truy xuất tối đa mỗi truy vấn |
| `MAX_CONTEXT_TOKENS` | `1200` | Ngân sách token tối đa cho ngữ cảnh RAG |
| `MAX_HISTORY_MESSAGES` | `6` | Số tin nhắn lịch sử gần nhất giữ lại |
| `MAX_OUTPUT_TOKENS` | `0` | `0` = không giới hạn cứng output |
| `CONTEXT_MAX_SIMILARITY_DROP` | `0.15` | Ngưỡng loại bỏ chunk đuôi có similarity giảm mạnh |
| `QUERY_EMBEDDING_CACHE_SIZE` | `256` | Số câu hỏi gần nhất được cache embedding |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `admin` / `123456` | Tài khoản đăng nhập Admin Portal (`/admin`) |
| `ADMIN_API_KEY` | *(trống)* | Tùy chọn header `X-Admin-Key` bảo vệ `/api/admin/*` |

### 2. Khởi động PostgreSQL + pgvector

```powershell
docker compose up -d
```

Khởi tạo schema cơ sở dữ liệu:

```powershell
Get-Content .\scripts\init_db.sql | docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot
Get-Content .\scripts\init_chat_history.sql | docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot
Get-Content .\scripts\init_token_usage.sql | docker exec -i rag-chatbot-postgres psql -U rag_user -d rag_chatbot
```

### 3. Chạy Backend API Server

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- **API Root:** http://127.0.0.1:8000
- **Swagger UI (Interactive Docs):** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc
- **Health Check:** http://127.0.0.1:8000/api/health

> **Lưu ý lần chạy đầu:** Khi nạp hoặc truy vấn lần đầu ở chế độ `EMBEDDING_PROVIDER=local`, `fastembed` sẽ tự tải model `intfloat/multilingual-e5-large` (~2.2 GB) về bộ nhớ cache cục bộ; từ lần sau hệ thống chạy hoàn toàn offline.

### 4. Chạy Frontend & Admin Portal (tùy chọn)

```powershell
cd frontend
npm install
npm run dev
```

- **Demo Client & Chat Widget:** http://localhost:5173
- **Admin Portal:** http://localhost:5173/admin (tài khoản mặc định: `admin` / `123456`)

---

## Danh sách API Endpoints

### System
| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/` | Thông tin API server & đường dẫn tài liệu |
| `GET` | `/api/health` | Kiểm tra trạng thái hoạt động của server |

### Admin — Xác thực (`/api/admin/auth`)
| Method | Endpoint | Mô tả |
|---|---|---|
| `POST` | `/api/admin/auth/login` | Đăng nhập admin (`username`, `password`) → trả về `access_token` |
| `GET` | `/api/admin/auth/me` | Kiểm tra tính hợp lệ của Bearer token |
| `POST` | `/api/admin/auth/logout` | Đăng xuất |

### Admin — Quản lý tài liệu (`/api/admin/documents`)
| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/api/admin/documents/stats` | Thống kê tổng tài liệu, chunks, ký tự, lần cập nhật cuối |
| `GET` | `/api/admin/documents` | Danh sách tài liệu có tìm kiếm (`search`) & phân trang (`limit`, `offset`) |
| `GET` | `/api/admin/documents/{title}` | Metadata chi tiết của 1 tài liệu |
| `GET` | `/api/admin/documents/{title}/chunks` | Xem danh sách chunks phân trang của tài liệu |
| `POST` | `/api/admin/documents/upload` | Upload & index 1 tài liệu (`overwrite=true/false`) |
| `POST` | `/api/admin/documents/upload-batch` | Upload nhiều tài liệu trong 1 request |
| `PUT` | `/api/admin/documents/{title}` | Thay thế file mới cho tài liệu hiện có |
| `PATCH` | `/api/admin/documents/{title}` | Đổi tên tài liệu (`{ "new_title": "..." }`) |
| `DELETE` | `/api/admin/documents/{title}` | Xóa 1 tài liệu và toàn bộ chunks |
| `POST` | `/api/admin/documents/bulk-delete` | Xóa nhiều tài liệu cùng lúc (`{ "titles": [...] }`) |

### Admin — Thống kê Token (`/api/admin/usage`)
| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/api/admin/usage` | Thống kê tổng token, token tiết kiệm, cache hit, chi phí & log gần đây (`days`, `recent_limit`) |
| `DELETE` | `/api/admin/usage` | Reset toàn bộ lịch sử thống kê token |

### Documents & Chat (Client)
| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/api/documents` | Danh sách tài liệu hiện có để lọc / `@mention` |
| `POST` | `/api/upload` | Upload 1 tài liệu (tương thích ngược) |
| `DELETE` | `/api/documents/{title}` | Xóa 1 tài liệu (tương thích ngược) |
| `POST` | `/api/chat` | Hỏi đáp RAG không lưu lịch sử (`answer`, `sources`, `usage`) |
| `POST` | `/api/chat/sessions` | Tạo phiên hội thoại mới |
| `GET` | `/api/chat/sessions` | Danh sách phiên hội thoại |
| `GET` | `/api/chat/sessions/{session_id}` | Chi tiết 1 phiên hội thoại |
| `PATCH` | `/api/chat/sessions/{session_id}` | Đổi tên phiên hội thoại |
| `DELETE` | `/api/chat/sessions/{session_id}` | Xóa phiên hội thoại và toàn bộ tin nhắn |
| `GET` | `/api/chat/sessions/{session_id}/messages` | Lấy lịch sử tin nhắn của phiên |
| `POST` | `/api/chat/sessions/{session_id}/messages` | Gửi câu hỏi trong phiên (`role`, `content`, `sources`, `usage`) |

---

## Kiểm thử (Testing)

```powershell
# Chạy unit tests Backend
pytest -q

# Kiểm tra build Frontend
cd frontend
npm run build
```

---

## Xử lý sự cố thường gặp

| Lỗi | Cách khắc phục |
|---|---|
| `OPTIONS ... 400 Bad Request` | Kiểm tra `CORS_ORIGINS` / `CORS_ORIGIN_REGEX` trong `.env` và khởi động lại `uvicorn`. Mặc định đã mở mọi port `localhost`, `127.0.0.1` và IP LAN. |
| `Embedding dimension mismatch` | Đảm bảo `EMBEDDING_DIMENSION` khớp với model đang dùng (`1024` cho `intfloat/multilingual-e5-large`) và cột `VECTOR(1024)` trong PostgreSQL; re-upload tài liệu sau khi đổi model embedding. |
| `OpenRouter is temporarily unavailable` | Kiểm tra `OPENROUTER_API_KEY` và danh sách `OPENROUTER_CHAT_FALLBACK_MODELS` trong `.env`. |
| Lỗi kết nối PostgreSQL | Kiểm tra `docker compose ps` đảm bảo container `rag-chatbot-postgres` ở trạng thái `healthy` và mật khẩu trong `DATABASE_URL` khớp `POSTGRES_PASSWORD`. |

---

## Giấy phép

Dự án phát hành theo giấy phép MIT. Xem chi tiết tại [LICENSE](LICENSE).
