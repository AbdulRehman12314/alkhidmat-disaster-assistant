"""Small SQLite store for documents, audit log, unanswered questions and usage.

The chat index stays in data/vectors.db. This file holds the operational
metadata that the admin and IT dashboards show. SQLite is used because the
project has no database server yet; it can be replaced by PostgreSQL later.
"""
import hashlib
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import config

DB_PATH = config.ROOT / "data" / "app.db"
KB_DIR = config.KNOWLEDGE_DIR
ARCHIVE_DIR = KB_DIR / "archived"
BACKUP_DIR = config.ROOT / "data" / "backups"

ALLOWED_EXTENSIONS = {".txt", ".pdf", ".csv", ".json", ".html", ".htm", ".md"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                sha256 TEXT,
                size INTEGER DEFAULT 0,
                chunks INTEGER DEFAULT 0,
                version INTEGER DEFAULT 1,
                status TEXT DEFAULT 'indexed',
                uploaded_at TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                actor TEXT,
                action TEXT NOT NULL,
                detail TEXT,
                ip TEXT
            );
            CREATE TABLE IF NOT EXISTS unanswered (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                question TEXT NOT NULL,
                session_id TEXT,
                reason TEXT,
                resolved INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS usage_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                path TEXT,
                duration_ms INTEGER DEFAULT 0,
                ok INTEGER DEFAULT 1
            );
            """
        )


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def sync_documents() -> None:
    """Add knowledge_base files that are not in the database yet."""
    init_db()
    KB_DIR.mkdir(parents=True, exist_ok=True)
    files = [p for p in KB_DIR.iterdir()
             if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS]
    with _connect() as conn:
        known = {row["name"] for row in conn.execute("SELECT name FROM documents")}
        for path in files:
            if path.name in known:
                continue
            conn.execute(
                "INSERT INTO documents (name, sha256, size, status, uploaded_at, updated_at)"
                " VALUES (?, ?, ?, 'indexed', ?, ?)",
                (path.name, _sha256(path), path.stat().st_size, _now(), _now()),
            )


def list_documents() -> List[Dict[str, Any]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY name").fetchall()
    return [dict(row) for row in rows]


def save_upload(filename: str, data: bytes) -> Dict[str, Any]:
    """Write an uploaded file into knowledge_base and record a new version."""
    init_db()
    safe_name = Path(filename).name
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError(f"File type not allowed: {suffix or 'none'}")
    if not safe_name or safe_name.startswith("."):
        raise ValueError("Invalid file name")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("File is larger than 10 MB")
    if not data:
        raise ValueError("File is empty")

    KB_DIR.mkdir(parents=True, exist_ok=True)
    target = KB_DIR / safe_name
    target.write_bytes(data)
    digest = _sha256(target)
    with _connect() as conn:
        row = conn.execute("SELECT id, version FROM documents WHERE name = ?",
                           (safe_name,)).fetchone()
        if row:
            conn.execute(
                "UPDATE documents SET sha256=?, size=?, version=?, status='pending',"
                " updated_at=? WHERE id=?",
                (digest, len(data), row["version"] + 1, _now(), row["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO documents (name, sha256, size, version, status,"
                " uploaded_at, updated_at) VALUES (?, ?, ?, 1, 'pending', ?, ?)",
                (safe_name, digest, len(data), _now(), _now()),
            )
    return {"name": safe_name, "size": len(data), "sha256": digest}


def archive_document(name: str) -> bool:
    """Move a document out of the live knowledge base."""
    init_db()
    safe_name = Path(name).name
    source = KB_DIR / safe_name
    if not source.exists():
        return False
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    shutil.move(str(source), str(ARCHIVE_DIR / f"{stamp}-{safe_name}"))
    with _connect() as conn:
        conn.execute("DELETE FROM documents WHERE name = ?", (safe_name,))
    return True


def set_document_status(name: str, status: str, chunks: Optional[int] = None) -> None:
    with _connect() as conn:
        if chunks is None:
            conn.execute("UPDATE documents SET status=?, updated_at=? WHERE name=?",
                         (status, _now(), name))
        else:
            conn.execute(
                "UPDATE documents SET status=?, chunks=?, updated_at=? WHERE name=?",
                (status, chunks, _now(), name),
            )


def mark_all_indexed(chunks_by_file: Dict[str, int]) -> None:
    with _connect() as conn:
        for name, count in chunks_by_file.items():
            conn.execute(
                "UPDATE documents SET status='indexed', chunks=?, updated_at=? WHERE name=?",
                (count, _now(), name),
            )
        conn.execute("UPDATE documents SET status='indexed' WHERE status='pending'")


# ------------------------------------------------------------------- audit
def log_audit(action: str, detail: str = "", actor: str = "admin", ip: str = "") -> None:
    init_db()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO audit_log (ts, actor, action, detail, ip) VALUES (?, ?, ?, ?, ?)",
            (_now(), actor, action, detail[:500], ip),
        )


def list_audit(limit: int = 100) -> List[Dict[str, Any]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
                            (limit,)).fetchall()
    return [dict(row) for row in rows]


# ------------------------------------------------------- unanswered questions
def record_unanswered(question: str, session_id: str = "", reason: str = "") -> None:
    init_db()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO unanswered (ts, question, session_id, reason) VALUES (?, ?, ?, ?)",
            (_now(), question[:500], session_id[:64], reason[:200]),
        )


def list_unanswered(limit: int = 100) -> List[Dict[str, Any]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM unanswered WHERE resolved = 0 ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
    return [dict(row) for row in rows]


def resolve_unanswered(item_id: int) -> bool:
    init_db()
    with _connect() as conn:
        cur = conn.execute("UPDATE unanswered SET resolved = 1 WHERE id = ?", (item_id,))
    return cur.rowcount > 0


# -------------------------------------------------------------------- usage
def record_usage(path: str, duration_ms: int, ok: bool = True) -> None:
    init_db()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO usage_events (ts, path, duration_ms, ok) VALUES (?, ?, ?, ?)",
            (_now(), path, int(duration_ms), 1 if ok else 0),
        )
        # Keep the table small: one week of events.
        conn.execute(
            "DELETE FROM usage_events WHERE ts < datetime('now', '-7 days')")


def usage_stats() -> Dict[str, Any]:
    init_db()
    with _connect() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM usage_events").fetchone()["n"]
        today = conn.execute(
            "SELECT COUNT(*) AS n FROM usage_events WHERE date(ts) = date('now')"
        ).fetchone()["n"]
        avg = conn.execute(
            "SELECT AVG(duration_ms) AS a FROM usage_events").fetchone()["a"] or 0
        slow = conn.execute(
            "SELECT COUNT(*) AS n FROM usage_events WHERE duration_ms > 20000"
        ).fetchone()["n"]
        errors = conn.execute(
            "SELECT COUNT(*) AS n FROM usage_events WHERE ok = 0").fetchone()["n"]
        by_path = conn.execute(
            "SELECT path, COUNT(*) AS n FROM usage_events GROUP BY path"
        ).fetchall()
        unanswered = conn.execute(
            "SELECT COUNT(*) AS n FROM unanswered WHERE resolved = 0").fetchone()["n"]
    return {
        "requests_total": total,
        "requests_today": today,
        "avg_response_ms": round(avg),
        "slow_requests": slow,
        "failed_requests": errors,
        "unanswered_open": unanswered,
        "by_path": {row["path"]: row["n"] for row in by_path},
    }


# ------------------------------------------------------------------ backups
def create_backup() -> Dict[str, Any]:
    """Copy the index, database and knowledge base into a timestamped folder."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = BACKUP_DIR / stamp
    target.mkdir(parents=True, exist_ok=True)
    if config.VECTOR_DB_PATH.exists():
        shutil.copy2(config.VECTOR_DB_PATH, target / "vectors.db")
    if DB_PATH.exists():
        shutil.copy2(DB_PATH, target / "app.db")
    kb_target = target / "knowledge_base"
    kb_target.mkdir(exist_ok=True)
    for path in KB_DIR.glob("*"):
        if path.is_file():
            shutil.copy2(path, kb_target / path.name)
    return {"backup": stamp, "path": str(target)}


def last_backup() -> Optional[str]:
    if not BACKUP_DIR.exists():
        return None
    folders = sorted((p for p in BACKUP_DIR.iterdir() if p.is_dir()), reverse=True)
    return folders[0].name if folders else None


def database_status() -> Dict[str, Any]:
    return {
        "app_db": str(DB_PATH),
        "app_db_mb": round(DB_PATH.stat().st_size / 1024 / 1024, 3) if DB_PATH.exists() else 0,
        "vector_db": str(config.VECTOR_DB_PATH),
        "vector_db_mb": round(config.VECTOR_DB_PATH.stat().st_size / 1024 / 1024, 3)
        if config.VECTOR_DB_PATH.exists() else 0,
        "last_backup": last_backup(),
    }
