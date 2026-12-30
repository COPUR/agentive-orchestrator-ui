"""RED-first unit, acceptance, and live HTTP UI journey tests for AOUI-3 (AOUI-C1 / UC-AOUI-01 / AOUI-FS-01 / AOUI-F01).

Verifies:
  - Gherkin specs (`features/access_control_and_masking.feature` & `features/backlog/aoui_3.feature`) and strict decoupling.
  - `aoui_ro` SELECT-only DB session boundary (`statement_timeout_ms <= 2000`, multi-statement/DML rejection)
    and the 4 typed Anti-Corruption Layer read-only adapters (work tracker, code hosting, workflow visibility,
    release event store; `Write = 0`).
  - Local login + optional OIDC claim authentication binding sessions strictly to `viewer`, `release-manager`,
    or `owner` (rejecting `auditor`, agent-approver, wrong issuer/audience, and expired tokens fail-closed).
  - Structured append-only audit events carrying `role`, `action`, `target`, and `verdict` (`ACCESS_DENIED`,
    `GATE_BYPASS_FORBIDDEN`).
  - Deterministic zero-leak fault masking (`RUN-204` -> `STORE_UNAVAILABLE` + `CORR-204`) stripping DSN
    credentials, personal identifiers, paths, internal hostnames, ports, and stack traces.
"""

from __future__ import annotations

import ast
import json
import pathlib
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from wsgiref.simple_server import make_server

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "ci"))

LOCKED_FEATURE = ROOT / "features" / "access_control_and_masking.feature"
BACKLOG_FEATURE = ROOT / "features" / "backlog" / "aoui_3.feature"


def test_aoui_3_gherkin_specs_lint_and_strict_decoupling():
    import gherkin_lint

    for feat in (LOCKED_FEATURE, BACKLOG_FEATURE):
        assert feat.is_file(), f"Missing Gherkin spec: {feat}"
        res = gherkin_lint.lint(feat.read_text(encoding="utf-8"))
        assert res["ok"], f"Gherkin lint failed for {feat}: {res['errors']}"

    assert "@AOUI-3" in BACKLOG_FEATURE.read_text(encoding="utf-8")
    assert "@UC-AOUI-01" in LOCKED_FEATURE.read_text(encoding="utf-8")

    mod_path = ROOT / "src" / "aoui" / "acl_boundary.py"
    assert mod_path.is_file(), f"Missing ACL boundary module: {mod_path}"
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("orchestrator")
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("orchestrator")


def test_aoui_3_aoui_ro_db_session_boundary_and_four_acl_read_adapters():
    from aoui import acl_boundary as ACL
    from aoui import ledger_adapter as LA

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE cards (card_key TEXT PRIMARY KEY, family TEXT NOT NULL)")
    conn.execute("INSERT INTO cards(card_key, family) VALUES ('FAM-A-12', 'FAM-A')")
    conn.commit()

    db_ro = ACL.ReadOnlyDbBoundary(conn, role="aoui_ro", statement_timeout_ms=1500)
    assert db_ro.role == "aoui_ro"
    assert db_ro.statement_timeout_ms == 1500
    rows = db_ro.query_all("SELECT card_key, family FROM cards WHERE family = ?", ("FAM-A",))
    assert rows == [("FAM-A-12", "FAM-A")]

    # Fail closed on non-readonly role, timeout > 2000ms, DML/DDL, and stacked semicolon SQL injection
    with pytest.raises(ValueError):
        ACL.ReadOnlyDbBoundary(conn, role="postgres_admin", statement_timeout_ms=1000)
    with pytest.raises(ValueError):
        ACL.ReadOnlyDbBoundary(conn, role="aoui_ro", statement_timeout_ms=2500)
    for bad_sql in (
        "INSERT INTO cards VALUES ('X', 'FAM-A')",
        "DELETE FROM cards",
        "SELECT card_key FROM cards; DROP TABLE cards",
    ):
        with pytest.raises(LA.ReadOnlyViolationError):
            db_ro.query_all(bad_sql)
    conn.close()

    # Verify all 4 Anti-Corruption Layer read adapters expose read-only masked snapshots and 0 write methods
    wt = ACL.InMemoryWorkTrackerReadAdapter(
        cards=(ACL.WorkCardView("FAM-A-14", "FAM-A", "In Progress", "S2", "chief-fam-a"),)
    )
    ch = ACL.InMemoryCodeHostingReadAdapter(
        pull_requests=(ACL.PullRequestView("PR-114", "FAM-A-14", "FAM-A", "OPEN", False),)
    )
    wv = ACL.InMemoryWorkflowVisibilityReadAdapter(
        runs=(
            ACL.WorkflowRunView(
                "RUN-204",
                "FAM-A",
                "FAILED",
                "postgres://dbadmin:Sup3rS3cret!@pg-prod-01.internal:5432/ledger /home/op/key.pem",
                "CORR-204",
            ),
        )
    )
    re_store = ACL.InMemoryReleaseEventStoreReadAdapter(
        events=(ACL.ReleaseEventView("REL-01", "FAM-A", "PR-112", "VERIFIED"),)
    )

    for adapter in (wt, ch, wv, re_store):
        pub_methods = [m for m in dir(adapter) if not m.startswith("_")]
        for forbidden in ("insert", "update", "delete", "write", "save", "approve", "merge", "bypass"):
            assert forbidden not in pub_methods

    assert wt.list_cards(family="FAM-A") == wt.list_cards(family="FAM-A")
    assert ch.list_pull_requests(family="FAM-A")[0]["pr_id"] == "PR-114"
    assert re_store.list_release_events(family="FAM-A")[0]["release_id"] == "REL-01"

    fault_view = wv.inspect_run_fault("RUN-204")
    assert fault_view is not None
    assert fault_view["fault_category"] == "STORE_UNAVAILABLE"
    assert fault_view["correlation_id"] == "CORR-204"
    assert "Sup3rS3cret" not in json.dumps(fault_view)
    assert "pg-prod-01.internal" not in json.dumps(fault_view)
    assert "/home/op" not in json.dumps(fault_view)
    assert wv.inspect_run_fault("NO-SUCH-RUN") is None


def test_aoui_3_optional_oidc_role_binding_rejects_auditor_and_agent_approval_roles():
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod

    cfg = cfg_mod.load_config(
        {
            "AOUI_SESSION_SECRET": "o" * 40,
            "AOUI_AUTH_MODE": "oidc",
            "AOUI_OIDC_ISSUER": "https://idp.example.org",
            "AOUI_OIDC_AUDIENCE": "aoui-web",
            "AOUI_OIDC_ROLE_CLAIM": "roles",
        }
    )
    assert cfg.auth_mode == "oidc"
    assert cfg.oidc_issuer == "https://idp.example.org"

    with pytest.raises(ValueError):
        cfg_mod.load_config({"AOUI_SESSION_SECRET": "o" * 40, "AOUI_AUTH_MODE": "magic-link"})
    with pytest.raises(ValueError):
        cfg_mod.load_config({"AOUI_SESSION_SECRET": "o" * 40, "AOUI_AUTH_MODE": "oidc"})  # missing issuer/audience

    now = int(time.time())
    # Valid OIDC claims bind strictly to viewer, release-manager, or owner (no personal sub retained in actor)
    p_rm = auth_mod.authenticate_oidc_claims(
        {"iss": "https://idp.example.org", "aud": "aoui-web", "exp": now + 300, "roles": ["release-manager"]},
        issuer=cfg.oidc_issuer,
        audience=cfg.oidc_audience,
        role_claim=cfg.oidc_role_claim,
        now=now,
    )
    assert p_rm is not None
    assert p_rm.role == "release-manager"
    assert p_rm.actor == "release-manager"

    # Phase 1 forbids auditor role proliferation, agent-approver roles, wrong issuer/aud, and expired claims
    for bad_claims in (
        {"iss": "https://idp.example.org", "aud": "aoui-web", "exp": now + 300, "roles": ["auditor"]},
        {"iss": "https://idp.example.org", "aud": "aoui-web", "exp": now + 300, "roles": ["agent-approver"]},
        {"iss": "https://evil.example.org", "aud": "aoui-web", "exp": now + 300, "roles": ["viewer"]},
        {"iss": "https://idp.example.org", "aud": "wrong-aud", "exp": now + 300, "roles": ["viewer"]},
        {"iss": "https://idp.example.org", "aud": "aoui-web", "exp": now - 10, "roles": ["owner"]},
        {"iss": "https://idp.example.org", "aud": "aoui-web", "exp": now + 300, "roles": []},
    ):
        assert (
            auth_mod.authenticate_oidc_claims(
                bad_claims,
                issuer=cfg.oidc_issuer,
                audience=cfg.oidc_audience,
                role_claim=cfg.oidc_role_claim,
                now=now,
            )
            is None
        )


def test_aoui_3_zero_leak_fault_masking_strips_dsn_credentials_names_paths_hosts_ports_and_traces():
    from aoui import acl_boundary as ACL

    raw_crash = (
        "Traceback (most recent call last):\n"
        '  File "/opt/orchestrator/runtime/db.py", line 88, in connect\n'
        "    conn = psycopg.connect('postgresql://svc_user:MyTopSecret99!@db-node-02.prod.internal:5432/core')\n"
        "ConnectionError: could not reach 10.42.19.8:5432 or cache-01.corp:6379 for operator.person@company.org"
    )
    dto = ACL.sanitize_adapter_fault(raw_crash, run_id="RUN-204", family="FAM-A", correlation_id="CORR-204")
    assert dto["fault_category"] == "STORE_UNAVAILABLE"
    assert dto["correlation_id"] == "CORR-204"
    assert dto["read_only"] is True

    dumped = json.dumps(dto)
    for forbidden in (
        "MyTopSecret99",
        "svc_user",
        "db-node-02",
        "5432",
        "6379",
        "10.42.19.8",
        "/opt/orchestrator",
        "Traceback",
        "line 88",
        "operator.person",
    ):
        assert forbidden not in dumped, f"Leaked {forbidden!r} in sanitized fault DTO: {dumped}"


def test_aoui_3_live_http_all_five_uc_aoui_01_scenarios_and_restart_disposability(tmp_path: pathlib.Path):
    from aoui import acl_boundary as ACL
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    users_file = tmp_path / "users.json"
    pw_hash = auth_mod.hash_password("c1-pass-3456", salt_hex="00112233445566778899aabbccddeeff")
    users_file.write_text(
        json.dumps(
            {
                "users": [
                    {"username": "viewer", "role": "viewer", "password_hash": pw_hash},
                    {"username": "owner", "role": "owner", "password_hash": pw_hash},
                ]
            }
        ),
        encoding="utf-8",
    )
    cfg = cfg_mod.load_config(
        {
            "AOUI_SESSION_SECRET": "c" * 40,
            "AOUI_AUTH_USER_FILE": str(users_file),
        }
    )
    adapter = la.InMemoryReadOnlyLedgerAdapter(
        rows=[
            la.DeliveryRow("FAM-A-14", "FAM-A", "Verify", "PASS", "RED", "chief-fam-a", "Gate B red card"),
            la.DeliveryRow("FAM-B-02", "FAM-B", "Verify", "PASS", "PASS", "chief-fam-b", "Other family card"),
        ]
    )
    visibility = ACL.InMemoryWorkflowVisibilityReadAdapter(
        runs=(
            ACL.WorkflowRunView(
                run_id="RUN-204",
                family="FAM-A",
                status="FAILED",
                raw_failure=(
                    "Traceback (most recent call last):\n"
                    '  File "/home/admin/secret/worker.py", line 42, in run\n'
                    "RuntimeError: postgresql://admin:UltraSecretPW@pg-host.internal:5432/db failed for jane.doe@corp.org"
                ),
                correlation_id="CORR-204",
            ),
        )
    )
    audits: list[dict] = []

    def _build_app():
        return app_mod.create_app(
            cfg,
            adapter=adapter,
            visibility_adapter=visibility,
            audit_sink=audits.append,
        )

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    no_redir = urllib.request.build_opener(_NoRedirect)

    server = make_server("127.0.0.1", 0, _build_app())
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"

        # Scenario 1: Unauthenticated visitor redirected to same-origin /login without error leakage
        with pytest.raises(urllib.error.HTTPError) as unauth:
            no_redir.open(urllib.request.Request(f"{base}/"), timeout=5)
        assert unauth.value.code == 302
        assert unauth.value.headers.get("Location") == "/login"
        with urllib.request.urlopen(f"{base}/login", timeout=5) as login_page:
            login_html = login_page.read().decode("utf-8")
        assert 'role="alert"' not in login_html

        def _login(user: str) -> str:
            form = urllib.parse.urlencode({"username": user, "password": "c1-pass-3456"}).encode("utf-8")
            with pytest.raises(urllib.error.HTTPError) as redir:
                no_redir.open(urllib.request.Request(f"{base}/auth/login", data=form, method="POST"), timeout=5)
            return redir.value.headers.get("Set-Cookie", "").split(";", 1)[0]

        viewer_cookie = _login("viewer")
        owner_cookie = _login("owner")

        # Scenario 2: Signed-in viewer opens portfolio workspace filtered to FAM-A with 0 mutation controls
        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/?family=FAM-A", headers={"Cookie": viewer_cookie}), timeout=5
        ) as fam_resp:
            fam_html = fam_resp.read().decode("utf-8")
        assert "FAM-A-14" in fam_html
        assert "FAM-B-02" not in fam_html
        assert "<form" not in fam_html.lower()

        # Scenario 3: Viewer denied restricted governance action against FAM-A and audited with target FAM-A
        with pytest.raises(urllib.error.HTTPError) as denied:
            urllib.request.urlopen(
                urllib.request.Request(
                    f"{base}/api/v1/governance/promote?family=FAM-A",
                    data=b"{}",
                    method="POST",
                    headers={"Cookie": viewer_cookie},
                ),
                timeout=5,
            )
        assert denied.value.code == 403
        assert json.loads(denied.value.read().decode("utf-8"))["error"] == "ACCESS_DENIED"
        assert any(
            ev.get("role") == "viewer"
            and ev.get("target") == "FAM-A"
            and ev.get("verdict") == "ACCESS_DENIED"
            and ev.get("action")
            for ev in audits
        )

        # Scenario 4: Owner inspects RUN-204 failure details -> STORE_UNAVAILABLE + CORR-204, 0 raw leaks
        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/faults/RUN-204", headers={"Cookie": owner_cookie}), timeout=5
        ) as fault_resp:
            fault_body = fault_resp.read().decode("utf-8")
            fault_json = json.loads(fault_body)
        assert fault_json["fault_category"] == "STORE_UNAVAILABLE"
        assert fault_json["correlation_id"] == "CORR-204"
        for leak in ("UltraSecretPW", "pg-host", "5432", "/home/admin", "Traceback", "jane.doe"):
            assert leak not in fault_body

        # Unknown fault run returns 404
        with pytest.raises(urllib.error.HTTPError) as nf_fault:
            urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/faults/RUN-999", headers={"Cookie": owner_cookie}), timeout=5
            )
        assert nf_fault.value.code == 404

        # Scenario 5: Gate bypass / force-eligible override impossible for ANY role including owner and audited
        for bypass_url in (
            f"{base}/api/v1/gates/bypass?card=FAM-A-14",
            f"{base}/api/v1/cards/FAM-A-14/force-eligible",
        ):
            with pytest.raises(urllib.error.HTTPError) as bp_err:
                urllib.request.urlopen(
                    urllib.request.Request(
                        bypass_url,
                        data=b"{}",
                        method="POST",
                        headers={"Cookie": owner_cookie},
                    ),
                    timeout=5,
                )
            assert bp_err.value.code == 403
            assert json.loads(bp_err.value.read().decode("utf-8"))["error"] == "GATE_BYPASS_FORBIDDEN"
        assert any(
            ev.get("role") == "owner"
            and ev.get("target") == "FAM-A-14"
            and ev.get("verdict") == "GATE_BYPASS_FORBIDDEN"
            for ev in audits
        )
    finally:
        server.shutdown()
        server.server_close()

    # Stateless post-restart disposability check
    server2 = make_server("127.0.0.1", 0, _build_app())
    port2 = server2.server_address[1]
    thread2 = threading.Thread(target=server2.serve_forever, daemon=True)
    thread2.start()
    try:
        with urllib.request.urlopen(
            urllib.request.Request(f"http://127.0.0.1:{port2}/api/v1/faults/RUN-204", headers={"Cookie": owner_cookie}),
            timeout=5,
        ) as post_restart:
            assert json.loads(post_restart.read().decode("utf-8"))["correlation_id"] == "CORR-204"
    finally:
        server2.shutdown()
        server2.server_close()
