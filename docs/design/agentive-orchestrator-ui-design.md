# Agentive Orchestrator UI: Consolidated Architecture Design (Round 2)

**Status:** DRAFT (never self-approved) | **Scope:** Brand- and vendor-agnostic architecture for `AOUI`, unifying enterprise delivery visibility with a governed no-code studio over the durable workflow engine.

## 1. Requirements Derivation and Traceability Table

From the owner's lifecycle articles (*Series A: Sustainable Agentic Delivery Pipeline*, Holistic & Pillars 1–4; *Series B: AI harness orchestration in action*, Parts 1–3) and established literature, **the executable specification** threads every gate. Step-by-step derivation across all seven stages:

1. **Intention / Spec**: PRE-SEAT discovery (mode, context, data class, dependencies driving rate/latency/SLA/I/O) forms a Charter, RBAC rules, and Gherkin pre-code; unclear specs return; `features/` is locked against agent edits.
2. **Plan**: Score complexity pre-dispatch; enforce one owner/board per family, WIP/backpressure caps, and cross-family critical paths.
3. **Build**: Keep state in the durable workflow engine; enforce scoped agent RBAC, red-first tests, the test ratchet, and proposals only (0 self-close).
4. **Verify**: Trust recorded PR Gate A (readiness) and Gate B (green CI, `>= 85%` bundle/module cov, 0 skipped/deleted/weakened tests, real-URL UI journey, CVE/zero-leak, N-1/N diff, I/O budget, 0 open `BLOCKER`s).
5. **Release**: Promote hash-chained packages with adoption records across `Test..1/10/100%` flags, owner RACI sign-off, and automatic rollback.
6. **Operate**: Enforce read-only agent prod, DORA, named SPACE/cost formulas, nightly p95 (`<= 10%`), RAM/disk backpressure, and `Enforced..Roadmap` badges.
7. **Learn**: Feed failed gates to Red Returns and systemic faults (missing-card loops, shadow diffs) to Learning Returns (Spec, Routing, Harness).

| ID | Stage | Requirement | Source | Screen / Feature |
|---|---|---|---|---|
| R1 | Intention / Spec | PRE-SEAT charter (context, data class, deps, SLA, I/O, RBAC); reject unclear specs pre-code; edit locked Gherkin via PR. | Owner Series A (Holistic, P1, P3); SDD; BDD/Gherkin (Dan North; *Specification by Example*, Gojko Adzic); DDD (Eric Evans) | **W4 Studio** (`AOUI-F06`); **Drawer** (`AOUI-F03`) |
| R2 | Plan | Pre-dispatch complexity, WIP/backpressure caps, cross-family blockers, missing-card/cycle alerts, critical-path slack. | Owner Series A (P2), Series B (Part 1); DDD (Eric Evans) | **W2 Plan & Dependency Graph** (`AOUI-F04`) |
| R3 | Build by Agents | Durable runs as domain steps (Card, Role, Tier, Gate A, TDD Ratchet, PR); scoped agent RBAC/audit; 0 self-close. | Owner Series A (P2, P3), Series B (Part 2); TDD; RACI | **W1 Run Ledger** (`AOUI-F03`); **Access** (`AOUI-F01`) |
| R4 | Verify | Recorded Gate A/B proofs (`>= 85%` bundle/module cov, 0 skipped/deleted/weakened tests, CVE/zero-leak, I/O, N-1/N diff, real-URL journey, `BLOCKER` lock). | Owner Series A (Holistic, P4), Series B (Parts 2, 3); BDD; TDD | **W1 Run Ledger & Drawer** (`AOUI-F02`, `AOUI-F03`) |
| R5 | Release | Hash-chained packages, cross-package checks, adoption records, owner-signed staged flags (`Test..100%`), rollback lock. | Owner Series A (P4), Series B (Part 2); RACI; Staged delivery & feature flags | **W3 Release & Governance Desk** (`AOUI-F05`) |
| R6 | Operate | Family gates, DORA, named cost & SPACE formulas, RAM/disk backpressure, read-only agent prod, `Enforced..Roadmap` badges. | Owner Series A (P2, P4), Series B (Parts 1, 3); DORA; SPACE (Forsgren et al., 2021); CMMI L4 | **W1 Portfolio & Run Ledger** (`AOUI-F02`); **Masking** (`AOUI-F01`) |
| R7 | Learn | Translated faults, read-only Gate A breaker state, Red & Learning Returns (Spec/Routing/Harness), shadow comparator. | Owner Series A (Holistic, P2, P4), Series B (Parts 1, 2); CMMI L4; Lean UX (Jeff Gothelf) | **W1 Run Ledger** (`AOUI-F03`); **W3 Comparator** (`AOUI-F07`) |

## 2. Information Architecture and Screens

To cut cognitive load (*A Philosophy of Software Design*, John Ousterhout), Dashboard and Explorer merge into one workspace, while unbacked views (gamified leaderboards, "boss cards", ornamental charts, intake chat) drop. Four workspaces in lifecycle order share one shell:

```text
+----------------------------------------------------------+
| Top Bar: [Family][Trust][ID/SHA][Host RAM/Disk/WIP][Role]|
+--------+-----------------------------+-------------------+
| Rail   | Primary Canvas              | Evidence Drawer   |
| 1 Port.| W1: Gates + Run Milestones  | Charter->Spec->   |
| 2 Plan | W2: Blocker Matrix <=> DAG  | Card->Run->Gate-> |
| 3 Rel. | W3: Staged Rollout + Shadow | PR->Release, RACI |
| 4 Stud.| W4: Charter/Gherkin | Steps | & Masked Corr ID  |
+--------+-----------------------------+-------------------+
```

- **W1 — Portfolio & Run Ledger** (*Phase 1*): *Justified by R3, R4, R6, and R7 to unify family gate health, DORA/SPACE/cost formulas, backpressure, domain run milestones, and read-only breaker/learning returns.*
- **W2 — Plan & Dependency Graph** (*Phase 1*): *Justified by R2 to expose cross-family blockers, red PR locks, missing cards, cycles, and critical-path slack without SQL queries.*
- **W3 — Release & Governance Desk** (*Phase 2; Comparator in Phase 4*): *Justified by R5 and R7 to govern hash-chained packages, N-1/N diffs, adoptions, rollback locks, owner RACI sign-off, and shadow parity.*
- **W4 — Spec & Workflow Studio** (*Phase 3*): *Justified by R1 and R7 to let authorized humans compose PRE-SEAT charters, Gherkin specs, and typed workflow steps into Gate A/B PRs.*
- **Evidence & Lineage Drawer** (*All Phases*): *Justified by R1, R4, and R5 to prove full lineage from charter to production SHA in one click.*

## 3. Interaction Model

- **Drill-Down**: Expanding a family in **W1** projects runs as domain milestones (`Card -> Role -> Gate A -> TDD Ratchet -> Gate B -> PR`); clicking a badge opens the **Evidence Drawer**.
- **Matrix-First Topology**: **W2** defaults to a keyboard **Blocker Matrix** (`0d` slack first) and toggles to an orthogonal SVG DAG (1-hop/critical-path filters).
- **Lint-and-Propose Studio**: **W4** runs live validation (schema, gate floors, test-deletion guard, zero-leak/anonymity scan) and diff preview; submit opens a PR (0 live mutations).
- **Safe Commands (Phase 2+)**: Require **Dry-Run Preview** (preconditions, blast radius, rollback target); invalid model advice falls back to code rules.
- **Exception Alerts**: Pending owner RACI sign-off, open `BLOCKER`, tripped breaker, backpressure, or automatic SLO rollback only.
- **Lean UX Phase 1 Hypotheses (Gothelf)**: Benchmark triage first; test weekly on live read-only data: *H1* **W2** cuts blocked-card diagnosis to `<= 60s` median (0 CLI/DB queries); *H2* **Drawer** verifies Gate B proof in `<= 3` clicks for `100%` of sampled reviews.

## 4. Design System Tone

- **Lean Density**: 4/8 px grid, 1 px borders, system sans (`tabular-nums`), system mono for IDs, SHAs, Gherkin, and formulas. Zero web fonts, emoji, rank badges, or ornamental charts.
- **State Tokens** (color + icon + badge): `PASS` (green: PR & real-URL journey green, 0 blockers); `RED / BLOCKED` (red: failed gate, `< 85%` cov, skipped/deleted test, cycle/missing card, or open `BLOCKER`); `ADVISORY` (amber: pending RACI, N-1/N diff, backpressure); `SHADOW / DRY-RUN` (slate, dashed).
- **Tables, Graphs & Accessibility**: Tables default; DAGs serve topology only (`W2`, `W4`) with table parity. Light/Dark meet **WCAG 2.2 AA** (`>= 4.5:1` text, `>= 3:1` UI, keyboard nav). Empty shows prerequisites; loading shows age; errors show sanitized codes and correlation IDs.

## 5. Integrations Through Read Adapters

Per Clean Architecture (*Robert C. Martin*) and DDD Anti-Corruption Layers (*Eric Evans*), AOUI uses **one dedicated `SELECT`-only DB role (`aoui_ro`, `<= 2s` timeout, 0 DDL/DML grants) queried via parameterized Python read adapters** plus read-only durable workflow engine visibility API calls (**0 writes, 0 new databases**):

1. **Work-Tracker Adapter**: Family cards (`AOUI` included), complexity tags, `blocks`/`subtask`/`related` links, read-only returns, and public board sync parity.
2. **Code-Hosting & Board Adapter**: PR state, recorded Gate A/B checks, bundle/module coverage, test deltas, and public showcase board sync timestamps.
3. **Workflow Engine Visibility Adapter**: Translates runs across current orchestrator namespace routing (and dedicated family namespaces as the namespace-per-chief redesign lands), child workflows, and breaker states into domain milestones.
4. **Release Store Adapter**: Reuses queries over the hash-chained release store for packages, cross-package regressions, CVE findings, and adoption records.

Outputs pass a central redaction mapper before DTO creation. Refresh uses HTTP `ETag` (`304`) plus one multiplexed SSE stream per session.

## 6. Security

- **RBAC**: Reuses local login + optional OIDC mapped to `viewer` (read-only masked views; commands return HTTP 403 `ACCESS_DENIED`), `release-manager` (`viewer` + Phase 2–3 release plans and Studio PRs), and `owner` (exclusive RACI `Accountable` sign-off on promotions, rollbacks, and policy PRs). Agents hold API-only identities (**0 UI approval rights**).
- **Audit & Masking**: Logins, denials, fault views, and Phase 2+ commands emit structured append-only audit events (`correlationId`). Server redaction strips secrets, URIs, personal names, paths, hosts, ports, locations, and stack traces into sanitized codes (`STORE_UNAVAILABLE`, `CORR-204`).
- **Orchestrator-Only Commands & No Gate Bypass**: Phase 1 has 0 write endpoints. Phase 2+ actions call orchestrator APIs or open PRs (never engine/tracker tables). Code rules forbid **all** roles (`owner` included) from bypassing red Gate A/B, `< 85%` cov, skipped/deleted tests, missing rollback, or an open `BLOCKER`.

## 7. Workflow Definition Schema and Interpreter

To enable no-code editing without non-deterministic YAML programming, AOUI uses **a versioned declarative workflow-definition schema over typed, tested step templates, run by one deterministic generic interpreter workflow**:

- **Bounded Schema**: JSON-Schema-validated YAML/JSON declaring `schemaVersion`, `workflowId`, monotonic `definitionVersion`, SHA-256 `contentHash`, `preSeatBudget` (`maxIoMib`, `p95LatencyMs`), an acyclic graph of **typed step templates** (`spec_preflight`, `gate_a_evaluate`, `agent_tdd_build`, `verify_suite_and_journey`, `gate_b_evaluate`, `human_raci_signoff`, `staged_flag_promote`, `emit_return`), complexity routing, non-lowerable floors (`coverage >= 85%`, `p95Regression <= 10%`), and `RED_RETURN` / `LEARNING_RETURN` targets.
- **Forbidden & Code-Locked**: Arbitrary loops, inline scripts/expressions, raw shell/SQL/HTTP, clock/random reads, or removing constitutional steps (`gate_a_evaluate`, `gate_b_evaluate`, `zero_leak_scan`, `open_blocker_lock`, `human_raci_signoff`).
- **Replay & Determinism**: At run start, the orchestrator resolves `definitionVersion` + `contentHash` and **pins the immutable snapshot in the initial workflow input**; replays never re-read mutable files. One generic interpreter traverses the pinned DAG deterministically via engine activities, child workflows, timers, and RACI signals while all I/O and model calls stay inside idempotent template activities. Edits merge via PR as `definitionVersion + 1` for new runs.
- **No-Code UX**: Users wire and parameterize template blocks beside Gherkin in **W4**, run instant lint/dry-run checks, and click once to open a Gate A/B PR.

## 8. Versioning and Release Model

Specs (`features/*.feature`) and workflow definitions live in git; edits open a branch and PR gated by Gate A and Gate B (`>= 85%` bundle/module cov, 0 deleted/skipped/weakened tests, 0 open `BLOCKER`s). Gate B and nightly jobs compare `N-1` vs. `N` on reference data, enforce per-PR I/O budgets, and fail nightly scale runs on `> 10%` p95 regression. Merged changes form hash-chained packages with feature-adoption records, promoted across `Test -> Staging -> Pilot -> 1/10/100%` flags under signed owner RACI approval and mandatory automatic SLO rollback.

## 9. Front-End and Deployment Footprint

For a ~9 GiB RAM host at 91% disk (~8 GiB free), AOUI runs as one stateless Python ASGI container serving HTML with `<= 15 KB` vendored hypermedia swaps, server-computed inline SVG (`<= 6 KB` pan/zoom), and one `< 5 KB` Web Component in Phase 3. *Trade-off* (*Fundamentals of Software Architecture*, Richards & Ford): no offline client editing, buying **0 production Node build caches**, `< 80 MiB` RSS, minimal disk layers, and stable DOM locators. UI cards pass a single-worker red-then-green headless browser journey test via real `BASE_URL` and `AUTH_USER_FILE` (plus post-restart check). The existing panel stays untouched in Phase 1 and retires via Strangler Fig after Phase 2 parity.

## 10. Phase Plan

- **Phase 0 (`AOUI-C0`, in the orchestrator repository)**: Requires two external prerequisites before build dispatch: the owner grants the repository automation app access to private repository `agentive-orchestrator-ui` (today the app cannot read it), and locked `features/*.feature` specs (including `features/family_onboarding_routing.feature`) are committed separately to `agentive-orchestrator-ui` by PR. Because the orchestrator intake family map is defined in code today, `AOUI-C0` is a small code-and-config PR with tests in the orchestrator repository (family registry, dispatch allowlist, in-code intake mapping, chief working area) using the orchestrator's current namespace routing (a dedicated family namespace follows the approved namespace-per-chief redesign when it lands), verifying specs are present on the default branch of `agentive-orchestrator-ui`, and passing dry-run preflight.
- **Phase 1 (`AOUI-C1`..`AOUI-C4`, in `agentive-orchestrator-ui`)**: Read-only skeleton, CI, `aoui_ro` adapters, auth/RBAC, masking, **W1** (read-only breaker/returns), and **W2**.
- **Phase 2**: **W3** via orchestrator APIs; retire existing panel on parity.
- **Phase 3**: Workflow schema, deterministic interpreter, and **W4 Studio** opening Gate A/B PRs.
- **Phase 4**: Pilot family (`FAM-A`) shadow comparator -> advisory -> owner-signed live cutover.

## 11. Review Decisions (Points 1–10)

1. **Interpreter**: **Adopted with strict declarative bounds.** One deterministic interpreter runs a versioned schema composing typed, tested step templates, routing, and non-weakened thresholds (0 arbitrary control-flow code). Pinning `definitionVersion` + `contentHash` per run ensures replay determinism while **W4** gives a block/form no-code UX opening PRs.
2. **Phase 1 Scope**: **Read-only and small** (Foundation, **W1**, **W2**). Platform Gate A breaker fixes stay in platform cards; AOUI Phase 1 only shows breaker state and learning returns read-only.
3. **Data Access**: **Dedicated `SELECT`-only DB role (`aoui_ro`) + parameterized Python read-adapter queries** (plus engine visibility read API); 0 writes, 0 new DB, 0 DDL views in vendor schemas.
4. **Front End**: **Server HTML + `<= 15 KB` hypermedia + inline SVG** (`< 80 MiB` RSS, 0 Node build bloat on 91%-full disk).
5. **Reuse**: Reuse existing panel's local/OIDC auth (`viewer`, `release-manager`) and release/regression/security queries; **drop its gamified leaderboard**, boss cards, and chat; **retire existing panel after Phase 2 parity**.
6. **Roles**: **`viewer`, `release-manager`, `owner`**. **No `auditor` role in Phase 1** (read-only masked `viewer` covers full lineage audit).
7. **Family Routing**: **`AOUI-C0` lives in the orchestrator repository** (while `features/family_onboarding_routing.feature` stays in `agentive-orchestrator-ui` as the locked spec). Because the intake family map is defined in code today, `AOUI-C0` is a small code-and-config PR with tests through normal gates, using current orchestrator namespace routing (dedicated family namespace follows the approved namespace-per-chief redesign when it lands). Owner-granted repository automation app access is an external prerequisite, and `AOUI-C0` only verifies locked specs are present on the default branch (never seeding or editing them).
8. **Gherkin**: Neutral codes (`FAM-A`, `FAM-A-12`), declarative UI steps, and negative scenarios (**gate bypass impossible, viewer denied, masking, missing dependency, cycle**).
9. **Sizing & Readability**: Customer-readable cards sized in **COSMIC Function Points (ISO/IEC 19761: E, X, R, W)**.
10. **Project & Specs**: Tracked in project **`AOUI`**; locked specs live in **`features/`** inside private repo **`agentive-orchestrator-ui`** (committed separately by PR before build cards start).

## 12. Differences from the EL Outline

- **4 Workspaces, Not 5**: Merges Dashboard and Explorer into **W1** + **Drawer**; leads **W2** with a keyboard Blocker Matrix + server SVG over heavy canvas libs.
- **Template-Bounded Interpreter**: Limits YAML/JSON workflow definitions to typed step templates pinned per run (`definitionVersion` + `contentHash`), keeping gate locks in code.
- **Anti-Corruption Read Adapters**: Uses `aoui_ro` adapter queries + central zero-leak redaction instead of direct cross-table reads.
- **Additions**: `AOUI-C0` onboarding, PRE-SEAT I/O budgets, named SPACE/cost formulas, `Enforced..Roadmap` badges, COSMIC sizing, and Phase 4 Shadow Comparator.

## 13. Round 2 Changes

1. **`AOUI-C0` Repository & Code-and-Config Scope**: Moved `AOUI-C0`'s target `Repository` to the **orchestrator repository** (where the family registry, dispatch allowlist, and in-code work-tracker intake family map live), keeping `features/family_onboarding_routing.feature` in `agentive-orchestrator-ui` as the spec; stated that `AOUI-C0` is a small code-and-config change with tests delivered by PR through normal gates.
2. **Locked Specs Never Seeded by `AOUI-C0`**: Removed spec seeding from `AOUI-C0`; locked specs are committed separately to `agentive-orchestrator-ui` by PR before build cards start, and `AOUI-C0` Requirement 4 now verifies the specs are present on the default branch.
3. **External Repository App Prerequisite**: Listed the owner granting the repository automation app access to private repository `agentive-orchestrator-ui` (which the app cannot read today) as an external prerequisite on `AOUI-C0`, not chief work.
4. **Namespace Routing**: Removed a dedicated family namespace as a precondition; `AOUI` uses the orchestrator's current namespace routing, and a dedicated family namespace follows the approved namespace-per-chief redesign when it lands.
5. **Card Keys**: Retained draft placeholders `AOUI-E` and `AOUI-C0`..`AOUI-C4`.
6. **Consistent UI Repository Field**: Standardized all UI cards (`AOUI-C1`..`AOUI-C4`) to `Repository: agentive-orchestrator-ui (private)` with no owner prefix.
7. **COSMIC Arithmetic Verified**: Re-verified every COSMIC functional-process row (`E + X + R + W = Subtotal`), card total, and `AOUI-E` epic roll-up (`16 + 24 + 34 + 2 = 76 CFP`, matching `14 + 17 + 15 + 16 + 14 = 76 CFP`).
8. **Lean Scope & Traceability Preserved**: Added zero screens (4 workspaces + Evidence Drawer) and retained the full seven-stage traceability table.
9. **Anonymity & Field Neutrality**: Kept vendor-neutral, anonymous wording throughout while retaining `TemporalNamespace` as the existing card mapping field label.

## 14. Owner-Requested Agent Fleet and Cost/Effort Accounting (Defined Backlog Features)

**Status:** Defined, scoped backlog features requested by the owner on 27 Dec 2026. They are specified here and in `features/`, and are **not** part of the first build card `AOUI-2` (Phase 0 onboarding) or of the Phase 1 cards `AOUI-3`..`AOUI-6`. No new workspace is added: the panels live inside **W1 Portfolio & Run Ledger** and reuse the Evidence & Lineage Drawer. Records are anonymised: role-based logical agent names only, no personal names, prompt bodies, secrets, hosts, ports, or filesystem paths.

### 14.1 Traceability

| ID | Stage | Requirement | Source | Screen / Feature |
|---|---|---|---|---|
| R8 | Build / Operate | Per-dispatch role, resolved model, effort, rework round, capability tier, units/tokens, and estimated cost are emitted and persisted durably for live and historical accounting. | Owner request (27 Dec 2026); agent-economics metadata and benchmarking skill (per-prompt metadata log); SPACE (Forsgren et al., 2021) | **Precondition** (`AOUI-F12`) feeding **W1** panels |
| R9 | Build | Show, per active agent, role, resolved model, effort tier, current workflow/card, rework-round count, and chosen capability tier. | Owner request (27 Dec 2026); rework-escalation rule (route to a more capable tier vs refine input) | **W1 Agent-Fleet Panel** (`AOUI-F13`) |
| R10 | Operate / Learn | Account for units/tokens per agent, role, and job, with day/week rollups, daily-cap status, and effort x model estimated cost. | Owner request (27 Dec 2026); agent-economics metrics (cost units per point, model mix) | **W1 Cost & Effort Accounting Panel** (`AOUI-F14`) |

### 14.2 `AOUI-F12` Precondition: Dispatch Metadata Emission and Durable Ledger (orchestrator repository)

- **Emit**: for every dispatch the orchestrator emits one metadata record. The record keeps the agent-economics per-prompt metadata schema: `ts`, `family`, logical `agent_id`, `prompt_file` and `prompt_sha256` (never the prompt body or secrets), `prompt_ratios`, `owner_ratios`, `alpha`, `final_weights`, `role`, `band`, `flags`, `step_budget`, chosen/resolved model, `Q` per model, `floor`, `ceiling`, `rationale`; plus the dispatch accounting fields requested by the owner: `effort` tier, `workflow_id`, `card_key`, `units`, `tokens`, `estimated_cost`, `rework_round`, and `capability_tier`. The completion line per job (role, band, model, effort, steps, rounds, first_pass, flags) is appended as a linked record.
- **Persist**: records are appended to an **append-only ledger** in the VM PostgreSQL store, schema `agent-economics` (logical name; created by the orchestrator change, not by AOUI). No `UPDATE` or `DELETE` grants; corrections are new appended records referencing the original. Retention keeps history for day/week and longer rollups.
- **Non-blocking**: the logging hook never blocks a dispatch. If the store is unavailable, records go to a local spool and are appended later with their original timestamp; deferred writes are counted and surfaced, never dropped silently.
- **Honesty**: missing usage is stored as `unknown`, never `0`; estimates carry their rate source and rate date, and relative cost units are used where no public price exists.
- **Engine visibility**: rework-round count, input-soundness verdict, and chosen capability tier are also workflow state / search attributes in the durable workflow engine, so the panels can cross-check the ledger against engine history.
- **Spec**: `features/agent_dispatch_metadata_ledger.feature` (5 scenarios).

### 14.3 `AOUI-F13` Live Agent-Fleet Panel (W1)

Per active agent: role, resolved model (shown as role-resolved tier), effort tier, current workflow and card, rework-round count, and chosen capability tier. Data comes from the role-to-model routing configuration (provider-agnostic), the engine visibility adapter (running workflows and escalation state), and the latest ledger records. A rework escalation to a more capable tier is visible with a link to the decision in engine history. If `AOUI-F12` is not delivered, the panel shows `METADATA_NOT_AVAILABLE` and never guesses or shows zero. Read-only through `aoui_ro` (`SELECT` only on the ledger). **Spec**: `features/agent_fleet_panel.feature` (4 scenarios).

### 14.4 `AOUI-F14` Cost and Effort Accounting Panel (W1)

Units and tokens per agent, role, and job; rollups by day and week and by agent, role, and job, including finished dispatches; status against configured daily caps (for example a top-tier daily unit cap) with `WITHIN_CAP` / `ADVISORY: CAP REACHED`; estimated cost by effort tier x model tier with the estimate basis shown. Historical rollups read the persisted ledger, so accounting does not depend on the live view. Unknown usage is displayed as `unknown` with a count of unknown records. **Spec**: `features/cost_effort_accounting_panel.feature` (4 scenarios).

### 14.5 Backlog Cards and COSMIC Size (ISO/IEC 19761)

| Backlog card | Feature | Repository | Entry (E) | Exit (X) | Read (R) | Write (W) | Total (CFP) |
|---|---|---|---:|---:|---:|---:|---:|
| Dispatch metadata emission and append-only ledger (precondition) | `AOUI-F12` | orchestrator repository | 3 | 4 | 3 | 3 | 13 |
| Live agent-fleet panel | `AOUI-F13` | `agentive-orchestrator-ui` | 2 | 3 | 4 | 0 | 9 |
| Cost and effort accounting panel with rollups and cap status | `AOUI-F14` | `agentive-orchestrator-ui` | 3 | 4 | 4 | 0 | 11 |
| **Backlog total** | | | **8** | **11** | **11** | **3** | **33 CFP** |

Dependencies: `AOUI-F13` and `AOUI-F14` depend on `AOUI-F12` and on the Phase 1 skeleton (`AOUI-3`). These backlog items are tracked as defined features; they are scheduled after the first build card and are not dispatched with it.
