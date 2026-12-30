"""RED-first unit, acceptance, and live HTTP UI journey tests for AOUI-1 Epic completion.

Covers:
  - Gherkin specs (`features/backlog/aoui_1.feature`, `features/run_ledger_and_evidence.feature`,
    `features/plan_and_dependency_graph.feature`) and strict AST decoupling from orchestrator runtime.
  - AOUI-F03 (`src/aoui/run_ledger.py`): Domain run milestone ledger, Gate A/B evidence & lineage drawer,
    Golden Principles v4.0 Gate B locks (open blocker, skipped/deleted/weakened tests, >=85% bundle & module
    coverage, zero-leak scan), and read-only Gate A breaker / learning returns.
  - AOUI-F04 (`src/aoui/plan_graph.py`): Cross-family blocker matrix, topological sort & critical-path slack
    (`0d`), missing upstream dependency (`MISSING_DEPENDENCY` + `Gate A: HALTED`), Tarjan directed cycle
    isolation (`DEPENDENCY_CYCLE`), and keyboard toggle to server-rendered orthogonal inline SVG DAG.
  - End-to-end live WSGI HTTP login journey, RBAC read-only enforcement, ETag `304`, `< 150 ms` render,
    and post-restart stateless disposability.
"""

from __future__ import annotations

import ast
import json
import pathlib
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

RUN_LEDGER_FEATURE = ROOT / "features" / "run_ledger_and_evidence.feature"
PLAN_GRAPH_FEATURE = ROOT / "features" / "plan_and_dependency_graph.feature"
BACKLOG_AOUI_1_FEATURE = ROOT / "features" / "backlog" / "aoui_1.feature"


def _sample_run_ledger_provider():
    from aoui import run_ledger as RL

    records = (
        RL.RunLedgerRecord(
            card_key="FAM-A-12",
            family="FAM-A",
            pull_request="PR-112",
            run_id="RUN-112",
            charter="FAM-A Delivery Charter",
            spec_ref="@UC-AOUI-02",
            chief_role="chief-fam-a",
            release_hash="rel-112a",
            steps_completed=True,
            gate_a_passed=True,
            tdd_ratchet_passed=True,
            ci_green=True,
            bundle_coverage_pct=91.0,
            min_module_coverage_pct=88.0,
            passed_scenarios=28,
            skipped_scenarios=0,
            deleted_scenarios=0,
            weakened_scenarios=0,
            zero_leak_clean=True,
            open_blockers=(),
        ),
        RL.RunLedgerRecord(
            card_key="FAM-A-14",
            family="FAM-A",
            pull_request="PR-114",
            run_id="RUN-114",
            charter="FAM-A Delivery Charter",
            spec_ref="@UC-AOUI-02",
            chief_role="chief-fam-a",
            release_hash="",
            steps_completed=True,
            gate_a_passed=True,
            tdd_ratchet_passed=True,
            ci_green=True,
            bundle_coverage_pct=92.0,
            min_module_coverage_pct=89.0,
            passed_scenarios=24,
            skipped_scenarios=0,
            deleted_scenarios=0,
            weakened_scenarios=0,
            zero_leak_clean=True,
            open_blockers=("FAM-A-09",),
        ),
        RL.RunLedgerRecord(
            card_key="FAM-A-16",
            family="FAM-A",
            pull_request="PR-116",
            run_id="RUN-116",
            charter="FAM-A Delivery Charter",
            spec_ref="@UC-AOUI-02",
            chief_role="chief-fam-a",
            release_hash="",
            steps_completed=True,
            gate_a_passed=True,
            tdd_ratchet_passed=False,
            ci_green=True,
            bundle_coverage_pct=90.0,
            min_module_coverage_pct=87.0,
            passed_scenarios=19,
            skipped_scenarios=1,
            deleted_scenarios=0,
            weakened_scenarios=0,
            zero_leak_clean=True,
            open_blockers=(),
        ),
    )
    returns = (
        RL.LearningReturnRecord(
            run_id="RUN-209",
            family="FAM-A",
            breaker_tripped=True,
            retries_remaining=0,
            cause_code="MISSING_CARD_SPEC",
            target_stage="Intention / Spec",
            detail="Card specification missing acceptance criteria",
        ),
    )
    return RL.InMemoryRunLedgerProvider(runs=records, learning_returns=returns)


def _sample_plan_graph_provider():
    from aoui import plan_graph as PG

    cards = (
        PG.PlanCardNode(
            card_key="FAM-A-12",
            family="FAM-A",
            pull_request="PR-112",
            pr_red=True,
            gate_a="PASS",
            gate_b="RED",
            duration_days=2,
            blocked_by=(),
            complexity_band="S2",
        ),
        PG.PlanCardNode(
            card_key="FAM-B-04",
            family="FAM-B",
            pull_request="PR-204",
            pr_red=False,
            gate_a="PASS",
            gate_b="PASS",
            duration_days=2,
            blocked_by=("FAM-A-12",),
            complexity_band="S2",
        ),
        PG.PlanCardNode(
            card_key="FAM-A-18",
            family="FAM-A",
            pull_request="",
            pr_red=False,
            gate_a="PASS",
            gate_b="PASS",
            duration_days=1,
            blocked_by=("FAM-A-99",),
            complexity_band="S1",
        ),
        PG.PlanCardNode(
            card_key="FAM-A-15",
            family="FAM-A",
            pull_request="",
            pr_red=False,
            gate_a="PASS",
            gate_b="PASS",
            duration_days=1,
            blocked_by=("FAM-B-08",),
            complexity_band="S2",
        ),
        PG.PlanCardNode(
            card_key="FAM-B-08",
            family="FAM-B",
            pull_request="",
            pr_red=False,
            gate_a="PASS",
            gate_b="PASS",
            duration_days=1,
            blocked_by=("FAM-A-15",),
            complexity_band="S2",
        ),
        PG.PlanCardNode(
            card_key="FAM-C-01",
            family="FAM-C",
            pull_request="PR-301",
            pr_red=False,
            gate_a="PASS",
            gate_b="PASS",
            duration_days=1,
            blocked_by=(),
            complexity_band="S1",
        ),
    )
    return PG.InMemoryPlanGraphProvider(cards=cards)


def test_aoui_1_gherkin_specs_lint_and_strict_decoupling():
    import gherkin_lint

    for feat in (RUN_LEDGER_FEATURE, PLAN_GRAPH_FEATURE, BACKLOG_AOUI_1_FEATURE):
        assert feat.is_file(), f"Missing Gherkin file: {feat}"
        res = gherkin_lint.lint(feat.read_text(encoding="utf-8"))
        assert res["ok"], f"Gherkin lint failed for {feat}: {res['errors']}"

    backlog_txt = BACKLOG_AOUI_1_FEATURE.read_text(encoding="utf-8")
    for tag in ("@AOUI-1", "@UC-AOUI-02", "@UC-AOUI-03", "@AOUI-F03", "@AOUI-F04", "@kaneo-backlog"):
        assert tag in backlog_txt

    for mod_name in ("run_ledger.py", "plan_graph.py"):
        mod_path = ROOT / "src" / "aoui" / mod_name
        assert mod_path.is_file(), f"Missing module: {mod_path}"
        tree = ast.parse(mod_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("orchestrator")
            elif isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("orchestrator")


def test_aoui_1_run_ledger_milestones_gate_b_locks_and_learning_returns():
    from aoui import run_ledger as RL

    provider = _sample_run_ledger_provider()
    snap1 = provider.snapshot()
    snap2 = provider.snapshot()
    assert snap1 == snap2  # idempotent read-only projection
    assert snap1["read_only"] is True

    by_card = {r["card_key"]: r for r in snap1["runs"]}

    # Scenario 1: Eligible card displays domain milestones, full lineage, and green Gate B proof
    r12 = by_card["FAM-A-12"]
    assert r12["milestones"] == "Card -> Chief Role -> Gate A: PASS -> TDD Ratchet: PASS -> Gate B: PASS"
    assert r12["gate_b_display"] == "Gate B: PASS"
    assert r12["eligibility"] == "ELIGIBLE"
    drawer12 = provider.get_evidence_drawer("FAM-A-12")
    assert drawer12 is not None
    assert drawer12["charter"] == "FAM-A Delivery Charter"
    assert drawer12["specification"] == "@UC-AOUI-02"
    assert drawer12["card"] == "FAM-A-12"
    assert drawer12["run"] == "RUN-112"
    assert drawer12["pull_request"] == "PR-112"
    assert drawer12["eligibility"] == "ELIGIBLE"

    # Scenario 2: Open blocker keeps Gate B red and ineligible despite passing test coverage
    r14 = by_card["FAM-A-14"]
    assert r14["gate_b_display"] == "Gate B: RED / BLOCKED"
    assert r14["eligibility"] == "INELIGIBLE"
    assert "Open blocker FAM-A-09" in r14["blocking_reasons"]

    # Scenario 3: Skipped or weakened scenario fails Gate B
    r16 = by_card["FAM-A-16"]
    assert r16["gate_b_display"] == "Gate B: RED / BLOCKED"
    assert r16["eligibility"] == "INELIGIBLE"
    assert "Skipped or weakened test detected (1 skipped)" in r16["blocking_reasons"]

    # Additional Golden Principles v4.0 failure branches (coverage <85%, deleted, weakened, zero-leak, CI red)
    low_cov = RL.project_run_record(
        RL.RunLedgerRecord(
            card_key="FAM-A-20",
            family="FAM-A",
            pull_request="PR-120",
            run_id="RUN-120",
            charter="Charter",
            spec_ref="@UC-AOUI-02",
            chief_role="chief-fam-a",
            release_hash="",
            steps_completed=False,
            gate_a_passed=False,
            tdd_ratchet_passed=False,
            ci_green=False,
            bundle_coverage_pct=82.0,
            min_module_coverage_pct=79.5,
            passed_scenarios=10,
            skipped_scenarios=0,
            deleted_scenarios=1,
            weakened_scenarios=1,
            zero_leak_clean=False,
            open_blockers=(),
        )
    )
    assert low_cov["eligibility"] == "INELIGIBLE"
    assert low_cov["gate_b_display"] == "Gate B: RED / BLOCKED"
    assert len(low_cov["blocking_reasons"]) >= 5

    # Scenario 4: Tripped Gate A breaker and learning return appear read-only with translated cause
    ret = snap1["learning_returns"][0]
    assert ret["run_id"] == "RUN-209"
    assert ret["breaker_state"] == "HALTED (0 retries remaining)"
    assert ret["translated_cause"] == "MISSING_CARD_SPEC"
    assert ret["target_stage"] == "Intention / Spec"
    assert ret["read_only"] is True

    # Unknown card returns None
    assert provider.get_evidence_drawer("NO-SUCH-CARD") is None

    # Fail-closed validation on invalid records
    with pytest.raises(ValueError):
        RL.RunLedgerRecord(
            card_key="",
            family="FAM-A",
            pull_request="PR-1",
            run_id="RUN-1",
            charter="C",
            spec_ref="@UC",
            chief_role="chief",
            release_hash="",
            steps_completed=True,
            gate_a_passed=True,
            tdd_ratchet_passed=True,
            ci_green=True,
            bundle_coverage_pct=90.0,
            min_module_coverage_pct=90.0,
            passed_scenarios=1,
            skipped_scenarios=0,
            deleted_scenarios=0,
        ).validate()
    with pytest.raises(ValueError):
        RL.RunLedgerRecord(
            card_key="FAM-A-1",
            family="FAM-A",
            pull_request="PR-1",
            run_id="RUN-1",
            charter="C",
            spec_ref="@UC",
            chief_role="chief",
            release_hash="",
            steps_completed=True,
            gate_a_passed=True,
            tdd_ratchet_passed=True,
            ci_green=True,
            bundle_coverage_pct=105.0,
            min_module_coverage_pct=90.0,
            passed_scenarios=1,
            skipped_scenarios=0,
            deleted_scenarios=0,
        ).validate()
    with pytest.raises(ValueError):
        RL.RunLedgerRecord(
            card_key="FAM-A-1",
            family="FAM-A",
            pull_request="PR-1",
            run_id="RUN-1",
            charter="C",
            spec_ref="@UC",
            chief_role="chief",
            release_hash="",
            steps_completed=True,
            gate_a_passed=True,
            tdd_ratchet_passed=True,
            ci_green=True,
            bundle_coverage_pct=90.0,
            min_module_coverage_pct=90.0,
            passed_scenarios=-1,
            skipped_scenarios=0,
            deleted_scenarios=0,
        ).validate()
    with pytest.raises(ValueError):
        RL.LearningReturnRecord(
            run_id="RUN-9",
            family="FAM-A",
            breaker_tripped=True,
            retries_remaining=0,
            cause_code="ERR",
            target_stage="Unsupported Stage",
        ).validate()
    with pytest.raises(ValueError):
        RL.LearningReturnRecord(
            run_id="RUN-9",
            family="FAM-A",
            breaker_tripped=True,
            retries_remaining=-1,
            cause_code="ERR",
            target_stage="Routing",
        ).validate()


def test_aoui_1_plan_graph_critical_path_missing_dep_cycles_and_svg_dag():
    from aoui import plan_graph as PG

    provider = _sample_plan_graph_provider()

    # Scenario 1: Upstream red PR marks downstream cross-family card blocked on the critical path
    fam_b_plan = provider.snapshot(family="FAM-B", view="matrix")
    by_b = {n["card_key"]: n for n in fam_b_plan["nodes"]}
    b04 = by_b["FAM-B-04"]
    assert b04["status"] == "RED / BLOCKED"
    assert "Blocked by FAM-A-12 (PR-112 RED)" in b04["upstream_locks"]
    assert b04["slack_display"] == "0d"

    # Scenario 2: Missing upstream dependency flags integrity error and shows Gate A halted
    fam_a_plan = provider.snapshot(family="FAM-A", view="matrix")
    by_a = {n["card_key"]: n for n in fam_a_plan["nodes"]}
    a18 = by_a["FAM-A-18"]
    assert "MISSING_DEPENDENCY: FAM-A-99" in a18["integrity_badges"]
    assert a18["gate_status"] == "Gate A: HALTED"
    assert a18["status"] == "RED / BLOCKED"

    # Scenario 3: Circular dependency across cards is detected and isolated from critical-path calculation
    full_plan = provider.snapshot(view="matrix")
    assert provider.snapshot(view="matrix") == full_plan  # idempotent
    by_all = {n["card_key"]: n for n in full_plan["nodes"]}
    assert "DEPENDENCY_CYCLE" in by_all["FAM-A-15"]["fault_badges"]
    assert "DEPENDENCY_CYCLE" in by_all["FAM-B-08"]["fault_badges"]
    assert by_all["FAM-A-15"]["in_cycle"] is True
    assert by_all["FAM-B-08"]["in_cycle"] is True
    # Acyclic card FAM-C-01 (duration 1 vs critical horizon 4) continues to compute non-null slack ("3d")
    assert by_all["FAM-C-01"]["in_cycle"] is False
    assert by_all["FAM-C-01"]["slack_display"] == "3d"

    # Scenario 4: Keyboard toggle to Dependency DAG renders topological order & identical indicators in SVG
    dag_plan = provider.snapshot(view="dag", selected_card="FAM-B-04")
    topo = dag_plan["topological_order"]
    assert topo.index("FAM-A-12") < topo.index("FAM-B-04")
    html_dag = PG.render_plan_workspace_html(dag_plan)
    assert "<svg" in html_dag
    assert html_dag.index('data-card="FAM-A-12"') < html_dag.index('data-card="FAM-B-04"')
    assert "RED / BLOCKED" in html_dag
    assert "0d" in html_dag
    assert 'aria-current="page"' in html_dag
    assert "<form" not in html_dag.lower()

    # Fail-closed validation on invalid plan inputs and duplicate card keys
    with pytest.raises(ValueError):
        provider.snapshot(view="unsupported-canvas")
    with pytest.raises(ValueError):
        PG.PlanCardNode(card_key="", family="FAM-A").validate()
    with pytest.raises(ValueError):
        PG.PlanCardNode(card_key="FAM-A-1", family="FAM-A", duration_days=0).validate()
    with pytest.raises(ValueError):
        PG.PlanCardNode(card_key="FAM-A-1", family="FAM-A", complexity_band="S9").validate()
    with pytest.raises(ValueError):
        PG.InMemoryPlanGraphProvider(
            cards=(
                PG.PlanCardNode(card_key="DUP-1", family="FAM-A"),
                PG.PlanCardNode(card_key="DUP-1", family="FAM-A"),
            )
        )


def test_aoui_1_live_http_ui_journey_evidence_drawer_plan_toggle_rbac_and_restart(tmp_path: pathlib.Path):
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    users_file = tmp_path / "users.json"
    pw_hash = auth_mod.hash_password("epic-pass-9012", salt_hex="aabbccddeeff00112233445566778899")
    users_file.write_text(
        json.dumps(
            {
                "users": [
                    {"username": "viewer", "role": "viewer", "password_hash": pw_hash},
                    {"username": "rm", "role": "release-manager", "password_hash": pw_hash},
                    {"username": "owner", "role": "owner", "password_hash": pw_hash},
                ]
            }
        ),
        encoding="utf-8",
    )
    cfg = cfg_mod.load_config(
        {
            "AOUI_SESSION_SECRET": "e" * 40,
            "AOUI_AUTH_USER_FILE": str(users_file),
        }
    )
    adapter = la.InMemoryReadOnlyLedgerAdapter(
        rows=[la.DeliveryRow("FAM-A-12", "FAM-A", "Verify", "PASS", "PASS", "chief-fam-a", "Verified PR-112")]
    )

    def _build_app():
        return app_mod.create_app(
            cfg,
            adapter=adapter,
            run_ledger_provider=_sample_run_ledger_provider(),
            plan_graph_provider=_sample_plan_graph_provider(),
            audit_sink=lambda _e: None,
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

        # Unauthenticated /plan redirects same-origin to /login; API endpoints return 401
        with pytest.raises(urllib.error.HTTPError) as unauth_plan:
            no_redir.open(urllib.request.Request(f"{base}/plan"), timeout=5)
        assert unauth_plan.value.code == 302
        assert unauth_plan.value.headers.get("Location") == "/login"

        for api_ep in ("/api/v1/runs", "/api/v1/plan"):
            with pytest.raises(urllib.error.HTTPError) as unauth_api:
                urllib.request.urlopen(f"{base}{api_ep}", timeout=5)
            assert unauth_api.value.code == 401

        # Sign in as viewer via real POST /auth/login
        form = urllib.parse.urlencode({"username": "viewer", "password": "epic-pass-9012"}).encode("utf-8")
        with pytest.raises(urllib.error.HTTPError) as login_redir:
            no_redir.open(urllib.request.Request(f"{base}/auth/login", data=form, method="POST"), timeout=5)
        cookie = login_redir.value.headers.get("Set-Cookie", "").split(";", 1)[0]

        # 1. Inspect FAM-A-12 in Run Ledger + Evidence Drawer (<= 1 click from `/`) under 150ms
        t0 = time.perf_counter()
        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/?card=FAM-A-12&returns=1", headers={"Cookie": cookie}), timeout=5
        ) as resp:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            w1_html = resp.read().decode("utf-8")
        assert elapsed_ms <= 150.0
        for expected in (
            "Card -&gt; Chief Role -&gt; Gate A: PASS -&gt; TDD Ratchet: PASS -&gt; Gate B: PASS",
            "FAM-A Delivery Charter",
            "@UC-AOUI-02",
            "FAM-A-12",
            "PR-112",
            "ELIGIBLE",
            "RUN-209",
            "HALTED (0 retries remaining)",
            "MISSING_CARD_SPEC",
            "Intention / Spec",
        ):
            assert expected in w1_html, f"Missing {expected!r} in W1 HTML"
        assert "<form" not in w1_html.lower()

        # 2. Inspect blocked card FAM-A-14 drawer
        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/?card=FAM-A-14", headers={"Cookie": cookie}), timeout=5
        ) as resp2:
            w1_blocked_html = resp2.read().decode("utf-8")
        assert "Gate B: RED / BLOCKED" in w1_blocked_html
        assert "INELIGIBLE" in w1_blocked_html
        assert "Open blocker FAM-A-09" in w1_blocked_html

        # 3. Open W2 Plan & Dependency Graph (Blocker Matrix default, then keyboard toggle to Dependency DAG)
        with urllib.request.urlopen(
            urllib.request.Request(
                f"{base}/plan?family=FAM-B&view=matrix&card=FAM-B-04", headers={"Cookie": cookie}
            ),
            timeout=5,
        ) as resp_matrix:
            matrix_html = resp_matrix.read().decode("utf-8")
        assert "Blocker Matrix" in matrix_html
        assert "Blocked by FAM-A-12 (PR-112 RED)" in matrix_html
        assert "0d" in matrix_html
        assert "/plan?family=FAM-B&amp;view=dag&amp;card=FAM-B-04" in matrix_html
        assert "<form" not in matrix_html.lower()

        with urllib.request.urlopen(
            urllib.request.Request(
                f"{base}/plan?family=FAM-B&view=dag&card=FAM-B-04", headers={"Cookie": cookie}
            ),
            timeout=5,
        ) as resp_dag:
            dag_html = resp_dag.read().decode("utf-8")
        assert "<svg" in dag_html
        assert "FAM-B-04" in dag_html
        assert "RED / BLOCKED" in dag_html
        assert "0d" in dag_html

        # 4. API endpoints support ETag 304, fail closed on bad params / unknown card, and reject writes
        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/runs?card=FAM-A-12", headers={"Cookie": cookie}), timeout=5
        ) as api_runs:
            runs_etag = api_runs.headers.get("ETag")
            runs_payload = json.loads(api_runs.read().decode("utf-8"))
        assert runs_payload["selected_drawer"]["card"] == "FAM-A-12"
        assert runs_etag

        with pytest.raises(urllib.error.HTTPError) as runs_304:
            urllib.request.urlopen(
                urllib.request.Request(
                    f"{base}/api/v1/runs?card=FAM-A-12",
                    headers={"Cookie": cookie, "If-None-Match": runs_etag},
                ),
                timeout=5,
            )
        assert runs_304.value.code == 304

        with pytest.raises(urllib.error.HTTPError) as missing_card:
            urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/runs?card=NOPE", headers={"Cookie": cookie}), timeout=5
            )
        assert missing_card.value.code == 404

        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/plan?view=dag", headers={"Cookie": cookie}), timeout=5
        ) as api_plan:
            plan_etag = api_plan.headers.get("ETag")
            plan_payload = json.loads(api_plan.read().decode("utf-8"))
        assert plan_payload["view"] == "dag"
        assert plan_etag

        with pytest.raises(urllib.error.HTTPError) as plan_304:
            urllib.request.urlopen(
                urllib.request.Request(
                    f"{base}/api/v1/plan?view=dag",
                    headers={"Cookie": cookie, "If-None-Match": plan_etag},
                ),
                timeout=5,
            )
        assert plan_304.value.code == 304

        for bad_url in (f"{base}/api/v1/plan?view=bogus", f"{base}/plan?view=bogus"):
            with pytest.raises(urllib.error.HTTPError) as bad_view:
                urllib.request.urlopen(
                    urllib.request.Request(bad_url, headers={"Cookie": cookie}), timeout=5
                )
            assert bad_view.value.code == 400

        owner_tok = auth_mod.issue_session_token(role="owner", actor="owner", secret=cfg.session_secret)
        for ep in ("/api/v1/runs", "/api/v1/plan"):
            with pytest.raises(urllib.error.HTTPError) as write_err:
                urllib.request.urlopen(
                    urllib.request.Request(
                        f"{base}{ep}",
                        data=b"{}",
                        method="POST",
                        headers={"Authorization": f"Bearer {owner_tok}"},
                    ),
                    timeout=5,
                )
            assert write_err.value.code == 405
    finally:
        server.shutdown()
        server.server_close()

    # 5. Stateless post-restart disposability: new server instance serves identical session & snapshot
    server2 = make_server("127.0.0.1", 0, _build_app())
    port2 = server2.server_address[1]
    thread2 = threading.Thread(target=server2.serve_forever, daemon=True)
    thread2.start()
    try:
        with urllib.request.urlopen(
            urllib.request.Request(f"http://127.0.0.1:{port2}/api/v1/plan?view=dag", headers={"Cookie": cookie}),
            timeout=5,
        ) as post_restart:
            assert json.loads(post_restart.read().decode("utf-8")) == plan_payload
    finally:
        server2.shutdown()
        server2.server_close()
