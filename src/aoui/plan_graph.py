"""AOUI-1 / AOUI-C4 (UC-AOUI-03 / AOUI-FS-03 / AOUI-F04): Cross-Family Blocker Matrix, Critical-Path Slack, Integrity Triage, and Orthogonal SVG Dependency DAG."""

from __future__ import annotations

from dataclasses import dataclass
import heapq
import html
import urllib.parse
from typing import Any, Protocol, Sequence

from .masking import sanitize_payload, sanitize_text

VALID_PLAN_VIEWS = frozenset({"matrix", "dag"})
VALID_COMPLEXITY_BANDS = frozenset({"S1", "S2", "S3", "S4"})


@dataclass(frozen=True)
class PlanCardNode:
    """Read-only cross-family card & pull-request dependency node."""

    card_key: str
    family: str
    pull_request: str = ""
    pr_red: bool = False
    gate_a: str = "PASS"
    gate_b: str = "PASS"
    duration_days: int = 1
    blocked_by: tuple[str, ...] = ()
    complexity_band: str = "S2"

    def validate(self) -> None:
        if not str(self.card_key or "").strip():
            raise ValueError("card_key must be non-empty")
        if not str(self.family or "").strip():
            raise ValueError("family must be non-empty")
        if int(self.duration_days) <= 0:
            raise ValueError("duration_days must be positive")
        if self.complexity_band not in VALID_COMPLEXITY_BANDS:
            raise ValueError(
                f"invalid complexity_band {self.complexity_band!r}; expected {sorted(VALID_COMPLEXITY_BANDS)}"
            )


class PlanGraphProvider(Protocol):
    """Read-only cross-family dependency plan & DAG provider contract."""

    def snapshot(
        self,
        *,
        family: str | None = None,
        view: str = "matrix",
        selected_card: str | None = None,
    ) -> dict[str, Any]: ...


def _detect_cycle_nodes(keys: Sequence[str], adj: dict[str, list[str]]) -> set[str]:
    """Identify all vertices belonging to any directed cycle via Tarjan's SCC algorithm."""
    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    in_cycle: set[str] = set()

    def strongconnect(v: str) -> None:
        nonlocal index_counter
        indices[v] = index_counter
        lowlink[v] = index_counter
        index_counter += 1
        stack.append(v)
        on_stack.add(v)

        for w in adj.get(v, ()):
            if w not in indices:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])

        if lowlink[v] == indices[v]:
            scc: list[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                scc.append(w)
                if w == v:
                    break
            if len(scc) > 1 or (len(scc) == 1 and v in adj.get(v, ())):
                in_cycle.update(scc)

    for k in keys:
        if k not in indices:
            strongconnect(k)
    return in_cycle


def project_dependency_plan(
    cards: Sequence[PlanCardNode],
    *,
    family_filter: str | None = None,
    view: str = "matrix",
    selected_card: str | None = None,
) -> dict[str, Any]:
    """Compute cross-family blocker locks, missing dependencies, Tarjan cycle isolation, and CPM slack."""
    norm_view = str(view or "matrix").strip().lower()
    if norm_view not in VALID_PLAN_VIEWS:
        raise ValueError(f"Unsupported plan view {view!r}; expected {sorted(VALID_PLAN_VIEWS)}")

    known: dict[str, PlanCardNode] = {}
    ordered_keys: list[str] = []
    for c in cards:
        c.validate()
        key = c.card_key.strip()
        if key in known:
            raise ValueError(f"Duplicate card_key in dependency plan: {key!r}")
        known[key] = c
        ordered_keys.append(key)

    adj: dict[str, list[str]] = {k: [] for k in ordered_keys}
    missing_by_card: dict[str, list[str]] = {k: [] for k in ordered_keys}
    existing_preds: dict[str, list[str]] = {k: [] for k in ordered_keys}

    for k in ordered_keys:
        node = known[k]
        for dep_raw in node.blocked_by:
            dep = dep_raw.strip()
            if not dep:
                continue
            if dep not in known:
                missing_by_card[k].append(dep)
            else:
                adj[dep].append(k)
                existing_preds[k].append(dep)

    cycle_nodes = _detect_cycle_nodes(ordered_keys, adj)

    # Topological sort & Critical-Path Method (CPM) over the isolated acyclic subgraph
    acyclic_keys = [k for k in ordered_keys if k not in cycle_nodes]
    acyclic_adj: dict[str, list[str]] = {k: [w for w in adj[k] if w not in cycle_nodes] for k in acyclic_keys}
    acyclic_preds: dict[str, list[str]] = {
        k: [p for p in existing_preds[k] if p not in cycle_nodes] for k in acyclic_keys
    }
    in_deg: dict[str, int] = {k: len(acyclic_preds[k]) for k in acyclic_keys}

    ready_heap = [k for k in acyclic_keys if in_deg[k] == 0]
    heapq.heapify(ready_heap)
    topo_order: list[str] = []
    while ready_heap:
        u = heapq.heappop(ready_heap)
        topo_order.append(u)
        for w in acyclic_adj[u]:
            in_deg[w] -= 1
            if in_deg[w] == 0:
                heapq.heappush(ready_heap, w)

    es: dict[str, int] = {}
    ef: dict[str, int] = {}
    for u in topo_order:
        es[u] = max((ef[p] for p in acyclic_preds[u]), default=0)
        ef[u] = es[u] + known[u].duration_days

    horizon = max((ef[u] for u in topo_order), default=0)
    lf: dict[str, int] = {}
    ls: dict[str, int] = {}
    slack_days: dict[str, int] = {}
    for u in reversed(topo_order):
        lf[u] = min((ls[w] for w in acyclic_adj[u]), default=horizon)
        ls[u] = lf[u] - known[u].duration_days
        slack_days[u] = max(0, ls[u] - es[u])

    # Propagate upstream red PR / gate failures along topological order
    red_blocked: dict[str, bool] = {}
    for u in topo_order:
        c = known[u]
        own_red = bool(c.pr_red or c.gate_a.upper() != "PASS" or c.gate_b.upper() != "PASS" or missing_by_card[u])
        upstream_red = any(red_blocked.get(p, False) for p in acyclic_preds[u])
        red_blocked[u] = own_red or upstream_red

    all_projected: dict[str, dict[str, Any]] = {}
    display_sequence = topo_order + [k for k in ordered_keys if k in cycle_nodes]

    for rank, k in enumerate(display_sequence):
        c = known[k]
        in_cyc = k in cycle_nodes
        missing = missing_by_card[k]
        integrity_badges = [f"MISSING_DEPENDENCY: {sanitize_text(m)}" for m in missing]
        fault_badges = ["DEPENDENCY_CYCLE"] if in_cyc else []

        locks: list[str] = []
        for p in existing_preds[k]:
            up = known[p]
            if up.pr_red and up.pull_request:
                locks.append(f"Blocked by {sanitize_text(p)} ({sanitize_text(up.pull_request)} RED)")
            elif p in cycle_nodes or red_blocked.get(p, False):
                locks.append(f"Blocked by {sanitize_text(p)}")

        if missing:
            gate_status = "Gate A: HALTED"
        elif c.gate_a.upper() != "PASS":
            gate_status = f"Gate A: {sanitize_text(c.gate_a.upper())}"
        elif c.gate_b.upper() != "PASS":
            gate_status = f"Gate B: {sanitize_text(c.gate_b.upper())}"
        else:
            gate_status = "Gates: PASS"

        is_blocked = bool(in_cyc or missing or red_blocked.get(k, False) or locks)
        status = "RED / BLOCKED" if is_blocked else "READY / ON TRACK"

        if in_cyc:
            s_val: int | None = None
            s_disp = "ISOLATED (CYCLE)"
        else:
            s_val = 0 if (locks and slack_days[k] == 0) else slack_days[k]
            s_disp = f"{s_val}d"

        all_projected[k] = {
            "card_key": sanitize_text(k),
            "family": sanitize_text(c.family.strip()).upper(),
            "pull_request": sanitize_text(c.pull_request.strip()),
            "pr_red": c.pr_red,
            "complexity_band": c.complexity_band,
            "status": status,
            "gate_status": gate_status,
            "upstream_locks": locks,
            "integrity_badges": integrity_badges,
            "fault_badges": fault_badges,
            "in_cycle": in_cyc,
            "topological_rank": None if in_cyc else rank,
            "slack_days": s_val,
            "slack_display": s_disp,
            "blocked_by": [sanitize_text(b.strip()) for b in c.blocked_by if b.strip()],
        }

    fam_norm = sanitize_text(family_filter.strip()).upper() if family_filter and family_filter.strip() else None
    visible_keys: list[str] = []
    dag_keys_set: set[str] = set()
    for k in display_sequence:
        item = all_projected[k]
        if fam_norm is None or item["family"] == fam_norm:
            visible_keys.append(k)
            dag_keys_set.add(k)
            for p in existing_preds[k]:
                dag_keys_set.add(p)

    dag_keys = [k for k in display_sequence if k in dag_keys_set]
    edges = [
        {"from": sanitize_text(p), "to": sanitize_text(k)}
        for k in dag_keys
        for p in existing_preds[k]
        if p in dag_keys_set
    ]

    sel_clean = sanitize_text(selected_card.strip()) if selected_card and selected_card.strip() else ""
    return sanitize_payload(
        {
            "read_only": True,
            "view": norm_view,
            "family_filter": fam_norm or "",
            "selected_card": sel_clean,
            "topological_order": [sanitize_text(k) for k in topo_order],
            "nodes": [all_projected[k] for k in visible_keys],
            "dag_nodes": [all_projected[k] for k in dag_keys],
            "edges": edges,
        }
    )


class InMemoryPlanGraphProvider:
    """Deterministic read-only cross-family dependency plan provider (`W = 0`)."""

    def __init__(self, *, cards: Sequence[PlanCardNode] = ()) -> None:
        seen: set[str] = set()
        for c in cards:
            c.validate()
            key = c.card_key.strip()
            if key in seen:
                raise ValueError(f"Duplicate card_key in dependency plan: {key!r}")
            seen.add(key)
        self._cards = tuple(cards)

    def snapshot(
        self,
        *,
        family: str | None = None,
        view: str = "matrix",
        selected_card: str | None = None,
    ) -> dict[str, Any]:
        return project_dependency_plan(
            self._cards,
            family_filter=family,
            view=view,
            selected_card=selected_card,
        )


def _build_plan_href(family: str, view: str, selected_card: str) -> str:
    params: list[tuple[str, str]] = []
    if family:
        params.append(("family", family))
    params.append(("view", view))
    if selected_card:
        params.append(("card", selected_card))
    return "/plan?" + urllib.parse.urlencode(params)


def _render_orthogonal_svg(dag_nodes: Sequence[dict[str, Any]], edges: Sequence[dict[str, str]], selected_card: str) -> str:
    box_w, box_h, gap_y, pad_x, pad_y = 320, 68, 36, 32, 24
    total_h = max(120, pad_y * 2 + len(dag_nodes) * (box_h + gap_y))
    total_w = 440
    coords: dict[str, tuple[int, int]] = {}
    node_elems: list[str] = []

    for idx, node in enumerate(dag_nodes):
        x = pad_x
        y = pad_y + idx * (box_h + gap_y)
        key = str(node["card_key"])
        coords[key] = (x, y)
        is_sel = "true" if key == selected_card else "false"
        stroke_w = "3" if key == selected_card else "1.5"
        badges = ", ".join([*node.get("fault_badges", []), *node.get("integrity_badges", [])])
        badge_txt = f" [{badges}]" if badges else ""
        node_elems.append(
            f'<g data-card="{html.escape(key)}" data-selected="{is_sel}">'
            f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="6" fill="none" stroke="currentColor" stroke-width="{stroke_w}"/>'
            f'<text x="{x + 12}" y="{y + 24}" font-size="13">{html.escape(key)} ({html.escape(node["family"])}){html.escape(badge_txt)}</text>'
            f'<text x="{x + 12}" y="{y + 48}" font-size="12">{html.escape(node["status"])} | Slack: {html.escape(node["slack_display"])}</text>'
            "</g>"
        )

    edge_elems: list[str] = []
    for edge in edges:
        src = coords.get(edge["from"])
        dst = coords.get(edge["to"])
        if src and dst:
            sx, sy = src[0] + box_w // 2, src[1] + box_h
            dx, dy = dst[0] + box_w // 2, dst[1]
            mid_y = (sy + dy) // 2
            edge_elems.append(
                f'<path d="M {sx} {sy} V {mid_y} H {dx} V {dy}" fill="none" stroke="currentColor" stroke-width="1.5"/>'
            )

    return (
        f'<svg role="img" aria-label="Cross-family Dependency DAG" width="{total_w}" height="{total_h}" '
        f'viewBox="0 0 {total_w} {total_h}">'
        f"{''.join(edge_elems)}{''.join(node_elems)}</svg>"
    )


def render_plan_workspace_html(plan_snapshot: dict[str, Any], *, role: str = "viewer") -> str:
    """Render W2 Cross-Family Plan & Dependency Graph (Blocker Matrix or Orthogonal SVG DAG)."""
    view = str(plan_snapshot.get("view") or "matrix")
    fam = str(plan_snapshot.get("family_filter") or "")
    sel = str(plan_snapshot.get("selected_card") or "")

    matrix_href = html.escape(_build_plan_href(fam, "matrix", sel))
    dag_href = html.escape(_build_plan_href(fam, "dag", sel))
    matrix_curr = ' aria-current="page"' if view == "matrix" else ""
    dag_curr = ' aria-current="page"' if view == "dag" else ""

    nav_html = (
        "<nav aria-label='Plan View Toggle'>"
        f'<a href="/"{""}>Portfolio &amp; Run Ledger</a> | '
        f'<a href="{matrix_href}" accesskey="m"{matrix_curr}>Blocker Matrix</a> | '
        f'<a href="{dag_href}" accesskey="g"{dag_curr}>Dependency DAG</a>'
        "</nav>"
    )

    if view == "dag":
        svg_block = _render_orthogonal_svg(
            plan_snapshot.get("dag_nodes") or [],
            plan_snapshot.get("edges") or [],
            sel,
        )
        body_section = (
            "<section aria-label='Dependency DAG'>"
            "<h2>Dependency DAG (Topological Orthogonal View)</h2>"
            f"{svg_block}</section>"
        )
    else:
        rows_html: list[str] = []
        for n in plan_snapshot.get("nodes") or []:
            locks = "; ".join(n.get("upstream_locks") or []) or "None"
            badges = "; ".join([*n.get("integrity_badges", []), *n.get("fault_badges", [])]) or "Clean"
            row_href = html.escape(_build_plan_href(fam, view, str(n["card_key"])))
            rows_html.append(
                "<tr>"
                f"<td>{html.escape(n['family'])}</td>"
                f"<td><a href=\"{row_href}\">{html.escape(n['card_key'])}</a></td>"
                f"<td>{html.escape(n['status'])}</td>"
                f"<td>{html.escape(n['gate_status'])}</td>"
                f"<td>{html.escape(locks)}</td>"
                f"<td>{html.escape(n['slack_display'])}</td>"
                f"<td>{html.escape(badges)}</td>"
                "</tr>"
            )
        tbody = "".join(rows_html) or "<tr><td colspan='7'>No plan cards recorded</td></tr>"
        body_section = (
            "<section aria-label='Blocker Matrix'>"
            "<h2>Blocker Matrix</h2>"
            "<table><thead><tr><th>Family</th><th>Card</th><th>Status</th><th>Gates</th><th>Upstream Lock</th><th>Slack</th><th>Integrity</th></tr></thead>"
            f"<tbody>{tbody}</tbody></table></section>"
        )

    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Agentive Orchestrator UI - Plan &amp; Dependency Graph</title>"
        "<style>:root{color-scheme:light dark}body{font-family:system-ui,sans-serif;margin:16px}"
        "table{border-collapse:collapse;width:100%;margin-top:12px}th,td{border:1px solid #888;padding:6px 8px;text-align:left}</style></head>"
        f"<body><header><h1>Plan &amp; Dependency Graph</h1><p>Mode: read-only | Role: {html.escape(role)}</p>{nav_html}</header>"
        f"<main>{body_section}</main></body></html>"
    )
