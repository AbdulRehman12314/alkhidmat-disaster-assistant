"""Admin authentication, roles and input checks.

Two shared tokens give two roles:
  ADMIN_TOKEN   -> "admin": read and write (upload, reindex, backup, resolve)
  VIEWER_TOKEN  -> "viewer": read only (documents, audit, stats, unanswered)

The viewer token is optional. If it is not set, only the admin token works.
This is enough for a small internal team. Replace it with one account per
person (SSO or a user table) before the tool is opened to a wider group.
"""
import logging
import secrets
import time

from fastapi import Header, HTTPException

import config

logger = logging.getLogger("alkhidmat.security")

# Failed admin logins per IP: 10 failures in 10 minutes locks that IP out.
_FAIL_WINDOW = 600
_FAIL_LIMIT = 10
_failures = {}


def admin_token() -> str:
    return getattr(config, "ADMIN_TOKEN", "") or ""


def viewer_token() -> str:
    return getattr(config, "VIEWER_TOKEN", "") or ""


def check_login_limit(ip: str) -> None:
    now = time.time()
    recent = [t for t in _failures.get(ip, []) if now - t < _FAIL_WINDOW]
    _failures[ip] = recent
    if len(recent) >= _FAIL_LIMIT:
        raise HTTPException(status_code=429,
                            detail="Too many failed logins. Try again later.")


def note_login_failure(ip: str) -> None:
    _failures.setdefault(ip, []).append(time.time())
    logger.warning("Failed admin login from %s", ip)


def role_for(token: str) -> str:
    """Return 'admin', 'viewer' or '' for a given token (constant-time compare)."""
    given = (token or "").strip()
    if not given:
        return ""
    expected_admin = admin_token()
    if expected_admin and secrets.compare_digest(given, expected_admin):
        return "admin"
    expected_viewer = viewer_token()
    if expected_viewer and secrets.compare_digest(given, expected_viewer):
        return "viewer"
    return ""


def require_admin(x_admin_token: str = Header(default="")) -> str:
    """FastAPI dependency: write access. Rejects requests without admin rights."""
    expected = admin_token()
    if not expected:
        raise HTTPException(status_code=503,
                            detail="Admin access is not configured. Set ADMIN_TOKEN in .env.")
    role = role_for(x_admin_token)
    if role != "admin":
        if role == "viewer":
            raise HTTPException(status_code=403, detail="This action needs the admin role")
        raise HTTPException(status_code=401, detail="Invalid admin token")
    return role


def require_viewer(x_admin_token: str = Header(default="")) -> str:
    """FastAPI dependency: read access. Admin or viewer token is accepted."""
    expected = admin_token()
    if not expected:
        raise HTTPException(status_code=503,
                            detail="Admin access is not configured. Set ADMIN_TOKEN in .env.")
    role = role_for(x_admin_token)
    if not role:
        raise HTTPException(status_code=401, detail="Invalid token")
    return role
