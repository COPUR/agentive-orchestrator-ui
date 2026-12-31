"""RED-first unit and live HTTP browser-journey tests for AOUI-5 (UC-AOUI-02 / AOUI-FS-02 / AOUI-F03).

Verifies:
  - Gherkin specs (`features/run_ledger_and_evidence.feature` & `features/backlog/aoui_5.feature`) and strict decoupling.
  - Domain milestone projection (`Card -> Chief Role -> Gate A: PASS -> TDD Ratchet: PASS -> Gate B: PASS`)
    with raw stack traces stripped.
  - Slide-over Evidence & Lineage Drawer (`Charter -> Spec -> Card -> Run -> Gate A/B Proofs -> PR -> Release Hash`)
    with `ELIGIBLE` vs `INELIGIBLE` verdicts.
  - Golden Principles v4.0 locks: open blocker (`Open blocker FAM-A-09`) and skipped/deleted/weakened scenario
    (`Skipped or weakened test detected (1 skipped)`) keep `Gate B: RED / BLOCKED`.
  - Read-only Gate A breaker (`HALTED (0 retries remaining)`) & learning returns (`MISSING_CARD_SPEC` -> `Intention / Spec`).
  - Live HTTP login + <= 3-click Evidence Drawer inspection + learning-returns filter + stateless post-restart check.
"""

from __future__ import annotations

import ast
import json
import pathlib
import threading
import urllib.error
import urllib.parse
import urllib.request
from wsgiref.simple_server import make_server

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCKED_FEATURE = ROOT / "features" / "run_ledger_and_evidence.feature"
BACKLOG_FEATURE = ROOT / "features" / "backlog" / "aoui_5.feature"


def _sample_run_ledger_provider():
    from aoui import run_ledger as RL

    # 1. Eligible card FAM-A-12 / PR-112
    run_12 = RL.WorkflowRunVisibilityInput(
        run_id="RUN-112",
        card_key="FAM-A-12",
        family="FAM-A",
        chief_role="chief-fam-a",
        gate_a_passed=True,
        tdd_ratchet_passed=True,
        gate_b_proof=RL.GateBProofInput(
            ci_green=True,
            bundle_coverage_pct=91.0,
            min_module_coverage_pct=88.0,
            passed_scenarios=28,
            skipped_scenarios=0,
            deleted_scenarios=0,
            weakened_scenarios=0,
            leak_scan_clean=True,
            open_blockers=(),
        ),
        lineage=RL.LineageChainInput(
            charter_id="CHARTER-FAM-A-2026",
            spec_tag="@UC-AOUI-02",
            card_key="FAM-A-12",
            run_id="RUN-112",
            pr_ref="PR-112",
            release_hash="rel-9f8e7d6c",
        ),
        raw_diagnostics=(
            "Completed cleanly\n"
            "Traceback (most recent call last):\n"
            '  File "/home/secretuser/internal/worker.py", line 88, in _step\n'
            "RuntimeError: internal stack detail must never leak"
        ),
    )

    # 2. Open blocker card FAM-A-14 / PR-114 (open blocker FAM-A-09)
    run_14 = RL.WorkflowRunVisibilityInput(
        run_id="RUN-114",
        card_key="FAM-A-14",
        family="FAM-A",
        chief_role="chief-fam-a",
        gate_a_passed=True,
        tdd_ratchet_passed=True,
        gate_b_proof=RL.GateBProofInput(
            ci_green=True,
            bundle_coverage_pct=92.0,
            min_module_coverage_pct=89.0,
            passed_scenarios=19,
            skipped_scenarios=0,
            deleted_scenarios=0,
            weakened_scenarios=0,
            leak_scan_clean=True,
            open_blockers=("FAM-A-09",),
        ),
        lineage=RL.LineageChainInput(
            charter_id="CHARTER-FAM-A-2026",
            spec_tag="@UC-AOUI-02",
            card_key="FAM-A-14",
            run_id="RUN-114",
            pr_ref="PR-114",
            release_hash="PENDING",
        ),
    )

    # 3. Skipped regression scenario card FAM-A-16 / PR-116
    run_16 = RL.WorkflowRunVisibilityInput(
        run_id="RUN-116",
        card_key="FAM-A-16",
        family="FAM-A",
        chief_role="chief-fam-a",
        gate_a_passed=True,
        tdd_ratchet_passed=True,
        gate_b_proof=RL.GateBProofInput(
            ci_green=True,
            bundle_coverage_pct=90.0,
            min_module_coverage_pct=87.0,
            passed_scenarios=21,
            skipped_scenarios=1,
            deleted_scenarios=0,
            weakened_scenarios=0,
            leak_scan_clean=True,
            open_blockers=(),
        ),
        lineage=RL.LineageChainInput(
            charter_id="CHARTER-FAM-A-2026",
            spec_tag="@UC-AOUI-02",
            card_key="FAM-A-16",
            run_id="RUN-116",
            pr_ref="PR-116",
            release_hash="PENDING",
        ),
    )

    # 4. Tripped Gate A breaker & learning return RUN-209
    breaker_209 = RL.GateABreakerInput(
        state="HALTED",
        retries_remaining=0,
        raw_cause="missing card specification in intake draft",
    )
    lr_209 = RL.LearningReturnInput(
        run_id="RUN-209",
        family="FAM-A",
        raw_cause="missing card specification in intake draft",
        target_stage="Intention / Spec",
        breaker=breaker_209,
    )
    run_209 = RL.WorkflowRunVisibilityInput(
        run_id="RUN-209",
        card_key="FAM-A-19",
        family="FAM-A",
        chief_role="chief-fam-a",
        gate_a_passed=False,
        tdd_ratchet_passed=False,
        gate_b_proof=RL.GateBProofInput(
            ci_green=False,
            bundle_coverage_pct=0.0,
            min_module_coverage_pct=0.0,
            passed_scenarios=0,
        ),
        lineage=RL.LineageChainInput(
            charter_id="CHARTER-FAM-A-2026",
            spec_tag="@UC-AOUI-02",
            card_key="FAM-A-19",
            run_id="RUN-209",
            pr_ref="NONE",
            release_hash="NONE",
        ),
        breaker=breaker_209,
        learning_return=lr_209,
    )

    return RL.InMemoryRunLedgerProvider(runs=(run_12, run_14, run_16, run_209))


def test_aoui_5_gherkin_specs_and_strict_decoupling():
    assert LOCKED_FEATURE.is_file()
    assert BACKLOG_FEATURE.is_file()
    locked_txt = LOCKED_FEATURE.read_text(encoding="utf-8")
    for tok in (
        "@UC-AOUI-02",
        "@AOUI-FS-02",
        "@AOUI-F03",
        "Card -> Chief Role -> Gate A: PASS -> TDD Ratchet: PASS -> Gate B: PASS",
        "Open blocker FAM-A-09",
        "Skipped or weakened test detected (1 skipped)",
        "HALTED (0 retries remaining)",
        "MISSING_CARD_SPEC",
        "Intention / Spec",
    ):
        assert tok in locked_txt
    assert "@AOUI-5" in BACKLOG_FEATURE.read_text(encoding="utf-8")

    mod_path = ROOT / "src" / "aoui" / "run_ledger.py"
    assert mod_path.is_file(), "src/aoui/run_ledger.py missing"
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("orchestrator")
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("orchestrator")


def test_aoui_5_eligible_milestones_lineage_drawer_and_stack_trace_stripping():
    provider = _sample_run_ledger_provider()
    runs1 = provider.list_runs(family="FAM-A")
    runs2 = provider.list_runs(family="FAM-A")
    assert runs1 == runs2  # idempotent read-only projection

    r12 = next(r for r in runs1 if r["card_key"] == "FAM-A-12")
    assert r12["milestone_chain"] == "Card -> Chief Role -> Gate A: PASS -> TDD Ratchet: PASS -> Gate B: PASS"
    assert r12["gate_b_label"] == "Gate B: PASS"
    assert r12["eligibility_status"] == "ELIGIBLE"
    assert "Traceback" not in json.dumps(r12)
    assert "worker.py" not in json.dumps(r12)

    drawer = provider.get_evidence_drawer("FAM-A-12")
    assert drawer is not None
    assert drawer["read_only"] is True
    assert drawer["eligibility_status"] == "ELIGIBLE"
    assert drawer["lineage"]["charter_id"] == "CHARTER-FAM-A-2026"
    assert drawer["lineage"]["spec_tag"] == "@UC-AOUI-02"
    assert drawer["lineage"]["card_key"] == "FAM-A-12"
    assert drawer["lineage"]["run_id"] == "RUN-112"
    assert drawer["lineage"]["pr_ref"] == "PR-112"
    assert drawer["lineage"]["release_hash"] == "rel-9f8e7d6c"
    assert drawer["blocking_reasons"] == []


def test_aoui_5_open_blocker_and_skipped_test_keep_gate_b_red_and_ineligible():
    from aoui import run_ledger as RL

    provider = _sample_run_ledger_provider()

    drawer_14 = provider.get_evidence_drawer("FAM-A-14")
    assert drawer_14 is not None
    assert drawer_14["gate_b_label"] == "Gate B: RED / BLOCKED"
    assert drawer_14["eligibility_status"] == "INELIGIBLE"
    assert "Open blocker FAM-A-09" in drawer_14["blocking_reasons"]

    drawer_16 = provider.get_evidence_drawer("FAM-A-16")
    assert drawer_16 is not None
    assert drawer_16["gate_b_label"] == "Gate B: RED / BLOCKED"
    assert drawer_16["eligibility_status"] == "INELIGIBLE"
    assert "Skipped or weakened test detected (1 skipped)" in drawer_16["blocking_reasons"]

    # Coverage below 85%, red CI, leak finding, deleted/weakened tests also fail Gate B
    low_eval = RL.evaluate_gate_b_proof(
        RL.GateBProofInput(
            ci_green=False,
            bundle_coverage_pct=82.0,
            min_module_coverage_pct=79.5,
            passed_scenarios=10,
            skipped_scenarios=0,
            deleted_scenarios=1,
            weakened_scenarios=1,
            leak_scan_clean=False,
            open_blockers=(),
        )
    )
    assert low_eval["eligible"] is False
    assert low_eval["gate_b_label"] == "Gate B: RED / BLOCKED"
    assert len(low_eval["blocking_reasons"]) >= 4


def test_aoui_5_read_only_breaker_learning_returns_and_fail_closed_validation():
    from aoui import run_ledger as RL

    provider = _sample_run_ledger_provider()
    returns = provider.list_learning_returns(family="FAM-A")
    assert len(returns) == 1
    lr = returns[0]
    assert lr["read_only"] is True
    assert lr["run_id"] == "RUN-209"
    assert lr["breaker_display"] == "HALTED (0 retries remaining)"
    assert lr["translated_cause"] == "MISSING_CARD_SPEC"
    assert lr["target_stage"] == "Intention / Spec"

    # Routing and Harness cause translation
    assert RL.translate_failure_cause("missing routing tier decision") == "ROUTING_DECISION_MISSING"
    assert RL.translate_failure_cause("harness timeout on runner") == "HARNESS_EXECUTION_FAILURE"
    assert RL.translate_failure_cause("custom_policy_drift") == "CUSTOM_POLICY_DRIFT"

    # Fail-closed input validation
    with pytest.raises(ValueError):
        RL.GateBProofInput(ci_green=True, bundle_coverage_pct=105.0, min_module_coverage_pct=90.0, passed_scenarios=1).validate()
    with pytest.raises(ValueError):
        RL.GateBProofInput(ci_green=True, bundle_coverage_pct=90.0, min_module_coverage_pct=90.0, passed_scenarios=-1).validate()
    with pytest.raises(ValueError):
        RL.GateABreakerInput(state="INVALID_STATE", retries_remaining=0).validate()
    with pytest.raises(ValueError):
        RL.LearningReturnInput(run_id="RUN-1", family="FAM-A", raw_cause="x", target_stage="UnknownStage").validate()
    with pytest.raises(ValueError):
        RL.LineageChainInput(charter_id="", spec_tag="@UC-1", card_key="C-1", run_id="R-1", pr_ref="PR-1").validate()


def test_aoui_5_live_http_login_3_click_drawer_journey_and_post_restart_persistence(tmp_path: pathlib.Path):
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod

    users_file = tmp_path / "users.json"
    pw_hash = auth_mod.hash_password("viewer-pass-9999", salt_hex="aabbccddeeff00112233445566778899")
    users_file.write_text(
        json.dumps(
            {
                "users": [
                    {"username": "viewer", "role": "viewer", "password_hash": pw_hash},
                    {"username": "rm", "role": "release-manager", "password_hash": pw_hash},
                ]
            }
        ),
        encoding="utf-8",
    )
    cfg = cfg_mod.load_config(
        {
            "AOUI_SESSION_SECRET": "s" * 40,
            "AOUI_AUTH_USER_FILE": str(users_file),
        }
    )

    def _run_session_checks() -> tuple[str, dict]:
        wsgi_app = app_mod.create_app(
            cfg,
            run_ledger_provider=_sample_run_ledger_provider(),
            audit_sink=lambda _e: None,
        )
        server = make_server("127.0.0.1", 0, wsgi_app)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            form = urllib.parse.urlencode({"username": "viewer", "password": "viewer-pass-9999"}).encode("utf-8")

            class _NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    return None

            opener = urllib.request.build_opener(_NoRedirect)
            # Click 1: real login
            with pytest.raises(urllib.error.HTTPError) as redir:
                opener.open(urllib.request.Request(f"{base}/auth/login", data=form, method="POST"), timeout=5)
            cookie = redir.value.headers.get("Set-Cookie", "").split(";", 1)[0]

            # Click 2: open workspace + select FAM-A-12 Evidence Drawer
            with urllib.request.urlopen(
                urllib.request.Request(f"{base}/?selected_card=FAM-A-12", headers={"Cookie": cookie}),
                timeout=5,
            ) as resp:
                html_12 = resp.read().decode("utf-8")
            assert "Card -&gt; Chief Role -&gt; Gate A: PASS -&gt; TDD Ratchet: PASS -&gt; Gate B: PASS" in html_12
            assert "CHARTER-FAM-A-2026" in html_12
            assert "@UC-AOUI-02" in html_12
            assert "PR-112" in html_12
            assert "ELIGIBLE" in html_12
            assert "<form" not in html_12.lower()

            # Click 3: select blocked card FAM-A-14 and learning-returns filter
            with urllib.request.urlopen(
                urllib.request.Request(
                    f"{base}/?selected_card=FAM-A-14&filter=learning-returns",
                    headers={"Cookie": cookie},
                ),
                timeout=5,
            ) as resp_blk:
                html_blk = resp_blk.read().decode("utf-8")
            assert "Gate B: RED / BLOCKED" in html_blk
            assert "INELIGIBLE" in html_blk
            assert "Open blocker FAM-A-09" in html_blk
            assert "HALTED (0 retries remaining)" in html_blk
            assert "MISSING_CARD_SPEC" in html_blk
            assert "Intention / Spec" in html_blk
            assert "<form" not in html_blk.lower()

            # JSON APIs: /api/v1/runs (+ ETag 304), /api/v1/runs/drawer, /api/v1/learning-returns, 405 on POST
            with urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/runs?family=FAM-A", headers={"Cookie": cookie}),
                timeout=5,
            ) as runs_resp:
                etag = runs_resp.headers.get("ETag")
                runs_json = json.loads(runs_resp.read().decode("utf-8"))
            assert etag
            assert runs_json["read_only"] is True
            assert len(runs_json["runs"]) == 4

            with pytest.raises(urllib.error.HTTPError) as not_mod:
                urllib.request.urlopen(
                    urllib.request.Request(
                        f"{base}/api/v1/runs?family=FAM-A",
                        headers={"Cookie": cookie, "If-None-Match": etag},
                    ),
                    timeout=5,
                )
            assert not_mod.value.code == 304

            with urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/runs/drawer?card=FAM-A-16", headers={"Cookie": cookie}),
                timeout=5,
            ) as dr_resp:
                dr_json = json.loads(dr_resp.read().decode("utf-8"))
            assert "Skipped or weakened test detected (1 skipped)" in dr_json["drawer"]["blocking_reasons"]

            with pytest.raises(urllib.error.HTTPError) as missing_dr:
                urllib.request.urlopen(
                    urllib.request.Request(f"{base}/api/v1/runs/drawer?card=NOPE-99", headers={"Cookie": cookie}),
                    timeout=5,
                )
            assert missing_dr.value.code == 404

            with urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/learning-returns?family=FAM-A", headers={"Cookie": cookie}),
                timeout=5,
            ) as lr_resp:
                lr_json = json.loads(lr_resp.read().decode("utf-8"))
            assert lr_json["learning_returns"][0]["translated_cause"] == "MISSING_CARD_SPEC"

            with pytest.raises(urllib.error.HTTPError) as post_err:
                urllib.request.urlopen(
                    urllib.request.Request(f"{base}/api/v1/runs", data=b"{}", headers={"Cookie": cookie}, method="POST"),
                    timeout=5,
                )
            assert post_err.value.code == 405

            return html_12, dr_json
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    # First run + simulated stateless server restart produce identical projections
    html_before, drawer_before = _run_session_checks()
    html_after, drawer_after = _run_session_checks()
    assert html_before == html_after
    assert drawer_before == drawer_after
