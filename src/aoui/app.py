"""Stateless WSGI web skeleton for Agentive Orchestrator UI (AOUI-2/AOUI-3 foundation)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import html
import json
import secrets
import sys
import urllib.parse
from typing import Any, Callable, Mapping

from .auth import (
    SessionPrincipal,
    authenticate_user_file,
    evaluate_rbac,
    extract_session_token,
    issue_session_token,
    verify_session_token,
)
from .config import AouiConfig
from .ledger_adapter import JsonlReadOnlyLedgerAdapter, ReadOnlyLedgerAdapter
from .masking import sanitize_payload, sanitize_text
from .onboarding_registry import OnboardingRegistry, default_aoui_registry
from .portfolio_health import (
    InMemoryPortfolioHealthProvider,
    PortfolioHealthProvider,
    format_portfolio_sse,
    render_portfolio_sections_html,
)
from .run_ledger import (
    InMemoryRunLedgerProvider,
    RunLedgerProvider,
    render_run_ledger_sections_html,
)


def _new_corr_id() -> str:
    return f"CORR-{secrets.token_hex(4).upper()}"


def _default_audit_sink(event: dict[str, Any]) -> None:
    print(json.dumps(event, sort_keys=True), file=sys.stdout, flush=True)


def _render_login_html(error_msg: str = "") -> bytes:
    err_block = f'<p role="alert">{html.escape(error_msg)}</p>' if error_msg else ""
    doc = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Agentive Orchestrator UI - Sign In</title>"
        "<style>:root{color-scheme:light dark}body{font-family:system-ui,sans-serif;max-width:420px;margin:48px auto;padding:16px}"
        "input,button{display:block;width:100%;margin:8px 0;padding:8px}</style></head>"
        "<body><main><h1>Agentive Orchestrator UI</h1><p>Read-only delivery workspace</p>"
        f"{err_block}"
        "<form method='post' action='/auth/login'>"
        "<label>Role user<input name='username' required></label>"
        "<label>Password<input name='password' type='password' required></label>"
        "<button type='submit'>Sign in</button></form></main></body></html>"
    )
    return doc.encode("utf-8")


def _render_portfolio_html(
    principal: SessionPrincipal,
    rows: list[dict[str, Any]],
    portfolio_snapshot: dict[str, Any] | None = None,
    run_ledger_html: str = "",
) -> bytes:
    tr_items = []
    for r in rows:
        tr_items.append(
            "<tr>"
            f"<td>{html.escape(str(r.get('family', '')))}</td>"
            f"<td>{html.escape(str(r.get('card_key', '')))}</td>"
            f"<td>{html.escape(str(r.get('stage', '')))}</td>"
            f"<td>{html.escape(str(r.get('gate_a', '')))}</td>"
            f"<td>{html.escape(str(r.get('gate_b', '')))}</td>"
            f"<td>{html.escape(str(r.get('actor', '')))}</td>"
            f"<td>{html.escape(str(r.get('summary', '')))}</td>"
            "</tr>"
        )
    tbody = "".join(tr_items) or "<tr><td colspan='7'>No delivery rows available</td></tr>"
    portfolio_block = render_portfolio_sections_html(portfolio_snapshot) if portfolio_snapshot else ""
    doc = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Agentive Orchestrator UI</title>"
        "<style>:root{color-scheme:light dark}body{font-family:system-ui,sans-serif;margin:16px}"
        "table{border-collapse:collapse;width:100%;margin-bottom:16px}th,td{border:1px solid #888;padding:6px 8px;text-align:left}</style></head>"
        f"<body><header><h1>Agentive Orchestrator UI</h1><p>Mode: read-only | Role: {html.escape(principal.role)}</p></header>"
        f"<main>{portfolio_block}{run_ledger_html}<section aria-label='Delivery Ledger'><table><thead>"
        "<tr><th>Family</th><th>Card</th><th>Stage</th><th>Gate A</th><th>Gate B</th><th>Role</th><th>Summary</th></tr>"
        f"</thead><tbody>{tbody}</tbody></table></section></main></body></html>"
    )
    return doc.encode("utf-8")


def create_app(
    cfg: AouiConfig,
    *,
    adapter: ReadOnlyLedgerAdapter | None = None,
    onboarding: OnboardingRegistry | None = None,
    portfolio_provider: PortfolioHealthProvider | None = None,
    run_ledger_provider: RunLedgerProvider | None = None,
    audit_sink: Callable[[dict[str, Any]], Any] | None = None,
):
    """Create the stateless WSGI application bound to a read-only ledger adapter."""
    ro_adapter: ReadOnlyLedgerAdapter = adapter or JsonlReadOnlyLedgerAdapter(cfg.ledger_path)
    ro_onboarding: OnboardingRegistry = onboarding or default_aoui_registry()
    ro_portfolio: PortfolioHealthProvider = portfolio_provider or InMemoryPortfolioHealthProvider()
    ro_runs: RunLedgerProvider = run_ledger_provider or InMemoryRunLedgerProvider()
    emit_audit = audit_sink or _default_audit_sink

    def _audit(corr_id: str, role: str, method: str, path: str, status: int, verdict: str) -> None:
        emit_audit(
            {
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "correlation_id": corr_id,
                "role": role,
                "method": method,
                "path": path,
                "status": status,
                "verdict": verdict,
            }
        )

    def _json_response(start_response, status_code: int, payload: Mapping[str, Any], *, extra_headers: list[tuple[str, str]] | None = None) -> list[bytes]:
        reasons = {200: "OK", 304: "Not Modified", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed", 503: "Service Unavailable"}
        raw = json.dumps(sanitize_payload(dict(payload)), sort_keys=True).encode("utf-8")
        headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            *(extra_headers or []),
        ]
        start_response(f"{status_code} {reasons.get(status_code, 'OK')}", headers)
        return [raw]

    def app(environ: Mapping[str, Any], start_response):
        method = str(environ.get("REQUEST_METHOD") or "GET").upper()
        path = str(environ.get("PATH_INFO") or "/")
        query = urllib.parse.parse_qs(str(environ.get("QUERY_STRING") or ""))
        corr_id = _new_corr_id()

        if path == "/healthz" and method == "GET":
            try:
                health = ro_adapter.health().to_dict()
            except Exception:
                health = {"ok": False, "mode": "read-only", "detail": "adapter unavailable"}
            return _json_response(start_response, 200, {"status": "ok", "read_only": True, "adapter": health})

        if path == "/login" and method == "GET":
            body = _render_login_html()
            start_response("200 OK", [("Content-Type", "text/html; charset=utf-8"), ("X-Content-Type-Options", "nosniff")])
            return [body]

        if path == "/auth/login" and method == "POST":
            length = int(str(environ.get("CONTENT_LENGTH") or "0") or "0")
            raw_body = environ["wsgi.input"].read(length).decode("utf-8", errors="replace") if length > 0 else ""
            form = urllib.parse.parse_qs(raw_body)
            username = (form.get("username") or [""])[0]
            password = (form.get("password") or [""])[0]
            principal = authenticate_user_file(cfg.auth_user_file, username, password)
            if principal is None:
                _audit(corr_id, "anonymous", method, path, 401, "LOGIN_FAILED")
                body = _render_login_html("Invalid credentials")
                start_response("401 Unauthorized", [("Content-Type", "text/html; charset=utf-8")])
                return [body]
            token = issue_session_token(
                role=principal.role, actor=principal.actor, secret=cfg.session_secret, ttl_s=cfg.session_ttl_s
            )
            _audit(corr_id, principal.role, method, path, 302, "LOGIN_OK")
            start_response(
                "302 Found",
                [
                    ("Location", "/"),
                    ("Set-Cookie", f"aoui_session={token}; Path=/; HttpOnly; SameSite=Lax"),
                ],
            )
            return [b""]

        raw_token = extract_session_token(environ)
        principal = verify_session_token(raw_token, secret=cfg.session_secret)

        if path == "/" and method == "GET":
            if principal is None:
                _audit(corr_id, "anonymous", method, path, 302, "REDIRECT_LOGIN")
                start_response("302 Found", [("Location", "/login")])
                return [b""]
            try:
                rows = [r.to_masked_dict() for r in ro_adapter.list_delivery_rows()]
                p_snap = ro_portfolio.snapshot()
                lr_only = (query.get("filter") or [""])[0].strip().lower() == "learning-returns"
                selected_card = (query.get("selected_card") or [""])[0].strip()
                run_rows = ro_runs.list_runs(learning_returns_only=lr_only)
                drawer = ro_runs.get_evidence_drawer(selected_card) if selected_card else None
                learning_returns = ro_runs.list_learning_returns()
                rl_html = render_run_ledger_sections_html(
                    run_rows,
                    selected_drawer=drawer,
                    learning_returns=learning_returns,
                )
            except Exception:
                _audit(corr_id, principal.role, method, path, 503, "STORE_UNAVAILABLE")
                return _json_response(start_response, 503, {"error": "STORE_UNAVAILABLE", "correlation_id": corr_id})
            body = _render_portfolio_html(principal, rows, p_snap, rl_html)
            start_response("200 OK", [("Content-Type", "text/html; charset=utf-8"), ("X-Content-Type-Options", "nosniff")])
            return [body]

        allowed, status_code, verdict = evaluate_rbac(principal=principal, method=method, path=path)
        role_label = principal.role if principal else "anonymous"
        if not allowed:
            _audit(corr_id, role_label, method, path, status_code, verdict)
            return _json_response(start_response, status_code, {"error": verdict, "correlation_id": corr_id})

        try:
            if path == "/api/v1/ledger":
                fam = (query.get("family") or [None])[0]
                rows = [r.to_masked_dict() for r in ro_adapter.list_delivery_rows(family=fam)]
                payload = {"read_only": True, "rows": rows}
                raw = json.dumps(sanitize_payload(payload), sort_keys=True).encode("utf-8")
                etag = f'"{hashlib.sha256(raw).hexdigest()[:16]}"'
                if str(environ.get("HTTP_IF_NONE_MATCH") or "").strip() == etag:
                    start_response("304 Not Modified", [("ETag", etag)])
                    return [b""]
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                return _json_response(start_response, 200, payload, extra_headers=[("ETag", etag)])

            if path == "/api/v1/families":
                fams = [f.to_dict() for f in ro_adapter.list_families()]
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                return _json_response(start_response, 200, {"read_only": True, "families": fams})

            if path == "/api/v1/onboarding":
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                return _json_response(
                    start_response,
                    200,
                    {
                        "read_only": True,
                        "families": ro_onboarding.list_families(),
                        "public_sync_queue": ro_onboarding.list_public_sync_queue(),
                    },
                )

            if path == "/api/v1/portfolio":
                snap = ro_portfolio.snapshot()
                raw = json.dumps(sanitize_payload(snap), sort_keys=True).encode("utf-8")
                etag = f'"{hashlib.sha256(raw).hexdigest()[:16]}"'
                if str(environ.get("HTTP_IF_NONE_MATCH") or "").strip() == etag:
                    start_response("304 Not Modified", [("ETag", etag)])
                    return [b""]
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                return _json_response(start_response, 200, snap, extra_headers=[("ETag", etag)])

            if path == "/api/v1/portfolio/stream":
                snap = ro_portfolio.snapshot()
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                start_response(
                    "200 OK",
                    [
                        ("Content-Type", "text/event-stream; charset=utf-8"),
                        ("Cache-Control", "no-store"),
                        ("X-Content-Type-Options", "nosniff"),
                    ],
                )
                return [format_portfolio_sse(snap)]

            if path == "/api/v1/runs":
                fam = (query.get("family") or [None])[0]
                lr_only = (query.get("filter") or [""])[0].strip().lower() == "learning-returns"
                runs_payload = {"read_only": True, "runs": ro_runs.list_runs(family=fam, learning_returns_only=lr_only)}
                raw = json.dumps(sanitize_payload(runs_payload), sort_keys=True).encode("utf-8")
                etag = f'"{hashlib.sha256(raw).hexdigest()[:16]}"'
                if str(environ.get("HTTP_IF_NONE_MATCH") or "").strip() == etag:
                    start_response("304 Not Modified", [("ETag", etag)])
                    return [b""]
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                return _json_response(start_response, 200, runs_payload, extra_headers=[("ETag", etag)])

            if path == "/api/v1/runs/drawer":
                card = (query.get("card") or [""])[0].strip()
                drawer = ro_runs.get_evidence_drawer(card)
                if drawer is None:
                    _audit(corr_id, role_label, method, path, 404, "NOT_FOUND")
                    return _json_response(start_response, 404, {"error": "CARD_NOT_FOUND", "correlation_id": corr_id})
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                return _json_response(start_response, 200, {"read_only": True, "drawer": drawer})

            if path == "/api/v1/learning-returns":
                fam = (query.get("family") or [None])[0]
                _audit(corr_id, role_label, method, path, 200, "ALLOW")
                return _json_response(
                    start_response,
                    200,
                    {"read_only": True, "learning_returns": ro_runs.list_learning_returns(family=fam)},
                )
        except Exception:
            _audit(corr_id, role_label, method, path, 503, "STORE_UNAVAILABLE")
            return _json_response(start_response, 503, {"error": "STORE_UNAVAILABLE", "correlation_id": corr_id})

        return _json_response(start_response, 404, {"error": "NOT_FOUND", "correlation_id": corr_id})

    return app
