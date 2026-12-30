"""AOUI-1 / AOUI-C3 (UC-AOUI-02 / AOUI-FS-02 / AOUI-F03): Domain Run Milestone Ledger, Gate A/B Evidence Drawer, and Read-Only Breaker / Learning Returns."""

from __future__ import annotations

from dataclasses import dataclass
import html
import urllib.parse
from typing import Any, Protocol, Sequence

from .masking import sanitize_payload, sanitize_text

VALID_LEARNING_STAGES = frozenset({"Intention / Spec", "Routing", "Harness"})
MIN_REQUIRED_COVERAGE_PCT = 85.0


@dataclass(frozen=True)
class RunLedgerRecord:
    """Read-only workflow visibility input projected into canonical domain milestones and Gate A/B proofs."""

    card_key: str
    family: str
    pull_request: str
    run_id: str
    charter: str
    spec_ref: str
    chief_role: str
    release_hash: str = ""
    steps_completed: bool = True
    gate_a_passed: bool = True
    tdd_ratchet_passed: bool = True
    ci_green: bool = True
    bundle_coverage_pct: float = 100.0
    min_module_coverage_pct: float = 100.0
    passed_scenarios: int = 1
    skipped_scenarios: int = 0
    deleted_scenarios: int = 0
    weakened_scenarios: int = 0
    zero_leak_clean: bool = True
    open_blockers: tuple[str, ...] = ()

    def validate(self) -> None:
        for label, val in (
            ("card_key", self.card_key),
            ("family", self.family),
            ("run_id", self.run_id),
            ("charter", self.charter),
            ("spec_ref", self.spec_ref),
            ("chief_role", self.chief_role),
        ):
            if not str(val or "").strip():
                raise ValueError(f"{label} must be non-empty")
        for label, pct in (
            ("bundle_coverage_pct", self.bundle_coverage_pct),
            ("min_module_coverage_pct", self.min_module_coverage_pct),
        ):
            if pct < 0.0 or pct > 100.0:
                raise ValueError(f"{label} must be within 0..100, got {pct}")
        for label, count in (
            ("passed_scenarios", self.passed_scenarios),
            ("skipped_scenarios", self.skipped_scenarios),
            ("deleted_scenarios", self.deleted_scenarios),
            ("weakened_scenarios", self.weakened_scenarios),
        ):
            if int(count) < 0:
                raise ValueError(f"{label} must be non-negative")


@dataclass(frozen=True)
class LearningReturnRecord:
    """Read-only tripped platform Gate A breaker and recorded Red / Learning Return."""

    run_id: str
    family: str
    breaker_tripped: bool
    retries_remaining: int
    cause_code: str
    target_stage: str
    detail: str = ""

    def validate(self) -> None:
        for label, val in (
            ("run_id", self.run_id),
            ("family", self.family),
            ("cause_code", self.cause_code),
        ):
            if not str(val or "").strip():
                raise ValueError(f"{label} must be non-empty")
        if int(self.retries_remaining) < 0:
            raise ValueError("retries_remaining must be non-negative")
        if self.target_stage not in VALID_LEARNING_STAGES:
            raise ValueError(
                f"invalid target_stage {self.target_stage!r}; expected {sorted(VALID_LEARNING_STAGES)}"
            )


class RunLedgerProvider(Protocol):
    """Read-only run milestone ledger, evidence drawer, and learning-returns provider contract."""

    def snapshot(self) -> dict[str, Any]: ...

    def get_evidence_drawer(self, card_key: str) -> dict[str, Any] | None: ...


def evaluate_gate_b_reasons(rec: RunLedgerRecord) -> list[str]:
    """Evaluate Golden Principles v4.0 Gate B merge-eligibility blocking reasons."""
    reasons: list[str] = []
    for blocker in rec.open_blockers:
        clean_blocker = sanitize_text(str(blocker).strip())
        if clean_blocker:
            reasons.append(f"Open blocker {clean_blocker}")
    if rec.skipped_scenarios > 0:
        reasons.append(f"Skipped or weakened test detected ({rec.skipped_scenarios} skipped)")
    if rec.weakened_scenarios > 0:
        reasons.append(f"Weakened test detected ({rec.weakened_scenarios} weakened)")
    if rec.deleted_scenarios > 0:
        reasons.append(f"Deleted test detected ({rec.deleted_scenarios} deleted)")
    if rec.bundle_coverage_pct < MIN_REQUIRED_COVERAGE_PCT:
        reasons.append(f"Bundle coverage {rec.bundle_coverage_pct:.1f}% < {MIN_REQUIRED_COVERAGE_PCT:.0f}%")
    if rec.min_module_coverage_pct < MIN_REQUIRED_COVERAGE_PCT:
        reasons.append(f"Module coverage {rec.min_module_coverage_pct:.1f}% < {MIN_REQUIRED_COVERAGE_PCT:.0f}%")
    if not rec.zero_leak_clean:
        reasons.append("Zero-leak scan reported findings")
    if not rec.ci_green:
        reasons.append("CI checks are not green")
    if not rec.steps_completed:
        reasons.append("Durable workflow steps incomplete")
    if not rec.gate_a_passed:
        reasons.append("Gate A did not pass")
    if not rec.tdd_ratchet_passed:
        reasons.append("TDD ratchet did not pass")
    return reasons


def project_run_record(rec: RunLedgerRecord) -> dict[str, Any]:
    """Project one durable workflow run into canonical domain milestones and Gate A/B proof summary."""
    rec.validate()
    reasons = evaluate_gate_b_reasons(rec)
    gate_a_tok = "PASS" if rec.gate_a_passed else "RED / BLOCKED"
    ratchet_tok = "PASS" if (rec.tdd_ratchet_passed and rec.skipped_scenarios == 0 and rec.deleted_scenarios == 0 and rec.weakened_scenarios == 0) else "RED / BLOCKED"
    gate_b_ok = len(reasons) == 0
    gate_b_tok = "PASS" if gate_b_ok else "RED / BLOCKED"
    milestones = (
        f"Card -> Chief Role -> Gate A: {gate_a_tok} -> "
        f"TDD Ratchet: {ratchet_tok} -> Gate B: {gate_b_tok}"
    )
    eligibility = "ELIGIBLE" if gate_b_ok else "INELIGIBLE"
    card = sanitize_text(rec.card_key.strip())
    return sanitize_payload(
        {
            "card_key": card,
            "family": sanitize_text(rec.family.strip()).upper(),
            "pull_request": sanitize_text(rec.pull_request.strip()),
            "run_id": sanitize_text(rec.run_id.strip()),
            "charter": sanitize_text(rec.charter.strip()),
            "specification": sanitize_text(rec.spec_ref.strip()),
            "chief_role": sanitize_text(rec.chief_role.strip()),
            "release_hash": sanitize_text(rec.release_hash.strip()),
            "milestones": milestones,
            "gate_a_display": f"Gate A: {gate_a_tok}",
            "gate_b_display": f"Gate B: {gate_b_tok}",
            "eligibility": eligibility,
            "bundle_coverage_pct": round(rec.bundle_coverage_pct, 1),
            "min_module_coverage_pct": round(rec.min_module_coverage_pct, 1),
            "passed_scenarios": rec.passed_scenarios,
            "skipped_scenarios": rec.skipped_scenarios,
            "deleted_scenarios": rec.deleted_scenarios,
            "weakened_scenarios": rec.weakened_scenarios,
            "zero_leak_clean": rec.zero_leak_clean,
            "blocking_reasons": reasons,
        }
    )


def project_learning_return(item: LearningReturnRecord) -> dict[str, Any]:
    """Project a Gate A circuit-breaker state and translated Red / Learning Return read-only."""
    item.validate()
    breaker_state = (
        f"HALTED ({item.retries_remaining} retries remaining)"
        if item.breaker_tripped
        else f"CLOSED ({item.retries_remaining} retries remaining)"
    )
    return sanitize_payload(
        {
            "read_only": True,
            "run_id": sanitize_text(item.run_id.strip()),
            "family": sanitize_text(item.family.strip()).upper(),
            "breaker_tripped": item.breaker_tripped,
            "breaker_state": breaker_state,
            "retries_remaining": item.retries_remaining,
            "translated_cause": sanitize_text(item.cause_code.strip()),
            "target_stage": item.target_stage,
            "detail": sanitize_text(item.detail.strip()),
        }
    )


class InMemoryRunLedgerProvider:
    """Deterministic read-only run milestone ledger & Gate A/B evidence provider (`W = 0`)."""

    def __init__(
        self,
        *,
        runs: Sequence[RunLedgerRecord] = (),
        learning_returns: Sequence[LearningReturnRecord] = (),
    ) -> None:
        for r in runs:
            r.validate()
        for lr in learning_returns:
            lr.validate()
        self._runs = tuple(runs)
        self._returns = tuple(learning_returns)

    def snapshot(self) -> dict[str, Any]:
        return sanitize_payload(
            {
                "read_only": True,
                "runs": [project_run_record(r) for r in self._runs],
                "learning_returns": [project_learning_return(lr) for lr in self._returns],
            }
        )

    def get_evidence_drawer(self, card_key: str) -> dict[str, Any] | None:
        target = str(card_key or "").strip()
        if not target:
            return None
        for r in self._runs:
            if r.card_key.strip() == target:
                proj = project_run_record(r)
                return {
                    "read_only": True,
                    "charter": proj["charter"],
                    "specification": proj["specification"],
                    "card": proj["card_key"],
                    "run": proj["run_id"],
                    "gate_a": proj["gate_a_display"],
                    "gate_b": proj["gate_b_display"],
                    "pull_request": proj["pull_request"],
                    "release_hash": proj["release_hash"],
                    "eligibility": proj["eligibility"],
                    "bundle_coverage_pct": proj["bundle_coverage_pct"],
                    "min_module_coverage_pct": proj["min_module_coverage_pct"],
                    "passed_scenarios": proj["passed_scenarios"],
                    "skipped_scenarios": proj["skipped_scenarios"],
                    "deleted_scenarios": proj["deleted_scenarios"],
                    "blocking_reasons": proj["blocking_reasons"],
                }
        return None


def render_run_ledger_sections_html(
    snapshot: dict[str, Any],
    *,
    selected_drawer: dict[str, Any] | None = None,
    show_returns: bool = False,
) -> str:
    """Render Domain Run Milestone Ledger, optional Evidence & Lineage Drawer, and Learning Returns HTML."""
    runs = snapshot.get("runs") or []
    returns = snapshot.get("learning_returns") or []
    if not runs and not returns and selected_drawer is None:
        return ""

    parts: list[str] = []
    if runs:
        rows_html: list[str] = []
        for r in runs:
            card_q = urllib.parse.quote(str(r["card_key"]), safe="")
            reasons_txt = "; ".join(r.get("blocking_reasons") or []) or "All Gate B checks green"
            rows_html.append(
                "<tr>"
                f"<td>{html.escape(r['family'])}</td>"
                f"<td><a href='/?card={card_q}'>{html.escape(r['card_key'])}</a></td>"
                f"<td>{html.escape(r['pull_request'])}</td>"
                f"<td>{html.escape(r['milestones'])}</td>"
                f"<td><strong>{html.escape(r['gate_b_display'])}</strong> ({html.escape(r['eligibility'])})</td>"
                f"<td>{html.escape(reasons_txt)}</td>"
                "</tr>"
            )
        parts.append(
            "<section aria-label='Run Milestone Ledger'>"
            "<h2>Run Milestone Ledger</h2>"
            "<p><a href='/?returns=1'>Filter: Gate A Breakers &amp; Learning Returns</a> | "
            "<a href='/plan'>Open Plan &amp; Dependency Graph</a></p>"
            "<table><thead><tr><th>Family</th><th>Card</th><th>PR</th><th>Milestones</th><th>Gate B</th><th>Proof / Reason</th></tr></thead>"
            f"<tbody>{''.join(rows_html)}</tbody></table></section>"
        )

    if selected_drawer is not None:
        reasons_items = "".join(
            f"<li>{html.escape(reason)}</li>" for reason in (selected_drawer.get("blocking_reasons") or [])
        )
        reasons_block = f"<ul>{reasons_items}</ul>" if reasons_items else "<p>Zero open blockers; all proofs verified.</p>"
        parts.append(
            "<aside aria-label='Evidence and Lineage Drawer'>"
            f"<h2>Evidence &amp; Lineage Drawer: {html.escape(selected_drawer['card'])}</h2>"
            f"<p>Charter: {html.escape(selected_drawer['charter'])} -&gt; "
            f"Spec: {html.escape(selected_drawer['specification'])} -&gt; "
            f"Card: {html.escape(selected_drawer['card'])} -&gt; "
            f"Run: {html.escape(selected_drawer['run'])} -&gt; "
            f"{html.escape(selected_drawer['gate_a'])} / {html.escape(selected_drawer['gate_b'])} -&gt; "
            f"PR: {html.escape(selected_drawer['pull_request'])} -&gt; "
            f"Status: <strong>{html.escape(selected_drawer['eligibility'])}</strong></p>"
            f"<p>Coverage: bundle {selected_drawer['bundle_coverage_pct']:.1f}%, "
            f"min module {selected_drawer['min_module_coverage_pct']:.1f}% | "
            f"Scenarios: {selected_drawer['passed_scenarios']} passed, "
            f"{selected_drawer['skipped_scenarios']} skipped, "
            f"{selected_drawer['deleted_scenarios']} deleted</p>"
            f"{reasons_block}</aside>"
        )

    if returns and (show_returns or returns):
        ret_rows = "".join(
            "<tr>"
            f"<td>{html.escape(lr['run_id'])}</td>"
            f"<td>{html.escape(lr['family'])}</td>"
            f"<td>{html.escape(lr['breaker_state'])}</td>"
            f"<td><code>{html.escape(lr['translated_cause'])}</code></td>"
            f"<td>{html.escape(lr['target_stage'])}</td>"
            "<td>Read-only</td>"
            "</tr>"
            for lr in returns
        )
        parts.append(
            "<section aria-label='Learning Returns'>"
            "<h2>Gate A Circuit Breakers &amp; Learning Returns (Read-Only)</h2>"
            "<table><thead><tr><th>Run</th><th>Family</th><th>Breaker State</th><th>Translated Cause</th><th>Target Stage</th><th>Mode</th></tr></thead>"
            f"<tbody>{ret_rows}</tbody></table></section>"
        )

    return "".join(parts)
