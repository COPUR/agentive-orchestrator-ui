"""Twelve-Factor single configuration loader for AOUI (stdlib only, fail-closed)."""

from __future__ import annotations

from dataclasses import dataclass
import os
import pathlib
from typing import Mapping

MAX_STATEMENT_TIMEOUT_MS = 2000
ALLOWED_READONLY_ROLES = frozenset({"aoui_ro", "readonly", "ro_reader"})
ALLOWED_AUTH_MODES = frozenset({"local", "oidc"})


@dataclass(frozen=True)
class AouiConfig:
    """Validated runtime settings for the stateless AOUI web server."""

    host: str
    port: int
    base_url: str
    readonly_role: str
    statement_timeout_ms: int
    ledger_path: str
    auth_user_file: str
    session_secret: bytes
    session_ttl_s: int
    auth_mode: str = "local"
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_role_claim: str = "roles"


def _load_session_secret(source: Mapping[str, str]) -> bytes:
    direct = str(source.get("AOUI_SESSION_SECRET") or "").strip()
    if direct:
        return direct.encode("utf-8")
    sec_file = str(source.get("AOUI_SESSION_SECRET_FILE") or "").strip()
    if sec_file:
        p = pathlib.Path(sec_file)
        if p.is_file():
            val = p.read_text(encoding="utf-8").strip()
            if val:
                return val.encode("utf-8")
    raise ValueError("AOUI session secret must be configured via AOUI_SESSION_SECRET or AOUI_SESSION_SECRET_FILE")


def load_config(env: Mapping[str, str] | None = None) -> AouiConfig:
    """Load and validate Twelve-Factor AOUI configuration from environment variables."""
    source = os.environ if env is None else env
    host = str(source.get("AOUI_HOST") or "127.0.0.1").strip()
    port = int(str(source.get("AOUI_PORT") or "8080").strip())
    if port < 0 or port > 65535:
        raise ValueError(f"AOUI_PORT out of range: {port}")

    readonly_role = str(source.get("AOUI_READONLY_ROLE") or "aoui_ro").strip().lower()
    if readonly_role not in ALLOWED_READONLY_ROLES:
        raise ValueError(f"AOUI_READONLY_ROLE must be a read-only role ({sorted(ALLOWED_READONLY_ROLES)})")

    timeout_ms = int(str(source.get("AOUI_STATEMENT_TIMEOUT_MS") or "2000").strip())
    if timeout_ms <= 0 or timeout_ms > MAX_STATEMENT_TIMEOUT_MS:
        raise ValueError(f"AOUI_STATEMENT_TIMEOUT_MS statement timeout must be 1..{MAX_STATEMENT_TIMEOUT_MS}ms")

    ttl_s = int(str(source.get("AOUI_SESSION_TTL_S") or "28800").strip())
    if ttl_s <= 0:
        raise ValueError("AOUI_SESSION_TTL_S must be positive")

    session_secret = _load_session_secret(source)
    if len(session_secret) < 16:
        raise ValueError("AOUI session secret must be at least 16 bytes")

    base_url = str(source.get("AOUI_BASE_URL") or f"http://{host}:{port}").strip().rstrip("/")
    ledger_path = str(source.get("AOUI_LEDGER_PATH") or "").strip()
    auth_user_file = str(source.get("AOUI_AUTH_USER_FILE") or "").strip()

    auth_mode = str(source.get("AOUI_AUTH_MODE") or "local").strip().lower()
    if auth_mode not in ALLOWED_AUTH_MODES:
        raise ValueError(f"AOUI_AUTH_MODE must be one of {sorted(ALLOWED_AUTH_MODES)}, got {auth_mode!r}")
    oidc_issuer = str(source.get("AOUI_OIDC_ISSUER") or "").strip()
    oidc_audience = str(source.get("AOUI_OIDC_AUDIENCE") or "").strip()
    oidc_role_claim = str(source.get("AOUI_OIDC_ROLE_CLAIM") or "roles").strip() or "roles"
    if auth_mode == "oidc" and (not oidc_issuer or not oidc_audience):
        raise ValueError("AOUI_OIDC_ISSUER and AOUI_OIDC_AUDIENCE are required when AOUI_AUTH_MODE=oidc")

    return AouiConfig(
        host=host,
        port=port,
        base_url=base_url,
        readonly_role=readonly_role,
        statement_timeout_ms=timeout_ms,
        ledger_path=ledger_path,
        auth_user_file=auth_user_file,
        session_secret=session_secret,
        session_ttl_s=ttl_s,
        auth_mode=auth_mode,
        oidc_issuer=oidc_issuer,
        oidc_audience=oidc_audience,
        oidc_role_claim=oidc_role_claim,
    )
