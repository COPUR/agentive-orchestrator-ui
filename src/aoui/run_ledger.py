"""AOUI-5 (UC-AOUI-02 / AOUI-FS-02 / AOUI-F03): Domain Run Milestone Ledger, Gate A/B Evidence & Lineage Drawer, and Read-Only Breaker/Learning Returns."""

from __future__ import annotations

from dataclasses import dataclass
import html
import re
from typing import Any, Protocol, Sequence

from .masking import normalize_logical_role, sanitize_payload, sanitize_text

COVERAGE_FLOOR_PCT = 85.0
VALID_TARGET_STAGES = frozenset({"Intention / Spec", "Routing", "Harness"})
VALID_BREAKER_STATES = frozenset({"CLOSED", "OPEN", "HALTED"})

_STACK_LINE_RE = re.compile(
    r"^\s*(?:Traceback \(most recent call last\):|File \".*\", line \d+|at [A-Za-z0-9_.$]+\([^)]*\)|Caused by:|[A-Za-z0-9_.]*(?:Error|Exception):)",
    re.IGNORECASE,
)


def strip_stack_traces(raw_text: str) -> str:
    """Strip raw Python/Java stack trace lines and sanitize any remaining paths/secrets."""
    kept: list[str] = []
    for line in str(raw_text or "").splitlines():
        if _STACK_LINE_RE.match(line):
            continue
        cleaned = sanitize_text(line).strip()
        if cleaned:
            kept.append(cleaned)
    return " | ".join(kept)


def translate_failure_cause(raw_cause: str) -> str:
    """Translate low-level failure messages into canonical read-only governance cause codes."""
    low = str(raw_cause or "").strip().lower()
    if "spec" in low and ("missing" in low or "absent" in low or "not found" in low):
        return "MISSING_CARD_SPEC"
    if "routing" in low or "tier" in low or "model" in low:
        return "ROUTING_DECISION_MISSING"
    if "harness" in low or "timeout" in low or "runner" in low:
        return "HARNESS_EXECUTION_FAILURE"
    token = re.sub(r"[^A-Za-z0-9]+", "_", sanitize_text(raw_cause)).strip("_").upper()
    return token[:48] or "UNCLASSIFIED_RETURN"


@dataclass(frozen=True)
class GateBProofInput:
    """Recorded Gate B verification inputs for Golden Principles v4.0 evaluation."""

    ci_green: bool
    bundle_coverage_pct: float
    min_module_coverage_pct: float
    passed_scenarios: int
    skipped_scenarios: int = 0
    deleted_scenarios: int = 0
    weakened_scenarios: int = 0
    leak_scan_clean: bool = True
    open_blockers: Sequence[str] = ()

    def validate(self) -> None:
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
class LineageChainInput:
    """End-to-end lineage links from Product Charter to Pull Request and Release Hash."""

    charter_id: str
    spec_tag: str
    card_key: str
    run_id: str
    pr_ref: str
    release_hash: str = "PENDING"

    def validate(self) -> None:
        for field_name, val in (
            ("charter_id", self.charter_id),
            ("spec_tag", self.spec_tag),
            ("card_key", self.card_key),
            ("run_id", self.run_id),
            ("pr_ref", self.pr_ref),
        ):
            if not str(val or "").strip():
                raise ValueError(f"lineage {field_name} must be non-empty")

    def to_dict(self) -> dict[str, str]:
        return {
            "charter_id": sanitize_text(self.charter_id),
            "spec_tag": sanitize_text(self.spec_tag),
            "card_key": sanitize_text(self.card_key),
            "run_id": sanitize_text(self.run_id),
            "pr_ref": sanitize_text(self.pr_ref),
            "release_hash": sanitize_text(self.release_hash or "PENDING"),
        }


@dataclass(frozen=True)
class GateABreakerInput:
    """Read-only platform Gate A circuit breaker state."""

    state: str
    retries_remaining: int = 0
    raw_cause: str = ""

    def validate(self) -> None:
        norm = str(self.state or "").strip().upper()
        if norm not in VALID_BREAKER_STATES:
            raise ValueError(f"invalid breaker state {self.state!r}; expected {sorted(VALID_BREAKER_STATES)}")
        if int(self.retries_remaining) < 0:
            raise ValueError("retries_remaining must be non-negative")

    def display_label(self) -> str:
        norm = self.state.strip().upper()
        return f"{norm} ({int(self.retries_remaining)} retries remaining)"

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": self.state.strip().upper(),
            "retries_remaining": int(self.retries_remaining),
            "display": self.display_label(),
            "translated_cause": translate_failure_cause(self.raw_cause) if self.raw_cause else "",
            "read_only": True,
        }


@dataclass(frozen=True)
class LearningReturnInput:
    """Read-only Red / Learning Return routing feedback entry."""

    run_id: str
    family: str
    raw_cause: str
    target_stage: str
    breaker: GateABreakerInput | None = None

    def validate(self) -> None:
        for label, val in (("run_id", self.run_id), ("family", self.family), ("raw_cause", self.raw_cause)):
            if not str(val or "").strip():
                raise ValueError(f"learning return {label} must be non-empty")
        if self.target_stage not in VALID_TARGET_STAGES:
            raise ValueError(
                f"invalid target_stage {self.target_stage!r}; expected {sorted(VALID_TARGET_STAGES)}"
            )
        if self.breaker is not None:
            self.breaker.validate()


@dataclass(frozen=True)
class WorkflowRunVisibilityInput:
    """Low-level durable workflow visibility snapshot to be projected into domain milestones."""

    run_id: str
    card_key: str
    family: str
    chief_role: str
    gate_a_passed: bool
    tdd_ratchet_passed: bool
    gate_b_proof: GateBProofInput
    lineage: LineageChainInput
    raw_diagnostics: str = ""
    breaker: GateABreakerInput | None = None
    learning_return: LearningReturnInput | None = None

    def validate(self) -> None:
        for label, val in (("run_id", self.run_id), ("card_key", self.card_key), ("family", self.family)):
            if not str(val or "").strip():
                raise ValueError(f"run {label} must be non-empty")
        self.gate_b_proof.validate()
        self.lineage.validate()
        if self.breaker is not None:
            self.breaker.validate()
        if self.learning_return is not None:
            self.learning_return.validate()


class RunLedgerProvider(Protocol):
    """Strictly read-only domain run milestone and Gate A/B evidence provider (Write = 0)."""

    def list_runs(self, *, family: str | None = None, learning_returns_only: bool = False) -> list[dict[str, Any]]: ...

    def get_evidence_drawer(self, card_key: str) -> dict[str, Any] | None: ...

    def list_learning_returns(self, *, family: str | None = None) -> list[dict[str, Any]]: ...


def evaluate_gate_b_proof(proof: GateBProofInput) -> dict[str, Any]:
    """Evaluate Golden Principles v4.0 and Gate B merge-eligibility rules."""
    proof.validate()
    reasons: list[str] = []

    for blocker in proof.open_blockers:
        clean_b = sanitize_text(str(blocker)).strip()
        if clean_b:
            reasons.append(f"Open blocker {clean_b}")

    if proof.skipped_scenarios > 0 or proof.deleted_scenarios > 0 or proof.weakened_scenarios > 0:
        if proof.skipped_scenarios > 0 and proof.deleted_scenarios == 0 and proof.weakened_scenarios == 0:
            reasons.append(f"Skipped or weakened test detected ({proof.skipped_scenarios} skipped)")
        else:
            reasons.append(
                f"Skipped or weakened test detected "
                f"({proof.skipped_scenarios} skipped, {proof.deleted_scenarios} deleted, {proof.weakened_scenarios} weakened)"
            )

    if proof.bundle_coverage_pct < COVERAGE_FLOOR_PCT:
        reasons.append(f"Bundle coverage {proof.bundle_coverage_pct:.1f}% < {COVERAGE_FLOOR_PCT:.1f}%")
    if proof.min_module_coverage_pct < COVERAGE_FLOOR_PCT:
        reasons.append(f"Minimum module coverage {proof.min_module_coverage_pct:.1f}% < {COVERAGE_FLOOR_PCT:.1f}%")
    if not proof.ci_green:
        reasons.append("CI checks not green")
    if not proof.leak_scan_clean:
        reasons.append("Zero-leak scan reported findings")

    eligible = len(reasons) == 0
    return {
        "eligible": eligible,
        "gate_b_label": "Gate B: PASS" if eligible else "Gate B: RED / BLOCKED",
        "eligibility_status": "ELIGIBLE" if eligible else "INELIGIBLE",
        "blocking_reasons": reasons,
    }


def project_learning_return(item: LearningReturnInput) -> dict[str, Any]:
    """Project a read-only Gate A breaker & learning return entry."""
    item.validate()
    breaker_display = item.breaker.display_label() if item.breaker is not None else "CLOSED (0 retries remaining)"
    return sanitize_payload(
        {
            "read_only": True,
            "run_id": sanitize_text(item.run_id),
            "family": sanitize_text(item.family).upper(),
            "breaker_display": breaker_display,
            "translated_cause": translate_failure_cause(item.raw_cause),
            "target_stage": item.target_stage,
        }
    )


def project_run_milestone_row(item: WorkflowRunVisibilityInput) -> dict[str, Any]:
    """Translate workflow visibility inputs into canonical domain milestones and drawer proofs."""
    item.validate()
    gate_a_step = "Gate A: PASS" if item.gate_a_passed else "Gate A: HALTED"
    tdd_step = "TDD Ratchet: PASS" if item.tdd_ratchet_passed else "TDD Ratchet: RED"
    gb = evaluate_gate_b_proof(item.gate_b_proof)
    reasons = list(gb["blocking_reasons"])
    if not item.gate_a_passed:
        reasons.insert(0, "Gate A halted before execution")
    if not item.tdd_ratchet_passed:
        reasons.append("TDD ratchet not green")

    eligible = item.gate_a_passed and item.tdd_ratchet_passed and gb["eligible"]
    gate_b_label = "Gate B: PASS" if eligible else "Gate B: RED / BLOCKED"
    eligibility_status = "ELIGIBLE" if eligible else "INELIGIBLE"
    milestone_chain = f"Card -> Chief Role -> {gate_a_step} -> {tdd_step} -> {gate_b_label}"

    return sanitize_payload(
        {
            "read_only": True,
            "run_id": sanitize_text(item.run_id),
            "card_key": sanitize_text(item.card_key),
            "family": sanitize_text(item.family).upper(),
            "chief_role": normalize_logical_role(item.chief_role),
            "gate_a_label": gate_a_step,
            "tdd_ratchet_label": tdd_step,
            "gate_b_label": gate_b_label,
            "eligibility_status": eligibility_status,
            "milestone_chain": milestone_chain,
            "summary_note": strip_stack_traces(item.raw_diagnostics),
            "lineage": item.lineage.to_dict(),
            "proofs": {
                "ci_green": item.gate_b_proof.ci_green,
                "bundle_coverage_pct": round(item.gate_b_proof.bundle_coverage_pct, 2),
                "min_module_coverage_pct": round(item.gate_b_proof.min_module_coverage_pct, 2),
                "passed_scenarios": item.gate_b_proof.passed_scenarios,
                "skipped_scenarios": item.gate_b_proof.skipped_scenarios,
                "deleted_scenarios": item.gate_b_proof.deleted_scenarios,
                "weakened_scenarios": item.gate_b_proof.weakened_scenarios,
                "leak_scan_clean": item.gate_b_proof.leak_scan_clean,
                "open_blockers": [sanitize_text(b) for b in item.gate_b_proof.open_blockers],
            },
            "blocking_reasons": reasons,
            "breaker": item.breaker.to_dict() if item.breaker is not None else None,
            "learning_return": project_learning_return(item.learning_return) if item.learning_return is not None else None,
        }
    )


class InMemoryRunLedgerProvider:
    """Deterministic read-only workflow run milestone & evidence provider (Write = 0)."""

    def __init__(self, runs: Sequence[WorkflowRunVisibilityInput] = ()) -> None:
        for r in runs:
            r.validate()
        self._runs = tuple(runs)

    def list_runs(self, *, family: str | None = None, learning_returns_only: bool = False) -> list[dict[str, Any]]:
        fam_norm = family.strip().upper() if family else None
        out: list[dict[str, Any]] = []
        for item in self._runs:
            if fam_norm and item.family.strip().upper() != fam_norm:
                continue
            if learning_returns_only and item.learning_return is None:
                continue
            out.append(project_run_milestone_row(item))
        return out

    def get_evidence_drawer(self, card_key: str) -> dict[str, Any] | None:
        target = str(card_key or "").strip().upper()
        if not target:
            return None
        for item in self._runs:
            if item.card_key.strip().upper() == target:
                return project_run_milestone_row(item)
        return None

    def list_learning_returns(self, *, family: str | None = None) -> list[dict[str, Any]]:
        fam_norm = family.strip().upper() if family else None
        out: list[dict[str, Any]] = []
        for item in self._runs:
            if item.learning_return is None:
                continue
            if fam_norm and item.family.strip().upper() != fam_norm:
                continue
            out.append(project_learning_return(item.learning_return))
        return out


def render_run_ledger_sections_html(
    runs: Sequence[dict[str, Any]],
    *,
    selected_drawer: dict[str, Any] | None = None,
    learning_returns: Sequence[dict[str, Any]] = (),
) -> str:
    """Render Domain Run Milestone Ledger, Slide-Over Evidence & Lineage Drawer, and Read-Only Learning Returns HTML."""
    if not runs and not selected_drawer and not learning_returns:
        return ""

    rows_html: list[str] = []
    for r in runs:
        card = html.escape(str(r["card_key"]))
        rows_html.append(
            "<tr>"
            f"<td>{html.escape(str(r['family']))}</td>"
            f"<td><a href='/?selected_card={card}'>{card}</a></td>"
            f"<td>{html.escape(str(r['milestone_chain']))}</td>"
            f"<td><strong>{html.escape(str(r['eligibility_status']))}</strong> ({html.escape(str(r['gate_b_label']))})</td>"
            "</tr>"
        )
    tbody = "".join(rows_html) or "<tr><td colspan='4'>No workflow milestone runs matching filter</td></tr>"
    ledger_html = (
        "<section aria-label='Domain Run Milestone Ledger'>"
        "<nav aria-label='Run Filters'><a href='/'>All Runs</a> | "
        "<a href='/?filter=learning-returns'>Learning Returns (Read-Only)</a></nav>"
        "<table><thead><tr><th>Family</th><th>Card</th><th>Milestones</th><th>Gate B Verdict</th></tr></thead>"
        f"<tbody>{tbody}</tbody></table></section>"
    )

    drawer_html = ""
    if selected_drawer is not None:
        lin = selected_drawer["lineage"]
        prf = selected_drawer["proofs"]
        reasons_items = "".join(f"<li>{html.escape(rsn)}</li>" for rsn in selected_drawer["blocking_reasons"])
        reasons_block = f"<ul>{reasons_items}</ul>" if reasons_items else "<p>Zero open blockers or gate violations.</p>"
        drawer_html = (
            "<aside aria-label='Evidence and Lineage Drawer'>"
            f"<h2>Evidence &amp; Lineage Drawer: {html.escape(lin['card_key'])} "
            f"[{html.escape(selected_drawer['eligibility_status'])}]</h2>"
            f"<p>Lineage: Charter <code>{html.escape(lin['charter_id'])}</code> -&gt; "
            f"Spec <code>{html.escape(lin['spec_tag'])}</code> -&gt; "
            f"Card <code>{html.escape(lin['card_key'])}</code> -&gt; "
            f"Run <code>{html.escape(lin['run_id'])}</code> -&gt; "
            f"PR <code>{html.escape(lin['pr_ref'])}</code> -&gt; "
            f"Release <code>{html.escape(lin['release_hash'])}</code></p>"
            f"<p>Milestones: {html.escape(selected_drawer['milestone_chain'])}</p>"
            f"<p>Coverage: bundle={prf['bundle_coverage_pct']}% | min_module={prf['min_module_coverage_pct']}% | "
            f"passed={prf['passed_scenarios']} | skipped={prf['skipped_scenarios']} | deleted={prf['deleted_scenarios']}</p>"
            f"{reasons_block}</aside>"
        )

    lr_html = ""
    if learning_returns:
        lr_rows = "".join(
            "<tr>"
            f"<td>{html.escape(lr['run_id'])}</td>"
            f"<td>{html.escape(lr['family'])}</td>"
            f"<td>{html.escape(lr['breaker_display'])}</td>"
            f"<td><code>{html.escape(lr['translated_cause'])}</code></td>"
            f"<td>{html.escape(lr['target_stage'])}</td>"
            "<td>READ-ONLY</td>"
            "</tr>"
            for lr in learning_returns
        )
        lr_html = (
            "<section aria-label='Read-Only Gate A Breakers and Learning Returns'>"
            "<table><thead><tr><th>Run</th><th>Family</th><th>Breaker State</th><th>Cause</th><th>Target Stage</th><th>Mode</th></tr></thead>"
            f"<tbody>{lr_rows}</tbody></table></section>"
        )

    return ledger_html + drawer_html + lr_html
