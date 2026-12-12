"""Admin authentication and input checks.

The admin area uses one shared token from the .env file (ADMIN_TOKEN).
That is enough for an internal server. Replace it with SSO or a user table
before the tool is opened to a wider group.
"""
import logging
import secrets

from fastapi import Header, HTTPException

import config

logger = logging.getLogger("alkhidmat.security")


def admin_token() -> str:
    token = getattr(config, "ADMIN_TOKEN", "") or ""
    return token


def require_admin(x_admin_token: str = Header(default="")) -> str:
    """FastAPI dependency: reject requests without the correct admin token."""
    expected = admin_token()
    if not expected:
        raise HTTPException(status_code=503,
                            detail="Admin access is not configured. Set ADMIN_TOKEN in .env.")
    given = (x_admin_token or "").strip()
    if not given or not secrets.compare_digest(given, expected):
        raise HTTPException(status_code=401, detail="Invalid admin token")
    return "admin"
