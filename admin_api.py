"""Admin and monitoring API.

All /api/admin/* routes need the X-Admin-Token header (see security.py).
/api/status is public but contains no secrets, so the IT dashboard can
poll it and a load balancer can check it.
"""
import logging
import time
from pathlib import Path

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

import config
import rag_engine
import security
import storage
from security import require_admin, require_viewer

router = APIRouter()
logger = logging.getLogger("alkhidmat.admin")

START_TIME = time.time()


def _ip(request: Request) -> str:
    return request.client.host if request and request.client else "unknown"


@router.post("/api/admin/login")
def admin_login(request: Request, x_admin_token: str = Header(default="")):
    ip = _ip(request)
    security.check_login_limit(ip)
    role = security.role_for(x_admin_token)
    if not role:
        security.note_login_failure(ip)
        raise HTTPException(status_code=401, detail="Invalid token")
    storage.log_audit("login", f"role={role}", actor=role, ip=ip)
    return {"ok": True, "role": role}


@router.get("/api/admin/documents")
def documents(admin: str = Depends(require_viewer)):
    storage.sync_documents()
    return {"documents": storage.list_documents()}


@router.post("/api/admin/documents")
async def upload_document(request: Request, file: UploadFile = File(...),
                          admin: str = Depends(require_admin)):
    try:
        data = await file.read()
        saved = storage.save_upload(file.filename or "", data)
    except ValueError as exc:
        storage.log_audit("upload_rejected", f"{file.filename}: {exc}", ip=_ip(request))
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        count = rag_engine.rebuild_index()
        counts = rag_engine.index_summary()
        storage.mark_all_indexed(counts)
        this_file = counts.get(saved["name"], 0)
        warning = ""
        if not this_file:
            # Example: a scanned PDF with no text layer.
            storage.set_document_status(saved["name"], "no_text", 0)
            warning = ("This file has no readable text, so the chat cannot use it. "
                       "Save the PDF with a text layer, or upload a TXT or CSV version.")
            storage.log_audit("upload_no_text", f"{saved['name']} ({saved['size']} bytes)",
                              actor=admin, ip=_ip(request))
        else:
            storage.set_document_status(saved["name"], "indexed", this_file)
        storage.log_audit("upload", f"{saved['name']} ({saved['size']} bytes), index={count}",
                          actor=admin, ip=_ip(request))
        return {"ok": True, "name": saved["name"], "chunks_total": count,
                "chunks_this_file": this_file, "warning": warning}
    except Exception as exc:
        storage.set_document_status(saved["name"], "error")
        storage.log_audit("reindex_failed", f"{saved['name']}: {exc}", ip=_ip(request))
        logger.exception("Reindex failed after upload")
        raise HTTPException(status_code=500, detail=f"Uploaded, but indexing failed: {exc}")


@router.delete("/api/admin/documents/{name}")
def archive_document(name: str, request: Request, admin: str = Depends(require_admin)):
    if not storage.archive_document(name):
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        count = rag_engine.rebuild_index()
        storage.mark_all_indexed(rag_engine.index_summary())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Archived, but reindex failed: {exc}")
    storage.log_audit("archive", f"{name}, index={count}", actor=admin, ip=_ip(request))
    return {"ok": True, "chunks_total": count}


@router.post("/api/admin/reindex")
def reindex(request: Request, admin: str = Depends(require_admin)):
    started = time.time()
    try:
        count = rag_engine.rebuild_index()
        counts = rag_engine.index_summary()
        storage.mark_all_indexed(counts)
    except Exception as exc:
        storage.log_audit("reindex_failed", str(exc), ip=_ip(request))
        raise HTTPException(status_code=500, detail=f"Reindex failed: {exc}")
    duration = round(time.time() - started, 1)
    storage.log_audit("reindex", f"{count} chunks in {duration}s", actor=admin, ip=_ip(request))
    return {"ok": True, "chunks_total": count, "seconds": duration}


@router.get("/api/admin/unanswered")
def unanswered(admin: str = Depends(require_viewer)):
    return {"unanswered": storage.list_unanswered()}


@router.post("/api/admin/unanswered/{item_id}/resolve")
def resolve(item_id: int, request: Request, admin: str = Depends(require_admin)):
    if not storage.resolve_unanswered(item_id):
        raise HTTPException(status_code=404, detail="Item not found")
    storage.log_audit("unanswered_resolved", f"id={item_id}", actor=admin, ip=_ip(request))
    return {"ok": True}


@router.get("/api/admin/audit")
def audit(admin: str = Depends(require_viewer)):
    return {"audit": storage.list_audit(200)}


@router.get("/api/admin/stats")
def admin_stats(admin: str = Depends(require_viewer)):
    return {
        "usage": storage.usage_stats(),
        "database": storage.database_status(),
        "index_chunks": sum(rag_engine.index_summary().values()),
        "uptime_seconds": int(time.time() - START_TIME),
    }


@router.post("/api/admin/backup")
def backup(request: Request, admin: str = Depends(require_admin)):
    try:
        result = storage.create_backup()
    except Exception as exc:
        storage.log_audit("backup_failed", str(exc), ip=_ip(request))
        raise HTTPException(status_code=500, detail=f"Backup failed: {exc}")
    storage.log_audit("backup", result["backup"], actor=admin, ip=_ip(request))
    return {"ok": True, **result}


@router.get("/api/status")
def status():
    """Public, secret-free health data for the IT dashboard."""
    summary = rag_engine.index_summary()
    chunks = sum(summary.values())
    usage = storage.usage_stats()
    db = storage.database_status()
    doc_count = 0
    try:
        doc_count = len(storage.list_documents())
    except Exception:
        logger.exception("Could not read documents")
    healthy = config.VECTOR_DB_PATH.exists() and chunks > 0
    payload = {
        "status": "ok" if healthy else "degraded",
        "uptime_seconds": int(time.time() - START_TIME),
        "index": {"built": config.VECTOR_DB_PATH.exists(), "chunks": chunks,
                  "files": len(summary)},
        "documents": doc_count,
        "llm": {"model": config.LLM_MODEL,
                "gemini_key": bool(config.GEMINI_API_KEY),
                "groq_key": bool(config.GROQ_API_KEY)},
        "usage": usage,
        "database": db,
    }
    return JSONResponse(payload, status_code=200 if healthy else 503)


@router.get("/admin")
def admin_page():
    return _file("admin.html")


@router.get("/status")
def status_page():
    return _file("status.html")


def _file(name: str):
    from fastapi.responses import FileResponse
    path = Path(config.ROOT) / "ui" / name
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return FileResponse(path)
