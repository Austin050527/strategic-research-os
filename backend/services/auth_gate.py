"""Optional Cloud Access Passcode Gate & Cloud-Mode Security Hardening.

- When SROS_ACCESS_CODE is unset/empty (default local desktop use): zero friction, no login screen.
- When SROS_ACCESS_CODE is set (public cloud deployment): all /api/v4/* data/agent endpoints require
  an HttpOnly HMAC-SHA256 signed session cookie (or X-SROS-Access-Code header), protecting the
  DeepSeek API budget and confirmed strategic conclusions from unauthorized public access.
- When SROS_CLOUD_MODE=1: disables overwriting server .env from the web UI (secrets managed via cloud env vars).
"""

from __future__ import annotations

import hashlib
import hmac
import os

COOKIE_NAME = "sros_session"
PUBLIC_API_PATHS = {
    "/api/v4/health",
    "/api/v4/auth/status",
    "/api/v4/auth/unlock",
    "/api/v4/auth/logout",
}


def get_access_code() -> str:
    return (os.getenv("SROS_ACCESS_CODE") or "").strip()


def is_auth_required() -> bool:
    return bool(get_access_code())


def is_cloud_mode() -> bool:
    return (os.getenv("SROS_CLOUD_MODE") or "").strip().lower() in ("1", "true", "yes", "on")


def _signing_key() -> bytes:
    secret = (os.getenv("SROS_SESSION_SECRET") or "").strip()
    if not secret:
        secret = f"sros-v42-gate::{get_access_code()}"
    return secret.encode("utf-8")


def make_session_token() -> str:
    code = get_access_code()
    return hmac.new(_signing_key(), f"authorized::{code}".encode("utf-8"), hashlib.sha256).hexdigest()


def check_access_code(candidate: str) -> bool:
    expected = get_access_code()
    if not expected:
        return True
    return hmac.compare_digest((candidate or "").strip(), expected)


def verify_session_token(token: str | None) -> bool:
    if not is_auth_required():
        return True
    if not token:
        return False
    return hmac.compare_digest(token.strip(), make_session_token())
