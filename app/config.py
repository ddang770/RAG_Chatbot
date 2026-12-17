import os
from dotenv import load_dotenv

load_dotenv()

# Local PostgreSQL + pgvector (no Supabase dependency)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://rag_user:rag_password@localhost:5432/rag_chatbot",
)

# Chat LLM goes through OpenRouter with automatic multi-model fallback.
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_CHAT_MODEL = os.getenv("OPENROUTER_CHAT_MODEL", "openrouter/free")
_DEFAULT_CHAT_FALLBACKS = ",".join(
    [
        "google/gemma-4-26b-a4b-it:free",
        "nvidia/nemotron-3.5-lightning:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
    ]
)
OPENROUTER_CHAT_FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("OPENROUTER_CHAT_FALLBACK_MODELS", _DEFAULT_CHAT_FALLBACKS).split(",")
    if m.strip()
]

# Embeddings: 'local' (CPU ONNX via fastembed — 100% free, zero downtime) or 'openrouter'.
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
LOCAL_EMBEDDING_MODEL = os.getenv(
    "LOCAL_EMBEDDING_MODEL",
    "intfloat/multilingual-e5-large",
)
OPENROUTER_EMBEDDING_MODEL = os.getenv(
    "OPENROUTER_EMBEDDING_MODEL", "nvidia/nemotron-3.5-embed-1b:free"
)
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "1024"))
OPENROUTER_RPM = int(os.getenv("OPENROUTER_RPM", "10"))
OPENROUTER_TIMEOUT = float(os.getenv("OPENROUTER_TIMEOUT", "90"))
OPENROUTER_MAX_RETRIES = int(os.getenv("OPENROUTER_MAX_RETRIES", "3"))

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))
TOP_K = int(os.getenv("TOP_K", "4"))
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.5"))

# ── Token & Context Optimization Settings ────────────────
MAX_CONTEXT_TOKENS = int(os.getenv("MAX_CONTEXT_TOKENS", "1200"))
MAX_HISTORY_MESSAGES = int(os.getenv("MAX_HISTORY_MESSAGES", "6"))
MAX_HISTORY_MSG_CHARS = int(os.getenv("MAX_HISTORY_MSG_CHARS", "400"))
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "0"))  # 0 = unlimited (no hard cap)
CONTEXT_MAX_SIMILARITY_DROP = float(os.getenv("CONTEXT_MAX_SIMILARITY_DROP", "0.15"))
QUERY_EMBEDDING_CACHE_SIZE = int(os.getenv("QUERY_EMBEDDING_CACHE_SIZE", "256"))

# Optional pricing rates (USD per 1M tokens) for cost estimation; 0 for free models.
CHAT_INPUT_COST_PER_1M = float(os.getenv("CHAT_INPUT_COST_PER_1M", "0.0"))
CHAT_OUTPUT_COST_PER_1M = float(os.getenv("CHAT_OUTPUT_COST_PER_1M", "0.0"))
EMBEDDING_COST_PER_1M = float(os.getenv("EMBEDDING_COST_PER_1M", "0.0"))

# Optional Admin API Key (sent via X-Admin-Key header). Leave empty to disable key auth in local dev.
ADMIN_API_KEY = os.getenv("ADMIN_API_KEY", "").strip()

# Default Admin Portal credentials (override in .env for production).
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "123456")
ADMIN_TOKEN_SECRET = os.getenv("ADMIN_TOKEN_SECRET", "crown-barber-local-admin-secret")
ADMIN_TOKEN_TTL_SECONDS = int(os.getenv("ADMIN_TOKEN_TTL_SECONDS", "86400"))

# Comma-separated list of allowed CORS origins for external frontends.
_DEFAULT_CORS_ORIGINS = ",".join(
    [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
)
CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", _DEFAULT_CORS_ORIGINS).split(",")
    if origin.strip()
]
# Allow any local/LAN port during development (e.g. Vite switching to 5174, 5175, or LAN IP).
CORS_ORIGIN_REGEX = os.getenv(
    "CORS_ORIGIN_REGEX",
    r"^https?://(localhost|127\.0\.0\.1|\[::1\]|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$",
).strip() or None
