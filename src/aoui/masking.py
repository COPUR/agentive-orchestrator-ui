"""Zero-leak output masking serializer for AOUI (secrets, paths, PII, hostnames, ports, tracebacks)."""

from __future__ import annotations

import re
from typing import Any, Mapping

_SECRET_PATTERNS = (
    re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\btskey-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\b(?:cio|cgw|figd)_[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bATATT[A-Za-z0-9_=-]{20,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9._+/=-]{12,}"),
    re.compile(r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*\S+"),
)
_TRACEBACK_BLOCK_RE = re.compile(r"Traceback \(most recent call last\):(?:\n(?:[ \t]+.*)*)?")
_TRACE_FILE_LINE_RE = re.compile(r'File\s+["\'][^"\']+["\'],\s*line\s+\d+(?:,\s*in\s+\S+)?|\bline\s+\d+,\s*in\s+\S+')
_DSN_URI_RE = re.compile(
    r"\b(?:postgres(?:ql)?|mysql|redis|mongodb|amqp|http|https)://[^\s'\"`)\]},;]+",
    re.IGNORECASE,
)
_ABS_UNIX_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._:/-])/(?:home|Users|opt|var|etc|tmp|private|root|srv|mnt|media|usr/local|proc|sys)(?:/[^\s'\"`)\]},;]+)+"
)
_TILDE_PATH_RE = re.compile(r"(?<![A-Za-z0-9._-])~/[^\s'\"`)\]},;]+")
_WIN_PATH_RE = re.compile(r"\b[A-Za-z]:\\(?:[^\s'\"`)\]},;\\]+\\)*[^\s'\"`)\]},;\\]+")
_REL_PATH_RE = re.compile(r"(?<![A-Za-z0-9._-])\.\.?/[^\s'\"`)\]},;]+")
_EMAIL_OR_USER_HOST_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\b")
_HOST_PORT_RE = re.compile(
    r"\b(?:localhost|(?:\d{1,3}\.){3}\d{1,3}|[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+):\d{2,5}\b",
    re.IGNORECASE,
)
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_LOCAL_HOST_RE = re.compile(
    r"\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:local|internal|lan|corp|home\.arpa)\b", re.IGNORECASE
)
_LOGICAL_ROLE_RE = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")
_ALLOWED_ROLE_PREFIXES = ("owner", "viewer", "release-manager", "chief-", "platform-", "independent-", "ba-", "gate-")


def sanitize_text(text: str) -> str:
    """Scrub secrets, DSNs, tracebacks, host paths, personal emails, internal hosts, and ports."""
    out = str(text or "")
    out = _DSN_URI_RE.sub("[dsn-redacted]", out)
    for pat in _SECRET_PATTERNS:
        out = pat.sub("[redacted]", out)
    out = _TRACEBACK_BLOCK_RE.sub("[trace-redacted] ", out)
    out = _TRACE_FILE_LINE_RE.sub("[trace-redacted]", out)
    out = _ABS_UNIX_PATH_RE.sub("[path-redacted]", out)
    out = _TILDE_PATH_RE.sub("[path-redacted]", out)
    out = _WIN_PATH_RE.sub("[path-redacted]", out)
    out = _REL_PATH_RE.sub("[path-redacted]", out)
    out = _EMAIL_OR_USER_HOST_RE.sub("[redacted]", out)
    out = _HOST_PORT_RE.sub("[host-redacted]", out)
    out = _IPV4_RE.sub("[host-redacted]", out)
    out = _LOCAL_HOST_RE.sub("[host-redacted]", out)
    return out


def normalize_logical_role(actor: str) -> str:
    """Allow only logical role names; replace personal identifiers or emails with 'unassigned-role'."""
    raw = str(actor or "").strip().lower()
    if not raw or "@" in raw or "/" in raw or "\\" in raw or " " in raw:
        return "unassigned-role"
    if not _LOGICAL_ROLE_RE.match(raw):
        return "unassigned-role"
    if raw in ("owner", "viewer", "release-manager") or raw.startswith(_ALLOWED_ROLE_PREFIXES) or raw.endswith("-agent"):
        return raw
    return "unassigned-role"


def sanitize_payload(value: Any) -> Any:
    """Recursively sanitize any outbound DTO structure before JSON/HTML serialization."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, Mapping):
        clean: dict[str, Any] = {}
        for k, v in value.items():
            key = str(k)
            if key in ("actor", "role", "owning_role"):
                clean[key] = normalize_logical_role(str(v))
            else:
                clean[key] = sanitize_payload(v)
        return clean
    if isinstance(value, (list, tuple)):
        return [sanitize_payload(item) for item in value]
    return value
