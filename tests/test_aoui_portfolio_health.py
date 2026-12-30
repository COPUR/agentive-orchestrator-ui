"""RED-first unit and live HTTP journey tests for AOUI-4 (UC-AOUI-02 / AOUI-FS-02 / AOUI-F02).

Verifies:
  - Gherkin specs (`features/portfolio_health.feature` & `features/backlog/aoui_4.feature`) and strict decoupling.
  - Family portfolio gate matrix (`6 PASS`, `1 RED / BLOCKED`), 4 DORA metrics, SPACE shippable yield
    (`75% shippable yield (6 merged / 8 assigned)`), named routing cost formula/inputs, and 0 gamification.
  - Host resource / WIP backpressure bar (`ADVISORY: BACKPRESSURE ACTIVE` vs `HEADROOM OK`).
  - Honest control posture badges (`ENFORCED`, `SHADOW`, `ADVISORY`, `ROADMAP` never claimed active).
  - Fail-closed validation, idempotency, ETag `304`, multiplexed SSE stream, and `< 150 ms` live render.
"""
from __future__ import annotations

import ast
import json
import pathlib
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from wsgiref.simple_server import make_server

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCKED_FEATURE = ROOT / "features" / "portfolio_health.feature"
BACKLOG_FEATURE = ROOT / "features" / "backlog" / "aoui_4.feature"


def _sample_portfolio_provider():
    from aoui import portfolio_health as PH

    fam_a = PH.FamilyPortfolioInput(
        family="FAM-A",
        passing_cards=6,
        blocked_cards=1,
        open_blockers=1,
        assigned_cards=8,
        merged_shippable_cards=6,
        active_wip=4,
        wip_limit=4,
        dora=PH.DoraMetrics(
            deployment_frequency="1.2/day",
            lead_time="14h",
            change_failure_rate="4%",
            recovery_time="22m",
        ),
        cost_inputs=PH.RoutingCostInputs(
            input_tokens=120_000,
            output_tokens=24_000,
            thinking_tokens=36_000,
            total_routing_cost_usd=1.80,
        ),
        controls=(
            PH.ControlPosture("Gate B Coverage Lock", "ENFORCED"),
            PH.ControlPosture("Routing Model Advisor", "SHADOW"),
            PH.ControlPosture("Quota Pace Guard", "ADVISORY"),
            PH.ControlPosture("Automated Incident Triage", "ROADMAP"),
        ),
    )
    headroom = PH.HostHeadroomInput(
        ram_used_pct=68.0,
        ram_ceiling_pct=85.0,
        free_disk_pct=7.4,
        free_disk_floor_pct=10.0,
    )
    return PH.InMemoryPortfolioHealthProvider(families=(fam_a,), headroom=headroom)


def test_aoui_4_gherkin_specs_and_strict_decoupling():
    assert LOCKED_FEATURE.is_file()
    assert BACKLOG_FEATURE.is_file()
    txt = LOCKED_FEATURE.read_text(encoding="utf-8")
    for tok in (
        "@UC-AOUI-02",
        "@AOUI-FS-02",
        "@AOUI-F02",
        "75% shippable yield (6 merged / 8 assigned)",
        "ADVISORY: BACKPRESSURE ACTIVE",
        "Automated Incident Triage",
    ):
        assert tok in txt
    assert "@AOUI-4" in BACKLOG_FEATURE.read_text(encoding="utf-8")

    mod_path = ROOT / "src" / "aoui" / "portfolio_health.py"
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("orchestrator")
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("orchestrator")


def test_aoui_4_gate_matrix_dora_space_cost_formulas_and_zero_gamification():
    provider = _sample_portfolio_provider()
    snap1 = provider.snapshot()
    snap2 = provider.snapshot()
    assert snap1 == snap2  # idempotent projection

    fam = snap1["families"][0]
    assert fam["family"] == "FAM-A"
    assert fam["gate_summary"]["pass_badge"] == "6 PASS"
    assert fam["gate_summary"]["blocked_badge"] == "1 RED / BLOCKED"
    assert fam["gate_summary"]["open_blockers"] == 1
    assert fam["dora"] == {
        "deployment_frequency": "1.2/day",
        "lead_time": "14h",
        "change_failure_rate": "4%",
        "recovery_time": "22m",
    }
    assert fam["space_efficiency"]["label"] == "75% shippable yield (6 merged / 8 assigned)"
    assert fam["space_efficiency"]["formula"] == "merged_shippable_cards / assigned_cards"
    assert fam["cost_efficiency"]["formula"] == "total_routing_cost_usd / merged_shippable_cards"
    assert fam["cost_efficiency"]["cost_per_merged_card_usd"] == 0.30
    for named_input in ("input_tokens", "output_tokens", "thinking_tokens", "total_routing_cost_usd"):
        assert named_input in fam["cost_efficiency"]["inputs"]

    dumped = json.dumps(snap1).lower()
    for gamified in ("leaderboard", "xp", "streak", "rank_badge"):
        assert gamified not in dumped


def test_aoui_4_backpressure_bar_posture_badges_and_fail_closed_validation():
    from aoui import portfolio_health as PH

    snap = _sample_portfolio_provider().snapshot()
    bar = snap["operational_bar"]
    assert bar["status"] == "ADVISORY: BACKPRESSURE ACTIVE"
    assert bar["backpressure_active"] is True
    assert "7.4%" in bar["disk_display"] and "10.0%" in bar["disk_display"]
    assert "4 / 4" in bar["wip_display"]

    # Healthy headroom without WIP saturation reports HEADROOM OK
    ok_bar = PH.evaluate_operational_bar(
        PH.HostHeadroomInput(ram_used_pct=45.0, ram_ceiling_pct=85.0, free_disk_pct=25.0, free_disk_floor_pct=10.0),
        families=(),
    )
    assert ok_bar["status"] == "HEADROOM OK"
    assert ok_bar["backpressure_active"] is False

    # Control posture badges distinguish ENFORCED, SHADOW, ADVISORY, ROADMAP (ROADMAP never active)
    controls = {c["name"]: c for c in snap["families"][0]["controls"]}
    assert controls["Gate B Coverage Lock"]["posture"] == "ENFORCED"
    assert controls["Gate B Coverage Lock"]["active"] is True
    assert controls["Routing Model Advisor"]["posture"] == "SHADOW"
    assert controls["Quota Pace Guard"]["posture"] == "ADVISORY"
    assert controls["Automated Incident Triage"]["posture"] == "ROADMAP"
    assert controls["Automated Incident Triage"]["active"] is False

    # Fail-closed validation rejects invalid posture, merged > assigned, negative values, bad percentages
    with pytest.raises(ValueError):
        PH.ControlPosture("Bad Control", "UNKNOWN_POSTURE").validate()
    with pytest.raises(ValueError):
        PH.HostHeadroomInput(ram_used_pct=50.0, ram_ceiling_pct=85.0, free_disk_pct=120.0, free_disk_floor_pct=10.0).validate()
    with pytest.raises(ValueError):
        PH.RoutingCostInputs(input_tokens=-1, output_tokens=0, thinking_tokens=0, total_routing_cost_usd=0.0).validate()
    with pytest.raises(ValueError):
        PH.FamilyPortfolioInput(
            family="FAM-A",
            passing_cards=2,
            blocked_cards=0,
            open_blockers=0,
            assigned_cards=2,
            merged_shippable_cards=5,
            active_wip=1,
            wip_limit=4,
            dora=PH.DoraMetrics("1/d", "1h", "0%", "5m"),
            cost_inputs=PH.RoutingCostInputs(10, 10, 0, 0.01),
            controls=(),
        ).validate()


def test_aoui_4_live_http_login_portfolio_html_etag_and_sse_journey(tmp_path: pathlib.Path):
    from aoui import app as app_mod
    from aoui import auth as auth_mod
    from aoui import config as cfg_mod
    from aoui import ledger_adapter as la

    users_file = tmp_path / "users.json"
    pw_hash = auth_mod.hash_password("demo-pass-5678", salt_hex="11223344556677889900aabbccddeeff")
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
            "AOUI_SESSION_SECRET": "p" * 40,
            "AOUI_AUTH_USER_FILE": str(users_file),
        }
    )
    adapter = la.InMemoryReadOnlyLedgerAdapter(
        rows=[la.DeliveryRow("FAM-A-1", "FAM-A", "Verify", "PASS", "PASS", "chief-plt", "Verified slice")]
    )
    wsgi_app = app_mod.create_app(
        cfg,
        adapter=adapter,
        portfolio_provider=_sample_portfolio_provider(),
        audit_sink=lambda _e: None,
    )

    server = make_server("127.0.0.1", 0, wsgi_app)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        form = urllib.parse.urlencode({"username": "rm", "password": "demo-pass-5678"}).encode("utf-8")

        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        opener = urllib.request.build_opener(_NoRedirect)
        with pytest.raises(urllib.error.HTTPError) as redir:
            opener.open(urllib.request.Request(f"{base}/auth/login", data=form, method="POST"), timeout=5)
        cookie = redir.value.headers.get("Set-Cookie", "").split(";", 1)[0]

        # 1. Server-rendered portfolio workspace under 150ms with all required elements and 0 mutation controls
        t0 = time.perf_counter()
        with urllib.request.urlopen(urllib.request.Request(f"{base}/", headers={"Cookie": cookie}), timeout=5) as resp:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            html_body = resp.read().decode("utf-8")
        assert elapsed_ms <= 150.0, f"Portfolio HTML render exceeded 150ms: {elapsed_ms:.1f}ms"
        for expected in (
            "ADVISORY: BACKPRESSURE ACTIVE",
            "7.4%",
            "4 / 4",
            "6 PASS",
            "1 RED / BLOCKED",
            "75% shippable yield (6 merged / 8 assigned)",
            "merged_shippable_cards / assigned_cards",
            "total_routing_cost_usd / merged_shippable_cards",
            "Gate B Coverage Lock",
            "ENFORCED",
            "Routing Model Advisor",
            "SHADOW",
            "Automated Incident Triage",
            "ROADMAP",
        ):
            assert expected in html_body, f"Missing {expected!r} in portfolio HTML"
        assert "<form" not in html_body.lower()
        assert "leaderboard" not in html_body.lower()

        # 2. JSON /api/v1/portfolio supports ETag + 304 Not Modified and rejects POST with 405
        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/portfolio", headers={"Cookie": cookie}), timeout=5
        ) as api_resp:
            etag = api_resp.headers.get("ETag")
            api_data = json.loads(api_resp.read().decode("utf-8"))
        assert etag
        assert api_data["read_only"] is True
        assert api_data["operational_bar"]["status"] == "ADVISORY: BACKPRESSURE ACTIVE"

        with pytest.raises(urllib.error.HTTPError) as not_mod:
            urllib.request.urlopen(
                urllib.request.Request(
                    f"{base}/api/v1/portfolio",
                    headers={"Cookie": cookie, "If-None-Match": etag},
                ),
                timeout=5,
            )
        assert not_mod.value.code == 304

        with pytest.raises(urllib.error.HTTPError) as method_err:
            urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/portfolio", data=b"{}", headers={"Cookie": cookie}, method="POST"),
                timeout=5,
            )
        assert method_err.value.code == 405

        # 3. Single multiplexed read-only SSE channel /api/v1/portfolio/stream
        with urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/portfolio/stream", headers={"Cookie": cookie}), timeout=5
        ) as sse_resp:
            ctype = sse_resp.headers.get("Content-Type", "")
            sse_body = sse_resp.read().decode("utf-8")
        assert "text/event-stream" in ctype
        assert "event: portfolio" in sse_body
        assert "ADVISORY: BACKPRESSURE ACTIVE" in sse_body
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
