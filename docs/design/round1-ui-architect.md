# Agentive Orchestrator UI: Round 1 Architecture

## 1. Lifecycle Traceability Table

Derived before screen design (`Series A/B` = owner's articles). Every screen maps to >=1 row; unbacked views drop.

| ID | Stage | Requirement | Source | Screen |
|---|---|---|---|---|
| R1 | Intention / Spec | PRE-SEAT Charter (mode, context, data class, deps, SLA, I/O budget, RBAC); reject unclear specs pre-code; edit locked Gherkin via PR. | Series A Holistic, Pillars 1, 3; DDD; Lean UX; SDD, BDD/Gherkin, Specification by Example | S2 |
| R2 | Plan | Family cards, complexity, WIP/concurrency caps, backpressure, card/PR critical path. | Series A Pillar 2 | S3 |
| R3 | Build | Durable runs as domain steps (card, role, model tier, TDD ratchet), RBAC audit, no self-close. | Series A Pillars 2-3; TDD | S4 |
| R4 | Verify | Gate A (checklist, card exists) & Gate B (PR CI, >=85% cov, no deleted/skipped/weakened test, CVE/leak, I/O & p95<=10%, real-URL UI journey, N-1/N diff); blocker->red; full lineage. | Series A Holistic, Pillar 4; Series B Parts 2-3 | S4; Drawer |
| R5 | Release | Hash-chained packages across test, staging, pilot, 1/10/100% flags; adoption record; verified rollback; signed Owner RACI. | Series A Pillar 4; Series B Part 2; RACI; Progressive Delivery | S5 |
| R6 | Operate | Family gates, DORA, RAM/disk/backpressure, read-only agent prod, Running-vs-Roadmap controls, cost & SPACE formulas. | Series A Pillar 2; Series B Parts 1, 3; DORA; SPACE (2021); CMMI L4 | S1 |
| R7 | Learn | Red/learning returns to spec, routing, harness; shadow/advisory advice vs Owner decisions & benchmarks. | Series A Holistic; Series B Parts 1-2 | S5; S2 |

## 2. Information Architecture & Navigation

Four zones unify dashboard and no-code IDE at low cognitive load (Philosophy of Software Design, deep modules):
- **Top Bar**: Family filter, trust pill (`LIVE`, `ADVISORY`, `SHADOW`, `DRY-RUN`), ID/SHA jump, RAM/disk/WIP pill, RBAC role (`Viewer`, `Operator`, `Owner`).
- **Left Rail**: Five keyboard-driven workspaces (`S1`-`S5`) in lifecycle order.
- **Center**: Tables (`S1,S4,S5`), split spec/step IDE (`S2`), table+DAG (`S3`).
- **Right Drawer & Tray**: Selecting any item shows lineage (`Charter->Spec->Card->Run->Gate A/B->PR->Release`) and RACI log; `S2,S4` add a tray for lint, cost, Gate-A dry-run.

```text
+---------------------------------+
|[Fam][SHADOW][ID/SHA][Host][Role]|
+----+-------------+--------------+
|S1-5|Header+Filter| Lineage/RACI |
|Rail|-------------| Charter->Spec|
|    |S1,4,5:Tables| ->Card->Run->|
|    |S2:Spec|Steps| PR->Release  |
|    |S3:List|DAG  |              |
|    |-------------+--------------|
|    |Tray: Lint, Cost, Gate-A    |
+----+-------------+--------------+
```

## 3. Screen Inventory

Gamified leaderboards, boss-card tabs, and intake chats lack lifecycle backing and are dropped (efficiency->`S1`, blockers->filters, intake->`S2`).

| Screen | Purpose | Regions & Key Data | Primary Actions |
|---|---|---|---|
| **S1 Overview** (`R4,R6`) | Health, capacity, cost | Gate Matrix; DORA/SPACE Table; Host Bar; Cost & Controls (`Running`/`Roadmap`). Data: gates/blockers, lead time, CFR, MTTR, RAM/disk, cost inputs. | Filter blockers; pause dispatch; inspect cost. |
| **S2 Studio** (`R1,R7`) | Spec & step IDE | PRE-SEAT Form; Locked Gherkin Editor + return notes; Step Composer (templates + schema); Tray. Data: SLA/I/O, scenarios, params, lint. | Gate-A dry-run; Proposal PR (no live write). |
| **S3 Plan Map** (`R2`) | Tracker & PR flow | Synced Card/PR Table; Critical-Path DAG. Data: complexity, WIP cap, blockers, PR state. | Trace critical path; flag missing cards. |
| **S4 Inspector** (`R3,R4`) | Run & gate proof | Milestone Strip (`Card->Role->Gate A->TDD->Gate B`); Evidence Table; Raw Log Drawer. Data: cov, no-skip, CVE/leak, I/O & p95, UI trace, N-1/N diff, faults. | Compare N-1/N diff; red-return; halt loops. |
| **S5 Release** (`R5,R7`) | Rollout & RACI | Package Table; Pipeline (`Test->Staging->Pilot->1/10/100%`); Adoption/Rollback List; Shadow Ledger. Data: hash, flag %, rollback, RACI, parity. | Sign Owner approval; rollback; adapter swap. |

## 4. Clean & Lean Design System Tone

- **Density & Type**: 4/8 px grid, flat borders, system sans (`tabular-nums`), system mono for IDs, SHAs, Gherkin, formulas. No web fonts, emoji, rank badges, or ornamental charts.
- **States** (color + icon + token): *Gate Green* = PR/journey pass; *Gate Red / Blocked* = failed gate or open blocker (Golden Principles v4.0); *Advisory Amber* = pending Owner RACI, N-1/N diff, backpressure; *Shadow Slate* = dashed border + `SHADOW`/`DRY-RUN` pill.
- **Tables vs Graphs**: Tables default for scanning, sorting, formulas; DAGs only for topology (`S2,S3`).
- **Accessibility & States**: Light (default) & Dark themes at **WCAG 2.2 AA** (4.5:1 text, 3:1 UI/edge contrast, keyboard-first, table toggle per DAG). *Empty*: prerequisite + 1 CTA. *Error*: fault code, boundary, correlation ID, remedy. *Loading*: skeletons + age.

## 5. Lightweight Front-End Architecture & Migration

- **Host (~9 GiB RAM, ~8 GiB free disk) & Boundaries**: Clean Architecture, DIP, ISP, Humble Object via stateless Python Remote Facade & Two Step View (PoEAA). Read ports query release store and orchestrator views; command ports open PRs or call orchestrator APIs, never writing engine tables.
- **Stack, Refresh & Graph Weight (Fundamentals of Software Architecture)**: Server HTML + hypermedia (~14 KB gz) + one Web Component island (~4 KB gz) for `S2`, over a Virtual-DOM SPA (45-150+ KB gz, build cache, duplicate state). *Trade-off*: no offline edits, keeping RAM <50 MB and disk churn minimal. One SSE stream + ETag `304` drives refresh. Server Sugiyama layout emits inline W3C SVG (+ ~6 KB pan/zoom) over 100-300 KB canvas/WebGL libs, keeping DOM accessibility and locators.
- **Verification & Cutover**: Gate B runs red-then-green headless browser journey tests via real URL and local/OIDC login per P0 flow. Legacy panel retires via Strangler Fig: reuse release queries, regression/security views, auth; drop UI once `S1,S5` pass parity.

## 6. Disagreements with EL Outline & Additions

1. **No generic YAML/JSON interpreter**: Untyped interpretation in a durable engine causes Inner-Platform Effect and Fragility (Agile PPP), hiding replay history behind generic events. `S2` wires versioned, tested step templates (`Strategy`/`Template Method`), merged as typed definitions + Gherkin via PR.
2. **Fix Gate-A loops early**: Phase 1 ships `S1,S3,S4` read-only + Gate-A preflight and missing-card loop breakers; Phase 2 ships `S5` + `S2` PRE-SEAT & Gherkin PRs; Phase 3 adds step composition; Phase 4 runs pilot shadow-to-advisory cutover.
3. **No direct UI SQL to tool tables**: Wrap engine/tracker schemas behind orchestrator read adapters (DIP) so upgrades never break UI.
4. **Additions**: PRE-SEAT scale/I/O budgets, locked-grader separation, Shadow-vs-Actual RACI ledger, cost/SPACE formulas, `Running vs Roadmap` badges.
