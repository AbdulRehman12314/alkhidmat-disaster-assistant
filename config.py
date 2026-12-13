"""Central configuration for the Alkhidmat Disaster Management assistant."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent

# Knowledge base & vector DB
KNOWLEDGE_DIR = ROOT / "knowledge_base"
VECTOR_DB_PATH = ROOT / "data" / "vectors.db"

# Google Gemini API (used for answer generation only; embeddings are local)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")

# Fallback to Groq if Gemini is unavailable
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Stop a stuck model call instead of waiting for minutes
LLM_TIMEOUT_MS = int(os.getenv("LLM_TIMEOUT_MS", "45000"))

# Local embedding model (sentence-transformers, no rate limit, fast)
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

# Local cross-encoder reranker (optional, slow on CPU)
# Accept both names: older .env files use RERANK_MODEL.
RERANKER_MODEL = os.getenv("RERANKER_MODEL") or os.getenv("RERANK_MODEL", "BAAI/bge-reranker-base")

# Chunking
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))

# Retrieval tuning
RETRIEVAL_K = int(os.getenv("RETRIEVAL_K", "10"))
FINAL_TOP_N = int(os.getenv("FINAL_TOP_N", "5"))
# Candidates kept after multi-query fusion (before the final cut)
CANDIDATE_K = int(os.getenv("CANDIDATE_K", "12"))
# Maximum number of search queries made from one question
MAX_QUERIES = int(os.getenv("MAX_QUERIES", "4"))
USE_RERANKER = os.getenv("USE_RERANKER", "0") == "1"
MAX_CONTEXT_WORDS = int(os.getenv("MAX_CONTEXT_WORDS", "1200"))

# Simple in-memory rate limit per client IP
RATE_LIMIT_PER_HOUR = int(os.getenv("RATE_LIMIT_PER_HOUR", "60"))

# Server
API_HOST = os.getenv("API_HOST", "0.0.0.0")
# PORT is set by Hugging Face Spaces; API_PORT is used everywhere else.
API_PORT = int(os.getenv("PORT") or os.getenv("API_PORT", "8000"))

# Admin area token. If ADMIN_TOKEN is not set, a random token is generated
# once and saved in data/admin_token.txt.
import secrets as _secrets  # noqa: E402

# Optional read-only role for the dashboards. Empty means disabled.
VIEWER_TOKEN = os.getenv("VIEWER_TOKEN", "").strip()

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "").strip()
if not ADMIN_TOKEN:
    _token_file = ROOT / "data" / "admin_token.txt"
    try:
        _token_file.parent.mkdir(parents=True, exist_ok=True)
        if _token_file.exists():
            ADMIN_TOKEN = _token_file.read_text(encoding="utf-8").strip()
        else:
            ADMIN_TOKEN = _secrets.token_urlsafe(18)
            _token_file.write_text(ADMIN_TOKEN, encoding="utf-8")
    except OSError:
        ADMIN_TOKEN = _secrets.token_urlsafe(18)
