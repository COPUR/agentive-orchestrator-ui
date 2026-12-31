"""Stateless HMAC-SHA256 session auth, PBKDF2 local user verification, and RBAC middleware for AOUI."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import pathlib
import secrets
import time
from typing import Any, Mapping

ALLOWED_ROLES = frozenset({"viewer", "release-manager", "owner"})
_PBKDF2_ITERS = 120_000


@dataclass(frozen=True)
class SessionPrincipal:
    """Authenticated stateless session principal."""

    actor: str
    role: str
    exp: int


def hash_password(password: str, *, salt_hex: str | None = None) -> str:
    """Derive a PBKDF2-SHA256 password hash string (no plaintext stored)."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERS)
    return f"pbkdf2_sha256${_PBKDF2_ITERS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored PBKDF2-SHA256 hash in constant time."""
    parts = str(stored_hash or "").split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iters = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return hmac.compare_digest(actual, expected)


def authenticate_user_file(user_file: str | pathlib.Path, username: str, password: str) -> SessionPrincipal | None:
    """Authenticate local username/password against externalized AUTH_USER_FILE."""
    if not user_file:
        return None
    p = pathlib.Path(user_file)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for entry in data.get("users") or []:
        if not isinstance(entry, Mapping):
            continue
        if str(entry.get("username") or "").strip() != username.strip():
            continue
        role = str(entry.get("role") or "").strip().lower()
        if role not in ALLOWED_ROLES:
            return None
        if verify_password(password, str(entry.get("password_hash") or "")):
            return SessionPrincipal(actor=role, role=role, exp=0)
    return None


def issue_session_token(*, role: str, actor: str, secret: bytes, ttl_s: int = 28800, now: float | None = None) -> str:
    """Issue a stateless HMAC-SHA256 signed session token."""
    clean_role = str(role or "").strip().lower()
    if clean_role not in ALLOWED_ROLES:
        raise ValueError(f"Unsupported role: {role!r}")
    now_ts = int(time.time() if now is None else now)
    payload = {"actor": str(actor or clean_role).strip().lower(), "role": clean_role, "exp": now_ts + int(ttl_s)}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = hmac.new(secret, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str, *, secret: bytes, now: float | None = None) -> SessionPrincipal | None:
    """Verify stateless HMAC-SHA256 token and expiry in constant time; fail closed on any error."""
    if not token or "." not in token or not secret:
        return None
    b64, sig = token.rsplit(".", 1)
    expected = hmac.new(secret, b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload: dict[str, Any] = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    role = str(payload.get("role") or "").strip().lower()
    exp = int(payload.get("exp") or 0)
    now_ts = int(time.time() if now is None else now)
    if role not in ALLOWED_ROLES or exp <= now_ts:
        return None
    return SessionPrincipal(actor=str(payload.get("actor") or role), role=role, exp=exp)


def extract_session_token(environ: Mapping[str, Any]) -> str:
    """Extract session token from Authorization: Bearer header or aoui_session cookie."""
    auth_hdr = str(environ.get("HTTP_AUTHORIZATION") or "").strip()
    if auth_hdr.lower().startswith("bearer "):
        return auth_hdr[7:].strip()
    cookie_hdr = str(environ.get("HTTP_COOKIE") or "")
    for part in cookie_hdr.split(";"):
        k, sep, v = part.strip().partition("=")
        if sep and k == "aoui_session":
            return v.strip()
    return ""


def evaluate_rbac(*, principal: SessionPrincipal | None, method: str, path: str) -> tuple[bool, int, str]:
    """Evaluate RBAC and Phase-1 read-only / no-gate-bypass policy."""
    if path == "/api/v1/gates/bypass":
        if principal is None:
            return False, 401, "UNAUTHORIZED"
        return False, 403, "GATE_BYPASS_FORBIDDEN"
    if principal is None:
        return False, 401, "UNAUTHORIZED"
    if method.upper() not in ("GET", "HEAD"):
        if path in (
            "/api/v1/ledger",
            "/api/v1/families",
            "/api/v1/onboarding",
            "/api/v1/portfolio",
            "/api/v1/portfolio/stream",
            "/api/v1/runs",
            "/api/v1/runs/drawer",
            "/api/v1/learning-returns",
        ):
            return False, 405, "METHOD_NOT_ALLOWED"
        return False, 403, "ACCESS_DENIED"
    return True, 200, "ALLOW"
