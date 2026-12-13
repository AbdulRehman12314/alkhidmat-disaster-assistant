"""FastAPI backend for the Alkhidmat Disaster Management assistant.

Public:
  GET  /              -> chat page (ui/chat.html)
  GET  /widget.js     -> embeddable widget script
  GET  /health        -> simple status
  GET  /api/status    -> detailed IT status (no secrets)
  POST /chat          -> {"message": "..."} -> {"answer", "sources", "chunks", "images"}
  /static/*           -> logos and images

Admin (needs X-Admin-Token):
  GET  /admin         -> admin dashboard (ui/admin.html)
  GET  /status        -> IT monitoring page (ui/status.html)
  /api/admin/*        -> document, audit, backup and stats routes
"""
import logging
import logging.handlers
import os
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import admin_api
import config
import rag_engine
import security
import storage

# ------------------------------------------------------------------ logging
LOG_DIR = ROOT / "data"
LOG_DIR.mkdir(parents=True, exist_ok=True)
handler = logging.handlers.RotatingFileHandler(
    LOG_DIR / "app.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
logging.basicConfig(level=logging.INFO, handlers=[handler, logging.StreamHandler()])
logger = logging.getLogger("alkhidmat.server")

storage.init_db()
storage.sync_documents()

app = FastAPI(title="Alkhidmat Disaster Management Assistant API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(admin_api.router)
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

RATE_LIMIT = config.RATE_LIMIT_PER_HOUR
RATE_WINDOW = 3600
_request_log = defaultdict(deque)


def _client_ip(request: Request) -> str:
    """Real client IP. Behind Nginx the socket address is the proxy, so the
    first X-Forwarded-For value is used. Do not expose the app directly."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request and request.client else "unknown"


def _rate_limited(client_ip: str) -> bool:
    now = time.time()
    dq = _request_log[client_ip]
    while dq and now - dq[0] > RATE_WINDOW:
        dq.popleft()
    if len(dq) >= RATE_LIMIT:
        return True
    dq.append(now)
    return False


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    debug: bool = False


@app.middleware("http")
async def log_requests(request: Request, call_next):
    if request.url.path.startswith("/static"):
        return await call_next(request)
    started = time.time()
    response = await call_next(request)
    duration_ms = int((time.time() - started) * 1000)
    logger.info("%s %s -> %s in %d ms", request.method, request.url.path,
                response.status_code, duration_ms)
    return response


@app.get("/health")
def health():
    # No file paths and no secrets: this route is public.
    return {
        "status": "ok",
        "index_built": config.VECTOR_DB_PATH.exists(),
        "llm_configured": bool(config.LLM_MODEL),
    }


@app.post("/chat")
def chat(req: ChatRequest, request: Request, x_admin_token: str = Header(default="")):
    if not req.message.strip():
        return JSONResponse({"error": "empty message"}, status_code=400)
    if len(req.message) > 2000:
        return JSONResponse({"error": "message too long"}, status_code=400)

    client_ip = _client_ip(request)
    if _rate_limited(client_ip):
        return {
            "answer": ("You've reached the chat limit for now. Please try again later — or "
                       "reach Alkhidmat directly: 📞 (021) 111-503-504 | "
                       "✉️ info@alkhidmat.org"),
            "sources": [], "chunks": [], "images": [],
        }

    # Retrieved chunks and pipeline details are staff-only.
    is_staff = security.role_for(x_admin_token) in ("admin", "viewer")
    if req.debug and not is_staff:
        return JSONResponse({"error": "Debug data needs an admin or viewer token"},
                            status_code=401)

    started = time.time()
    session_id = (req.session_id or client_ip or "default")[:64]
    try:
        result = rag_engine.ask(req.message.strip(), session_id=session_id,
                                debug=req.debug)
    except Exception as exc:
        logger.exception("Chat failed")
        storage.record_usage("error", int((time.time() - started) * 1000), ok=False)
        return JSONResponse({"error": str(exc)}, status_code=500)

    duration_ms = int((time.time() - started) * 1000)
    storage.record_usage("chat", duration_ms, ok=True)
    if result.pop("unanswered", False):
        storage.record_unanswered(req.message.strip(), session_id, "no verified evidence")
    if not req.debug:
        result.pop("chunks", None)
    return result


@app.get("/")
def chat_page():
    return FileResponse(ROOT / "ui" / "chat.html")


@app.get("/widget.js")
def widget():
    return FileResponse(ROOT / "ui" / "widget.js", media_type="application/javascript")


@app.get("/debug")
def debug_page():
    return FileResponse(ROOT / "ui" / "debug.html")


if __name__ == "__main__":
    import uvicorn
    logger.info("Admin token file: %s", ROOT / "data" / "admin_token.txt")
    uvicorn.run("server:app", host=config.API_HOST, port=config.API_PORT, reload=False)
