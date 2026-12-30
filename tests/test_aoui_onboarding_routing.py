"""RED-first tests for AOUI-2 (UC-AOUI-00 / AOUI-FS-00 / AOUI-F00): family onboarding & routing registry."""
from __future__ import annotations

import ast
import io
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCKED_FEATURE = ROOT / "features" / "family_onboarding_routing.feature"
BACKLOG_FEATURE = ROOT / "features" / "backlog" / "aoui_2.feature"


def test_aoui_2_gherkin_specs_and_decoupling():
    assert LOCKED_FEATURE.is_file()
    assert BACKLOG_FEATURE.is_file()
    locked_text = LOCKED_FEATURE.read_text(encoding="utf-8")
    for tok in ("@UC-AOUI-00", "@AOUI-FS-00", "@AOUI-F00", "PREFLIGHT_READY", "FAMILY_NOT_ALLOWLISTED"):
        assert tok in locked_text
    backlog_text = BACKLOG_FEATURE.read_text(encoding="utf-8")
    assert "@AOUI-2" in backlog_text

    # Strict decoupling from orchestrator runtime
    mod_path = ROOT / "src" / "aoui" / "onboarding_registry.py"
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("orchestrator")
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("orchestrator")


def test_aoui_2_registered_family_dry_run_preflight_and_idempotency():
    from aoui import onboarding_registry as OR

    reg = OR.default_aoui_registry()
    aoui = reg.get_family("AOUI")
    assert aoui is not None
    assert aoui.family_code == "AOUI"
    assert aoui.repository == "COPUR/agentive-orchestrator-ui"
    assert aoui.visibility == "private"
    assert aoui.allowlisted is True
    assert aoui.namespace_mode == "current_namespace"

    # Re-registering identical family is idempotent (unchanged, no duplicate)
    assert reg.register_family(aoui) == "unchanged"
    assert len(reg.list_families()) == 1

    # Dry-run intake for AOUI-C1 referencing @UC-AOUI-01 passes preflight and queues sanitized metadata
    res1 = reg.evaluate_dry_run_intake(
        card_key="AOUI-C1",
        family_code="AOUI",
        use_case_id="@UC-AOUI-01",
        summary="Token " + "ghp_" + ("a" * 24) + " at " + "/" + "home/user/secret",
    )
    assert res1["ok"] is True
    assert res1["status"] == "PREFLIGHT_READY"
    assert res1["namespace_mode"] == "current_namespace"
    assert res1["workflow_id"] == "orch-onboard-aoui-aoui-c1"
    assert res1["retries_scheduled"] == 0

    queue = reg.list_public_sync_queue()
    assert len(queue) == 1
    assert queue[0]["card_key"] == "AOUI-C1"
    assert "ghp_" not in queue[0]["summary"]
    assert ("/" + "home/user") not in queue[0]["summary"]

    # Re-running dry-run for the same card is idempotent (no duplicate queue entry)
    res2 = reg.evaluate_dry_run_intake(card_key="AOUI-C1", family_code="AOUI", use_case_id="@UC-AOUI-01")
    assert res2["status"] == "PREFLIGHT_READY"
    assert len(reg.list_public_sync_queue()) == 1


def test_aoui_2_unallowlisted_and_invalid_inputs_fail_closed():
    from aoui import onboarding_registry as OR

    reg = OR.default_aoui_registry()

    # Unallowlisted family FAM-Z is halted with 0 retries
    res_unlisted = reg.evaluate_dry_run_intake(card_key="FAM-Z-01", family_code="FAM-Z", use_case_id="@UC-FAM-01")
    assert res_unlisted["ok"] is False
    assert res_unlisted["status"] == "DISPATCH_HALTED"
    assert res_unlisted["reason"] == "FAMILY_NOT_ALLOWLISTED"
    assert res_unlisted["retries_scheduled"] == 0
    assert reg.list_public_sync_queue() == []

    # Missing prerequisites fail closed with PREFLIGHT_BLOCKED
    prereq_fam = OR.FamilyRegistration(
        family_code="NEWF",
        repository="COPUR/new-family-repo",
        visibility="private",
        allowlisted=True,
        app_access_granted=False,
        locked_specs_present=True,
    )
    assert reg.register_family(prereq_fam) == "registered"
    res_prereq = reg.evaluate_dry_run_intake(card_key="NEWF-1", family_code="NEWF", use_case_id="@UC-NEWF-01")
    assert res_prereq["ok"] is False
    assert res_prereq["status"] == "PREFLIGHT_BLOCKED"
    assert res_prereq["reason"] == "PREREQUISITES_NOT_MET"
    assert res_prereq["retries_scheduled"] == 0

    # Invalid registration input raises ValueError and writes no partial state
    before = len(reg.list_families())
    for bad_kwargs in (
        {"family_code": "bad code!", "repository": "COPUR/repo"},
        {"family_code": "OKF", "repository": "not-a-repo"},
        {"family_code": "OKF", "repository": "COPUR/repo", "visibility": "internal"},
        {"family_code": "OKF", "repository": "COPUR/repo", "workflow_id_pattern": "missing-placeholders"},
    ):
        with pytest.raises(ValueError):
            reg.register_family(OR.FamilyRegistration(**bad_kwargs))
    assert len(reg.list_families()) == before

    # Invalid intake inputs raise ValueError
    with pytest.raises(ValueError):
        reg.evaluate_dry_run_intake(card_key="", family_code="AOUI", use_case_id="@UC-AOUI-01")
    with pytest.raises(ValueError):
        reg.evaluate_dry_run_intake(card_key="AOUI-1", family_code="AOUI", use_case_id="bad-uc")


def test_aoui_2_read_only_onboarding_api_route():
    from aoui import app as aoui_app
    from aoui import auth as aoui_auth
    from aoui import config as aoui_cfg

    cfg = aoui_cfg.load_config(env={"AOUI_SESSION_SECRET": "unit-test-" + ("0" * 16)})
    wsgi = aoui_app.create_app(cfg, audit_sink=lambda _ev: None)
    token = aoui_auth.issue_session_token(role="viewer", actor="viewer", secret=cfg.session_secret)

    def _call(method: str, path: str, auth_token: str = ""):
        status_holder: list[str] = []

        def start_response(status, _headers):
            status_holder.append(status)

        env = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "wsgi.input": io.BytesIO(b""),
        }
        if auth_token:
            env["HTTP_AUTHORIZATION"] = f"Bearer {auth_token}"
        body = b"".join(wsgi(env, start_response))
        return int(status_holder[0].split()[0]), json.loads(body.decode("utf-8"))

    code_anon, _ = _call("GET", "/api/v1/onboarding")
    assert code_anon == 401

    code_ok, payload = _call("GET", "/api/v1/onboarding", auth_token=token)
    assert code_ok == 200
    assert payload["read_only"] is True
    assert any(f["family_code"] == "AOUI" for f in payload["families"])

    code_post, _ = _call("POST", "/api/v1/onboarding", auth_token=token)
    assert code_post == 405
