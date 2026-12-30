"""AOUI-4 (UC-AOUI-02 / AOUI-FS-02 / AOUI-F02): Read-only Portfolio Health Matrix, DORA/SPACE/Cost formulas, Backpressure Bar, and Posture Badges."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import html
import json
from typing import Any, Protocol, Sequence

from .masking import sanitize_payload, sanitize_text

VALID_CONTROL_POSTURES = frozenset({"ENFORCED", "SHADOW", "ADVISORY", "ROADMAP"})


@dataclass(frozen=True)
class DoraMetrics:
    """Four standard DORA delivery metrics per family."""

    deployment_frequency: str
    lead_time: str
    change_failure_rate: str
    recovery_time: str

    def validate(self) -> None:
        for field_name, val in asdict(self).items():
            if not str(val or "").strip():
                raise ValueError(f"DORA metric {field_name} must be non-empty")

    def to_dict(self) -> dict[str, str]:
        return {k: sanitize_text(str(v)) for k, v in asdict(self).items()}


@dataclass(frozen=True)
class RoutingCostInputs:
    """Explicitly named model-routing token and cost inputs (no hidden figures)."""

    input_tokens: int
    output_tokens: int
    thinking_tokens: int
    total_routing_cost_usd: float

    def validate(self) -> None:
        if self.input_tokens < 0 or self.output_tokens < 0 or self.thinking_tokens < 0:
            raise ValueError("routing token counts must be non-negative")
        if self.total_routing_cost_usd < 0.0:
            raise ValueError("total_routing_cost_usd must be non-negative")


@dataclass(frozen=True)
class ControlPosture:
    """Honest verification posture badge for a governance control."""

    name: str
    posture: str

    def validate(self) -> None:
        if not str(self.name or "").strip():
            raise ValueError("control name must be non-empty")
        norm = str(self.posture or "").strip().upper()
        if norm not in VALID_CONTROL_POSTURES:
            raise ValueError(f"invalid control posture {self.posture!r}; expected {sorted(VALID_CONTROL_POSTURES)}")

    def to_dict(self) -> dict[str, Any]:
        norm = self.posture.strip().upper()
        return {
            "name": sanitize_text(self.name),
            "posture": norm,
            "active": norm != "ROADMAP",
        }


@dataclass(frozen=True)
class HostHeadroomInput:
    """Host resource telemetry inputs against configured backpressure thresholds."""

    ram_used_pct: float
    ram_ceiling_pct: float = 85.0
    free_disk_pct: float = 25.0
    free_disk_floor_pct: float = 10.0

    def validate(self) -> None:
        for label, pct in (
            ("ram_used_pct", self.ram_used_pct),
            ("ram_ceiling_pct", self.ram_ceiling_pct),
            ("free_disk_pct", self.free_disk_pct),
            ("free_disk_floor_pct", self.free_disk_floor_pct),
        ):
            if pct < 0.0 or pct > 100.0:
                raise ValueError(f"{label} must be within 0..100, got {pct}")


@dataclass(frozen=True)
class FamilyPortfolioInput:
    """Per-family read-only delivery, DORA, SPACE/cost, WIP, and posture inputs."""

    family: str
    passing_cards: int
    blocked_cards: int
    open_blockers: int
    assigned_cards: int
    merged_shippable_cards: int
    active_wip: int
    wip_limit: int
    dora: DoraMetrics
    cost_inputs: RoutingCostInputs
    controls: Sequence[ControlPosture] = ()

    def validate(self) -> None:
        if not str(self.family or "").strip():
            raise ValueError("family must be non-empty")
        for label, n in (
            ("passing_cards", self.passing_cards),
            ("blocked_cards", self.blocked_cards),
            ("open_blockers", self.open_blockers),
            ("assigned_cards", self.assigned_cards),
            ("merged_shippable_cards", self.merged_shippable_cards),
            ("active_wip", self.active_wip),
        ):
            if int(n) < 0:
                raise ValueError(f"{label} must be non-negative")
        if self.wip_limit <= 0:
            raise ValueError("wip_limit must be positive")
        if self.merged_shippable_cards > self.assigned_cards:
            raise ValueError("merged_shippable_cards cannot exceed assigned_cards")
        self.dora.validate()
        self.cost_inputs.validate()
        for ctrl in self.controls:
            ctrl.validate()


class PortfolioHealthProvider(Protocol):
    """Read-only portfolio health projection provider contract."""

    def snapshot(self) -> dict[str, Any]: ...


def evaluate_operational_bar(
    headroom: HostHeadroomInput,
    *,
    families: Sequence[FamilyPortfolioInput],
) -> dict[str, Any]:
    """Compute Top Operational Bar status and backpressure warnings."""
    headroom.validate()
    reasons: list[str] = []
    if headroom.ram_used_pct >= headroom.ram_ceiling_pct:
        reasons.append(f"RAM {headroom.ram_used_pct:.1f}% >= {headroom.ram_ceiling_pct:.1f}%")
    if headroom.free_disk_pct < headroom.free_disk_floor_pct:
        reasons.append(f"Free disk {headroom.free_disk_pct:.1f}% < {headroom.free_disk_floor_pct:.1f}%")

    wip_parts: list[str] = []
    for fam in families:
        wip_parts.append(f"{fam.family.upper()} {fam.active_wip} / {fam.wip_limit}")
        if fam.active_wip >= fam.wip_limit:
            reasons.append(f"WIP {fam.family.upper()} at {fam.active_wip} / {fam.wip_limit}")

    active = len(reasons) > 0
    return {
        "status": "ADVISORY: BACKPRESSURE ACTIVE" if active else "HEADROOM OK",
        "backpressure_active": active,
        "ram_display": f"RAM {headroom.ram_used_pct:.1f}% / {headroom.ram_ceiling_pct:.1f}% ceiling",
        "disk_display": f"Free disk {headroom.free_disk_pct:.1f}% (threshold {headroom.free_disk_floor_pct:.1f}%)",
        "wip_display": ", ".join(wip_parts) if wip_parts else "0 / 0",
        "reasons": reasons,
    }


def project_family_portfolio(item: FamilyPortfolioInput) -> dict[str, Any]:
    """Project one family's gate health, DORA, SPACE shippable yield, named cost formula, and control postures."""
    item.validate()
    fam = sanitize_text(item.family).upper()
    yield_pct = 0 if item.assigned_cards == 0 else round((item.merged_shippable_cards / item.assigned_cards) * 100)
    cost_per_merged = (
        0.0
        if item.merged_shippable_cards == 0
        else round(item.cost_inputs.total_routing_cost_usd / item.merged_shippable_cards, 4)
    )
    return {
        "family": fam,
        "gate_summary": {
            "passing_cards": item.passing_cards,
            "blocked_cards": item.blocked_cards,
            "open_blockers": item.open_blockers,
            "pass_badge": f"{item.passing_cards} PASS",
            "blocked_badge": f"{item.blocked_cards} RED / BLOCKED",
        },
        "wip": {
            "active_wip": item.active_wip,
            "wip_limit": item.wip_limit,
            "display": f"{item.active_wip} / {item.wip_limit}",
        },
        "dora": item.dora.to_dict(),
        "space_efficiency": {
            "yield_pct": yield_pct,
            "merged_shippable_cards": item.merged_shippable_cards,
            "assigned_cards": item.assigned_cards,
            "formula": "merged_shippable_cards / assigned_cards",
            "label": f"{yield_pct}% shippable yield ({item.merged_shippable_cards} merged / {item.assigned_cards} assigned)",
        },
        "cost_efficiency": {
            "formula": "total_routing_cost_usd / merged_shippable_cards",
            "cost_per_merged_card_usd": cost_per_merged,
            "inputs": {
                "input_tokens": item.cost_inputs.input_tokens,
                "output_tokens": item.cost_inputs.output_tokens,
                "thinking_tokens": item.cost_inputs.thinking_tokens,
                "total_routing_cost_usd": round(item.cost_inputs.total_routing_cost_usd, 4),
                "merged_shippable_cards": item.merged_shippable_cards,
            },
        },
        "controls": [c.to_dict() for c in item.controls],
    }


class InMemoryPortfolioHealthProvider:
    """Deterministic read-only portfolio health provider (zero writes, zero gamification)."""

    def __init__(
        self,
        *,
        families: Sequence[FamilyPortfolioInput] = (),
        headroom: HostHeadroomInput | None = None,
    ) -> None:
        for fam in families:
            fam.validate()
        eff_headroom = headroom or HostHeadroomInput(ram_used_pct=42.0, free_disk_pct=28.0)
        eff_headroom.validate()
        self._families = tuple(families)
        self._headroom = eff_headroom

    def snapshot(self) -> dict[str, Any]:
        bar = evaluate_operational_bar(self._headroom, families=self._families)
        projected = [project_family_portfolio(f) for f in self._families]
        return sanitize_payload(
            {
                "read_only": True,
                "operational_bar": bar,
                "families": projected,
            }
        )


def format_portfolio_sse(snapshot: dict[str, Any]) -> bytes:
    """Format a single multiplexed read-only SSE event frame for portfolio health."""
    payload = json.dumps(sanitize_payload(snapshot), sort_keys=True)
    return f"event: portfolio\ndata: {payload}\n\n".encode("utf-8")


def render_portfolio_sections_html(snapshot: dict[str, Any]) -> str:
    """Render Top Operational Bar, Family Portfolio Health Matrix, and Control Posture Badges HTML."""
    bar = snapshot.get("operational_bar") or {}
    bar_html = (
        "<section aria-label='Operational Headroom'>"
        f"<p><strong>{html.escape(str(bar.get('status', 'HEADROOM OK')))}</strong> | "
        f"{html.escape(str(bar.get('ram_display', '')))} | "
        f"{html.escape(str(bar.get('disk_display', '')))} | "
        f"WIP: {html.escape(str(bar.get('wip_display', '')))}</p>"
        "</section>"
    )

    fam_rows: list[str] = []
    posture_blocks: list[str] = []
    for fam in snapshot.get("families") or []:
        gs = fam["gate_summary"]
        dora = fam["dora"]
        sp = fam["space_efficiency"]
        ce = fam["cost_efficiency"]
        ci = ce["inputs"]
        fam_rows.append(
            "<tr>"
            f"<td>{html.escape(fam['family'])}</td>"
            f"<td>{html.escape(gs['pass_badge'])} / {html.escape(gs['blocked_badge'])} (blockers: {int(gs['open_blockers'])})</td>"
            f"<td>DF {html.escape(dora['deployment_frequency'])} | LT {html.escape(dora['lead_time'])} | "
            f"CFR {html.escape(dora['change_failure_rate'])} | MTTR {html.escape(dora['recovery_time'])}</td>"
            f"<td>{html.escape(sp['label'])} <code>{html.escape(sp['formula'])}</code></td>"
            f"<td>${ce['cost_per_merged_card_usd']:.2f}/card <code>{html.escape(ce['formula'])}</code> "
            f"(in={ci['input_tokens']}, out={ci['output_tokens']}, think={ci['thinking_tokens']}, "
            f"cost=${ci['total_routing_cost_usd']:.2f})</td>"
            "</tr>"
        )
        badges = ", ".join(
            f"{html.escape(c['name'])}: [{html.escape(c['posture'])}]"
            for c in (fam.get("controls") or [])
        )
        if badges:
            posture_blocks.append(f"<p><strong>{html.escape(fam['family'])} Controls:</strong> {badges}</p>")

    tbody = "".join(fam_rows) or "<tr><td colspan='5'>No portfolio metrics recorded</td></tr>"
    matrix_html = (
        "<section aria-label='Portfolio Health Matrix'>"
        "<table><thead><tr><th>Family</th><th>Gates</th><th>DORA</th><th>SPACE Yield</th><th>Routing Cost</th></tr></thead>"
        f"<tbody>{tbody}</tbody></table></section>"
    )
    posture_html = (
        f"<section aria-label='Control Posture'>{''.join(posture_blocks)}</section>" if posture_blocks else ""
    )
    return bar_html + matrix_html + posture_html
