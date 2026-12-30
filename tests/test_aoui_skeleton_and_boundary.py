"""Red-first TDD acceptance, unit, and live-WSGI journey tests for PLT-746 (AOUI-2/AOUI-3 foundation).

Trace: PLT-746 / UC-PLT-746 / PLT-FS-746 / PLT-F-746.
Zero third-party runtime dependencies, zero Redis, zero orchestrator runtime imports.
"""

from __future__ import annotations

import hashlib
import io
import json
import pathlib
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from wsgiref.simple_server import make_server

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

FEATURE_PATH = REPO_ROOT / "features" / "aoui_family_registry_and_skeleton.feature"
CI_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def _wsgi_call(app, method: str, path: str, *, query: str = "", headers: dict[str, str] | None = None, body: bytes = b"") -> tuple[int, dict[str, str], bytes]:
    captured: dict[str, object] = {}

    def start_response(status: str, resp_headers: list[tuple[str, str]], exc_info=None):
        captured["status"] = int(status.split(" ", 1)[0])
        captured["headers"] = {k.lower(): v for k, v in resp_headers}

    environ = {
        "REQUEST_METHOD": method.upper(),
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "SERVER_NAME": "127.0.0.1",
        "SERVER_PORT": "8080",
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(body),
        "CONTENT_LENGTH": str(len(body)),
        "CONTENT_TYPE": "application/x-www-form-urlencoded",
    }
    for k, v in (headers or {}).items():
        key = "HTTP_" + k.upper().replace("-", "_")
        if k.lower() in ("content-type", "content-length"):
            key = k.upper().replace("-", "_")
        environ[key] = v
    chunks = list(app(environ, start_response))
    return int(captured["status"]), dict(captured["headers"]), b"".join(chunks)


def test_plt_746_gherkin_feature_and_strict_decoupling_from_orchestrator_runtime() -> None:
    """Gherkin feature defines all 3 scenarios and src/aoui stays strictly decoupled from orchestrator internals."""
    assert FEATURE_PATH.is_file(), f"Missing feature file: {FEATURE_PATH}"
    text = FEATURE_PATH.read_text(encoding="utf-8")
    for token in (
        "@PLT-746",
        "@UC-PLT-746",
        "@PLT-FS-746",
        "@PLT-F-746",
        "Scenario: Stateless health and read-only ledger route",
        "Scenario: Unauthenticated requests fail closed",
        "Scenario: Zero-leak masking strips paths and PII",
    ):
        assert token in text

    src_dir = REPO_ROOT / "src" / "aoui"
    assert src_dir.is_dir(), f"Missing package directory: {src_dir}"
    for py_file in sorted(src_dir.glob("*.py")):
        src_text = py_file.read_text(encoding="utf-8")
        assert "import orchestrator" not in src_text
        assert "from orchestrator" not in src_text


def test_twelve_factor_config_and_read_only_sql_guard(tmp_path: pathlib.Path) -> None:
    """Twelve-Factor config loader validates read-only role/timeouts and SQL guard blocks all mutations."""
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    sec_file = tmp_path / "session.key"
    sec_file.write_text("aoui-test-session-signing-secret-material\n", encoding="utf-8")
    cfg = cfg_mod.load_config(
        {
            "AOUI_HOST": "127.0.0.1",
            "AOUI_PORT": "8090",
            "AOUI_SESSION_SECRET_FILE": str(sec_file),
            "AOUI_READONLY_ROLE": "aoui_ro",
            "AOUI_STATEMENT_TIMEOUT_MS": "1500",
            "AOUI_LEDGER_PATH": str(tmp_path / "ledger.jsonl"),
        }
    )
    assert cfg.host == "127.0.0.1"
    assert cfg.port == 8090
    assert cfg.readonly_role == "aoui_ro"
    assert cfg.statement_timeout_ms == 1500
    assert cfg.session_secret == b"aoui-test-session-signing-secret-material"

    with pytest.raises(ValueError, match="read-only"):
        cfg_mod.load_config({"AOUI_READONLY_ROLE": "postgres_superuser", "AOUI_SESSION_SECRET": "x" * 32})
    with pytest.raises(ValueError, match="timeout"):
        cfg_mod.load_config({"AOUI_STATEMENT_TIMEOUT_MS": "5000", "AOUI_SESSION_SECRET": "x" * 32})
    with pytest.raises(ValueError, match="session secret"):
        cfg_mod.load_config({})

    la.assert_read_only_sql("SELECT family, status FROM delivery_summary WHERE family = $1")
    for forbidden in (
        "INSERT INTO t VALUES (1)",
        "UPDATE t SET a = 1",
        "DELETE FROM t",
        "DROP TABLE t",
        "ALTER TABLE t ADD COLUMN x INT",
        "TRUNCATE t",
        "GRANT ALL ON t TO u",
    ):
        with pytest.raises(la.ReadOnlyViolationError):
            la.assert_read_only_sql(forbidden)


def test_stateless_health_and_read_only_ledger_route_and_no_write_exposed(tmp_path: pathlib.Path) -> None:
    """Scenario 1: Valid authenticated session gets 200 masked ledger rows + ETag; no write method is exposed."""
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    ledger_file = tmp_path / "delivery.jsonl"
    ledger_file.write_text(
        json.dumps(
            {
                "card_key": "PLT-746",
                "family": "PLT",
                "stage": "Verify",
                "gate_a": "PASS",
                "gate_b": "PASS",
                "actor": "chief-plt",
                "summary": "Delivered clean skeleton",
            }
        )
        + "\n"
        + json.dumps(
            {
                "card_key": "DEN-10",
                "family": "DEN",
                "stage": "Build",
                "gate_a": "PASS",
                "gate_b": "RED",
                "actor": "chief-den",
                "summary": "Waiting on coverage",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    cfg = cfg_mod.load_config(
        {
            "AOUI_SESSION_SECRET": "s" * 40,
            "AOUI_LEDGER_PATH": str(ledger_file),
        }
    )
    adapter = la.JsonlReadOnlyLedgerAdapter(ledger_file)
    audit_events: list[dict] = []
    wsgi_app = app_mod.create_app(cfg, adapter=adapter, audit_sink=audit_events.append)

    # Stateless health endpoint works without auth and discloses no paths/secrets
    st_h, hdr_h, body_h = _wsgi_call(wsgi_app, "GET", "/healthz")
    assert st_h == 200
    h_json = json.loads(body_h.decode("utf-8"))
    assert h_json["status"] == "ok"
    assert h_json["read_only"] is True
    assert str(tmp_path) not in body_h.decode("utf-8")

    # Authenticated viewer fetches ledger + family registry + ETag 304
    token = auth_mod.issue_session_token(role="viewer", actor="viewer", secret=cfg.session_secret)
    headers = {"Authorization": f"Bearer {token}"}
    st, hdrs, body = _wsgi_call(wsgi_app, "GET", "/api/v1/ledger", headers=headers)
    assert st == 200
    data = json.loads(body.decode("utf-8"))
    assert data["read_only"] is True
    assert len(data["rows"]) == 2
    assert hdrs.get("etag")

    st_304, _, body_304 = _wsgi_call(
        wsgi_app, "GET", "/api/v1/ledger", headers={**headers, "If-None-Match": hdrs["etag"]}
    )
    assert st_304 == 304 and body_304 == b""

    st_f, _, body_f = _wsgi_call(wsgi_app, "GET", "/api/v1/ledger", query="family=PLT", headers=headers)
    assert st_f == 200
    assert [r["card_key"] for r in json.loads(body_f.decode("utf-8"))["rows"]] == ["PLT-746"]

    st_fam, _, body_fam = _wsgi_call(wsgi_app, "GET", "/api/v1/families", headers=headers)
    assert st_fam == 200
    fams = json.loads(body_fam.decode("utf-8"))["families"]
    assert {f["family"] for f in fams} == {"PLT", "DEN"}

    # No write operation is exposed on ledger or families even for owner
    owner_tok = auth_mod.issue_session_token(role="owner", actor="owner", secret=cfg.session_secret)
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        st_w, _, body_w = _wsgi_call(
            wsgi_app, method, "/api/v1/ledger", headers={"Authorization": f"Bearer {owner_tok}"}
        )
        assert st_w in (403, 405), f"Expected write rejection for {method}, got {st_w}"
        assert json.loads(body_w.decode("utf-8"))["error"] in ("ACCESS_DENIED", "METHOD_NOT_ALLOWED")


def test_unauthenticated_requests_fail_closed_and_rbac_enforces_no_bypass() -> None:
    """Scenario 2: Missing/invalid/expired sessions return 401 with no internal details; gate bypass returns 403 even for owner."""
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    cfg = cfg_mod.load_config({"AOUI_SESSION_SECRET": "k" * 40})
    adapter = la.InMemoryReadOnlyLedgerAdapter(
        rows=[la.DeliveryRow("PLT-746", "PLT", "Verify", "PASS", "PASS", "chief-plt", "secret-free row")]
    )
    audit_events: list[dict] = []
    wsgi_app = app_mod.create_app(cfg, adapter=adapter, audit_sink=audit_events.append)

    # No session -> 401 on API, zero ledger leak
    st, _, body = _wsgi_call(wsgi_app, "GET", "/api/v1/ledger")
    assert st == 401
    payload = json.loads(body.decode("utf-8"))
    assert payload["error"] == "UNAUTHORIZED"
    assert payload["correlation_id"].startswith("CORR-")
    assert "PLT-746" not in body.decode("utf-8")

    # Tampered & expired tokens -> 401
    expired_tok = auth_mod.issue_session_token(role="viewer", actor="viewer", secret=cfg.session_secret, ttl_s=-10)
    for bad_tok in ("not-a-token", expired_tok, expired_tok + "x"):
        st_b, _, _ = _wsgi_call(wsgi_app, "GET", "/api/v1/families", headers={"Authorization": f"Bearer {bad_tok}"})
        assert st_b == 401

    # Unauthenticated HTML workspace redirects same-origin to /login
    st_r, hdr_r, _ = _wsgi_call(wsgi_app, "GET", "/")
    assert st_r == 302 and hdr_r["location"] == "/login"

    # Gate bypass is forbidden for ALL roles including owner and audited
    for role in ("viewer", "release-manager", "owner"):
        tok = auth_mod.issue_session_token(role=role, actor=role, secret=cfg.session_secret)
        st_g, _, body_g = _wsgi_call(
            wsgi_app, "POST", "/api/v1/gates/bypass", headers={"Authorization": f"Bearer {tok}"}
        )
        assert st_g == 403
        assert json.loads(body_g.decode("utf-8"))["error"] == "GATE_BYPASS_FORBIDDEN"
    assert any(ev.get("verdict") == "GATE_BYPASS_FORBIDDEN" and ev.get("role") == "owner" for ev in audit_events)

    # Viewer restricted action denied and audited
    v_tok = auth_mod.issue_session_token(role="viewer", actor="viewer", secret=cfg.session_secret)
    st_d, _, body_d = _wsgi_call(
        wsgi_app, "POST", "/api/v1/restricted/action", headers={"Authorization": f"Bearer {v_tok}"}
    )
    assert st_d == 403
    assert json.loads(body_d.decode("utf-8"))["error"] == "ACCESS_DENIED"
    assert any(ev.get("verdict") == "ACCESS_DENIED" and ev.get("role") == "viewer" for ev in audit_events)


def test_zero_leak_masking_strips_paths_pii_secrets_and_adapter_faults() -> None:
    """Scenario 3: Response serializer and error boundary strip paths, secrets, PII, hosts, ports, and tracebacks."""
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la
    from aoui import masking as m_mod

    unix_path = "/" + "home" + "/sampleuser/work/repo/worker.py"
    mac_path = "/" + "Users" + "/sampleuser/secrets/app.env"
    win_path = "C:\\" + "Users" + "\\sampleuser\\app.py"
    fake_bearer = "Bearer " + "synth_secret_" + "a" * 20
    fake_email = "person.name" + "@" + "corp-mail.example"
    raw_trace = (
        "Traceback (most recent call last):\n"
        f'  File "{unix_path}", line 42, in run\n'
        f"RuntimeError: {fake_bearer} at {mac_path} {win_path} 127.0.0.1:7233 contact {fake_email}"
    )

    masked = m_mod.sanitize_text(raw_trace)
    for bad in ("sampleuser", unix_path, mac_path, win_path, "synth_secret_", fake_email, "127.0.0.1:7233", "Traceback"):
        assert bad not in masked
    assert "[path-redacted]" in masked
    assert "[redacted]" in masked

    assert m_mod.normalize_logical_role("person.name" + "@" + "gmail.com") == "unassigned-role"
    assert m_mod.normalize_logical_role("chief-plt") == "chief-plt"
    assert m_mod.normalize_logical_role("owner") == "owner"

    cfg = cfg_mod.load_config({"AOUI_SESSION_SECRET": "m" * 40})
    dirty_adapter = la.InMemoryReadOnlyLedgerAdapter(
        rows=[
            la.DeliveryRow(
                card_key="PLT-746",
                family="PLT",
                stage="Verify",
                gate_a="PASS",
                gate_b="RED",
                actor=fake_email,
                summary=raw_trace,
            )
        ]
    )
    wsgi_app = app_mod.create_app(cfg, adapter=dirty_adapter)
    tok = auth_mod.issue_session_token(role="owner", actor="owner", secret=cfg.session_secret)
    st, _, body = _wsgi_call(wsgi_app, "GET", "/api/v1/ledger", headers={"Authorization": f"Bearer {tok}"})
    assert st == 200
    body_txt = body.decode("utf-8")
    for bad in ("sampleuser", unix_path, mac_path, win_path, "synth_secret_", fake_email, "127.0.0.1:7233", "Traceback"):
        assert bad not in body_txt
    row = json.loads(body_txt)["rows"][0]
    assert row["actor"] == "unassigned-role"

    # Adapter exception is masked into STORE_UNAVAILABLE + CORR-* with zero leak
    class _ExplodingAdapter:
        def health(self):
            return la.AdapterHealth(ok=False, mode="read-only", detail=raw_trace)

        def list_delivery_rows(self, family=None):
            raise RuntimeError(raw_trace)

        def list_families(self):
            raise RuntimeError(raw_trace)

    err_app = app_mod.create_app(cfg, adapter=_ExplodingAdapter())
    st_err, _, body_err = _wsgi_call(err_app, "GET", "/api/v1/ledger", headers={"Authorization": f"Bearer {tok}"})
    assert st_err == 503
    err_txt = body_err.decode("utf-8")
    err_obj = json.loads(err_txt)
    assert err_obj["error"] == "STORE_UNAVAILABLE"
    assert err_obj["correlation_id"].startswith("CORR-")
    for bad in ("sampleuser", "synth_secret_", fake_email, "127.0.0.1:7233", "Traceback"):
        assert bad not in err_txt


def test_live_http_login_html_shell_and_visibility_safe_ci_workflow(tmp_path: pathlib.Path) -> None:
    """Live loopback WSGI journey: /login -> cookie -> / HTML shell (0 mutation controls) & /api/v1/ledger; CI workflow is visibility-safe."""
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    users_file = tmp_path / "users.json"
    pw_hash = auth_mod.hash_password("demo-pass-1234", salt_hex="00112233445566778899aabbccddeeff")
    users_file.write_text(
        json.dumps({"users": [{"username": "viewer", "role": "viewer", "password_hash": pw_hash}]}),
        encoding="utf-8",
    )
    cfg = cfg_mod.load_config(
        {
            "AOUI_SESSION_SECRET": "j" * 40,
            "AOUI_AUTH_USER_FILE": str(users_file),
        }
    )
    adapter = la.InMemoryReadOnlyLedgerAdapter(
        rows=[la.DeliveryRow("FAM-A-1", "FAM-A", "Verify", "PASS", "PASS", "chief-plt", "Clean delivery")]
    )
    wsgi_app = app_mod.create_app(cfg, adapter=adapter)

    server = make_server("127.0.0.1", 0, wsgi_app)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/healthz", timeout=5) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8"))["read_only"] is True

        # Login via POST /auth/login and extract HttpOnly session cookie
        form = urllib.parse.urlencode({"username": "viewer", "password": "demo-pass-1234"}).encode("utf-8")
        req = urllib.request.Request(f"{base}/auth/login", data=form, method="POST")

        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        opener = urllib.request.build_opener(_NoRedirect)
        with pytest.raises(urllib.error.HTTPError) as redir:
            opener.open(req, timeout=5)
        assert redir.value.code == 302
        assert redir.value.headers.get("Location") == "/"
        cookie = redir.value.headers.get("Set-Cookie", "").split(";", 1)[0]
        assert cookie.startswith("aoui_session=")

        # Authenticated HTML shell renders read-only portfolio with zero mutation controls
        html_req = urllib.request.Request(f"{base}/", headers={"Cookie": cookie})
        with urllib.request.urlopen(html_req, timeout=5) as html_resp:
            assert html_resp.status == 200
            html_body = html_resp.read().decode("utf-8")
            assert "Agentive Orchestrator UI" in html_body
            assert "FAM-A-1" in html_body
            assert "read-only" in html_body.lower()
            assert "<form" not in html_body.lower()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    # Visibility-safe free CI workflow check
    ci_raw = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "github.event.repository.visibility == 'public'" in ci_raw
    assert "ubuntu-24.04" in ci_raw
    assert "pull_request_target" not in ci_raw
    assert "contents: read" in ci_raw
    assert "--cov-fail-under=85" in ci_raw
    assert "gitleaks" in ci_raw


def test_login_form_invalid_credentials_404_and_auth_edge_cases(tmp_path: pathlib.Path) -> None:
    """Covers GET /login, failed login 401, 404 route, and PBKDF2/token fail-closed validation paths."""
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    assert auth_mod.verify_password("x", "invalid-format") is False
    assert auth_mod.verify_password("x", "pbkdf2_sha256$notint$aa$bb") is False
    assert auth_mod.authenticate_user_file("", "u", "p") is None
    assert auth_mod.authenticate_user_file(tmp_path / "missing.json", "u", "p") is None
    with pytest.raises(ValueError):
        auth_mod.issue_session_token(role="superadmin", actor="x", secret=b"s" * 32)

    cfg = cfg_mod.load_config({"AOUI_SESSION_SECRET": "e" * 40})
    wsgi_app = app_mod.create_app(cfg, adapter=la.InMemoryReadOnlyLedgerAdapter())

    st_login, _, body_login = _wsgi_call(wsgi_app, "GET", "/login")
    assert st_login == 200 and b"Sign in" in body_login

    st_bad_login, _, body_bad = _wsgi_call(wsgi_app, "POST", "/auth/login", body=b"username=viewer&password=wrong")
    assert st_bad_login == 401 and b"Invalid credentials" in body_bad

    tok = auth_mod.issue_session_token(role="viewer", actor="viewer", secret=cfg.session_secret)
    st_404, _, body_404 = _wsgi_call(wsgi_app, "GET", "/api/v1/unknown", headers={"Authorization": f"Bearer {tok}"})
    assert st_404 == 404 and json.loads(body_404.decode("utf-8"))["error"] == "NOT_FOUND"

