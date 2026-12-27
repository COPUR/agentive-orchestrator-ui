# Agentive Orchestrator UI (`AOUI`): Epic, Onboarding, and Phase-1 Card Drafts (Round 2)

**Status:** DRAFT (for owner and Engineering Lead review; never self-approved)  
**Sizing Method:** COSMIC Function Points (ISO/IEC 19761 — Common Software Measurement International Consortium), counting data movements of one Data Group across the application boundary: **Entry (`E`)**, **Exit (`X`)**, **Read (`R`)**, and **Write (`W`)** (`1 movement = 1 CFP`). Phase-1 UI cards (`AOUI-C1`..`AOUI-C4`) are strictly read-only (`W = 0` on persistent databases; structured audit events exit to the external log stream as `X`).  
**Specification Rule:** Executable Gherkin specifications under `features/` in the private repository `agentive-orchestrator-ui` (including `features/family_onboarding_routing.feature`) are the single locked source of truth, committed separately by pull request before build cards start and never seeded or edited by `AOUI-C0` or build cards; cards carry `@UC-AOUI-*` / `@AOUI-F*` tags and scenario summaries only.

---

## `AOUI-E` — Epic: Agentive Orchestrator UI (Phase 1 Read-Only Visibility & Lineage Core)

- **Title:** Agentive Orchestrator UI: Read-Only Enterprise Delivery Ledger, Gate Lineage, and Cross-Family Plan Graph
- **Use-case mapping:**
  - UseCaseId: `UC-AOUI-00`, `UC-AOUI-01`, `UC-AOUI-02`, `UC-AOUI-03`
  - FeatureSetId: `AOUI-FS-00`, `AOUI-FS-01`, `AOUI-FS-02`, `AOUI-FS-03`
  - FeatureId: `AOUI-F00`, `AOUI-F01`, `AOUI-F02`, `AOUI-F03`, `AOUI-F04`
  - Gherkin: `features/family_onboarding_routing.feature`, `features/access_control_and_masking.feature`, `features/portfolio_health.feature`, `features/run_ledger_and_evidence.feature`, `features/plan_and_dependency_graph.feature`
  - TemporalNamespace: current orchestrator namespace routing (dedicated family namespace follows the approved namespace-per-chief redesign when it lands)
  - WorkflowIdPattern: `aoui-epic-{card_key}`
  - Repository: agentive-orchestrator-ui (private) (UI cards `AOUI-C1`..`AOUI-C4` and all locked specs; `AOUI-C0` routing change in orchestrator repository)

### Customer-Readable Summary
Provide a clean, accessible enterprise web interface that lets product owners, release managers, and stakeholders inspect AI-assisted software delivery from specification to verified pull request in one place. Phase 1 establishes orchestrator routing for the `AOUI` product family under the orchestrator's current namespace routing and delivers a lightweight, strictly read-only visibility layer covering role-based access control, automatic sensitive-data masking, portfolio delivery metrics with transparent formulas, domain-level workflow run milestones, Gate A/B verification proofs, and cross-family dependency critical paths—without adding any new database or altering active delivery pipelines.

### Requirements
1. Register family `AOUI` in the orchestrator repository via a small code-and-config PR with tests (updating the in-code intake family map, family registry, dispatch allowlist, and chief working area under current orchestrator namespace routing, without requiring a dedicated family namespace as a precondition) and verify locked specs are present on the default branch of `agentive-orchestrator-ui` (`AOUI-C0`).
2. Deliver a lightweight server-rendered web application (`< 80 MiB` runtime memory, zero production Node build chain, zero new database) reading strictly via a `SELECT`-only database role (`aoui_ro`) and read-only workflow visibility adapters (`AOUI-C1`).
3. Enforce `viewer`, `release-manager`, and `owner` session RBAC, append-only structured audit logging, and server-side zero-leak redaction of secrets, personal identifiers, paths, hosts, ports, and stack traces (`AOUI-C1`).
4. Deliver **Portfolio & Run Ledger** with DORA metrics, named SPACE/cost formulas, host backpressure indicators, honest control posture badges (`Enforced`, `Shadow`, `Advisory`, `Roadmap`), domain workflow milestones, Gate A/B evidence drawer, and read-only breaker/learning-return views (`AOUI-C2`, `AOUI-C3`).
5. Deliver **Plan & Dependency Graph** with a keyboard-first Blocker Matrix, static server-rendered orthogonal SVG DAG, critical-path slack calculation, and missing-dependency / circular-dependency detection (`AOUI-C4`).

### Acceptance Scenarios
- Covered end-to-end by all `@phase0` and `@phase1` scenarios across `features/family_onboarding_routing.feature`, `features/access_control_and_masking.feature`, `features/portfolio_health.feature`, `features/run_ledger_and_evidence.feature`, and `features/plan_and_dependency_graph.feature` (18 executable scenarios total: 2 `@phase0` + 16 `@phase1`, including negative scenarios for unallowlisted family rejection, gate-bypass impossibility, viewer command denial, zero-leak fault masking, missing upstream dependency, and circular dependency cycles).

### COSMIC Size Table (Rolled-Up Phase 0 + Phase 1 Slice)

| Child Card | Scope Summary | Entry (`E`) | Exit (`X`) | Read (`R`) | Write (`W`) | Subtotal (CFP) |
|---|---|---:|---:|---:|---:|---:|
| `AOUI-C0` | Family onboarding & routing registration (orchestrator repository) | 3 | 5 | 4 | 2 | 14 |
| `AOUI-C1` | Foundation, session RBAC & zero-leak read boundary | 4 | 7 | 6 | 0 | 17 |
| `AOUI-C2` | Portfolio health, operational headroom & metric formulas | 3 | 4 | 8 | 0 | 15 |
| `AOUI-C3` | Run ledger, gate evidence drawer & read-only returns | 3 | 4 | 9 | 0 | 16 |
| `AOUI-C4` | Cross-family plan, dependency DAG & integrity triage | 3 | 4 | 7 | 0 | 14 |
| **Total** | **Epic Phase 0 + Phase 1 Delivery Slice** | **16** | **24** | **34** | **2** | **76 CFP** |

### Dependencies
- **External prerequisites (owner actions before build dispatch, outside chief scope):**
  1. The owner grants the repository automation application access to the private repository `agentive-orchestrator-ui` (today the application cannot read it).
  2. Locked `features/*.feature` specifications are committed separately to the default branch of `agentive-orchestrator-ui` by pull request before build cards start.
- Coordinates child cards `AOUI-C0` -> `AOUI-C1` -> (`AOUI-C2`, `AOUI-C4`) -> `AOUI-C3`.
- Platform Gate A loop-breaker fixes remain in existing platform cards outside `AOUI`; `AOUI` displays breaker and learning-return records read-only.

### Gates
- **TDD:** Red-first failing acceptance and unit tests committed before implementation on every child card; keep-or-revert test ratchet enforced.
- **Coverage:** `>= 85%` bundle-wide and `>= 85%` per module on every PR.
- **Test Integrity:** No test deleted, skipped, or weakened (`pending = 0`, zero stub step definitions); locked specs are never seeded or edited by build or onboarding cards.
- **Golden Principles v4.0:** Any open `BLOCKER` keeps Gate B red; zero-leak and anonymity scan clean; role-based model configuration only (no hard-coded model names).
- **Browser Journey Verification:** Headless browser journey suite passes through the real containerized URL (`BASE_URL`, externalized `AUTH_USER_FILE`, same-origin redirect check, post-restart disposability check) for all UI cards (`AOUI-C1`..`AOUI-C4`).
- **Delivery Protocol:** New branch and new pull request per card; agent proposes evidence only—**no merge** and no self-close.

---

## `AOUI-C0` — Onboarding: Register `AOUI` Family for Orchestrator Routing

- **Title:** Register `AOUI` Product Family in Orchestrator Family Registry, Dispatch Allowlist, and Code Intake Map
- **Use-case mapping:**
  - UseCaseId: `UC-AOUI-00`
  - FeatureSetId: `AOUI-FS-00`
  - FeatureId: `AOUI-F00`
  - Gherkin: `features/family_onboarding_routing.feature` (kept in `agentive-orchestrator-ui` (private) as the locked spec)
  - TemporalNamespace: current orchestrator namespace routing (dedicated family namespace follows the approved namespace-per-chief redesign when it lands)
  - WorkflowIdPattern: `orch-onboard-{family_code}-{card_key}`
  - Repository: orchestrator repository (private)

### Customer-Readable Summary
Connect the new `AOUI` product workspace to the delivery orchestrator so work cards in project `AOUI` are automatically validated, routed under the orchestrator's current namespace routing (with a dedicated family namespace following the approved namespace-per-chief redesign when it lands), assigned an isolated agent working area, and synchronized in sanitized customer-readable form to the public delivery board. Because the orchestrator intake family map is defined in code today, onboarding is a small code-and-config change with automated tests in the orchestrator repository, delivered by pull request through the normal Gate A and Gate B checks, while the onboarding feature file `features/family_onboarding_routing.feature` is kept in `agentive-orchestrator-ui` as the locked specification.

### Requirements
1. Add family entry `AOUI` to the orchestrator family registry and dispatch allowlist in the orchestrator repository using the orchestrator's current namespace routing (do not make a dedicated family namespace a precondition; a dedicated family namespace follows the approved namespace-per-chief redesign when it lands).
2. Update the orchestrator intake family map—which is defined in code today—together with routing configuration as a small code-and-config change with tests (delivered by PR through the normal gates), mapping work-tracker project `AOUI` intake events and `@UC-AOUI-*` / `@AOUI-F*` tags to the `AOUI` chief routing queue and configuring one-way sanitized synchronization to the public showcase board.
3. Configure an isolated chief agent working area and verify (read-only check after the owner's external prerequisite grant) that the repository automation application can read contents, create branches, open pull requests, and read check runs on private repository `agentive-orchestrator-ui` (with no direct push to protected `main` and no merge grant), and run end-to-end dry-run intake preflight on `AOUI-C1`.
4. Verify the specs are present on the default branch of `agentive-orchestrator-ui` (the locked `features/*.feature` specs, including `features/family_onboarding_routing.feature`, are committed separately by pull request before build cards start; `AOUI-C0` must not seed or edit the locked specs).

### Acceptance Scenarios
- **Registered `AOUI` family card passes dry-run intake and routing preflight** (`@UC-AOUI-00 @smoke`): With `AOUI` registered in the orchestrator family registry, allowlist, and in-code intake map under current namespace routing, owner-granted repository app access active, and locked specs verified present on the default branch of `agentive-orchestrator-ui`, ready card `AOUI-C1` routes under current namespace routing with `PREFLIGHT_READY` and queues sanitized public board sync.
- **Unallowlisted family card is rejected before dispatch** (`@UC-AOUI-00 @regression`): Card from unallowlisted `FAM-Z` halts immediately with `FAMILY_NOT_ALLOWLISTED` and `0` retries.

### COSMIC Size Table

| Functional Process | Trigger / Functional User | Entry (`E`) | Exit (`X`) | Read (`R`) | Write (`W`) | Subtotal (CFP) |
|---|---|---:|---:|---:|---:|---:|
| FP1: Register `AOUI` family registry & dispatch allowlist (current namespace) | Configuration loader | 1 | 1 | 1 | 1 | 4 |
| FP2: Map project `AOUI` in code intake map & queue sanitized board sync | Work-tracker card event | 1 | 2 | 1 | 1 | 5 |
| FP3: Verify default-branch specs, app access & dry-run card preflight | Dry-run preflight check | 1 | 2 | 2 | 0 | 5 |
| **Total** | **`AOUI-C0`** | **3** | **5** | **4** | **2** | **14 CFP** |

### Dependencies
- **External prerequisites (owner actions, not work the chief can do):**
  1. The owner must grant the repository automation application access to the new private repository `agentive-orchestrator-ui` (today the app cannot read it).
  2. Locked `features/*.feature` specifications (including `features/family_onboarding_routing.feature`) are committed separately by pull request to the default branch of `agentive-orchestrator-ui` before build cards start.
- **Card dependencies:** None (prerequisite root card blocking `AOUI-C1`..`AOUI-C4`).

### Gates
- **TDD:** Red-first failing unit and dry-run acceptance tests for the in-code intake family map, allowlist routing, and default-branch spec verification committed before the code-and-config change in the orchestrator repository.
- **Coverage:** `>= 85%` bundle-wide and `>= 85%` per module.
- **Test Integrity:** No test deleted, skipped, or weakened; `AOUI-C0` must not seed or edit locked specs.
- **Golden Principles v4.0:** Open `BLOCKER` keeps Gate B red; zero-leak and anonymity scan clean (no personal names, hosts, ports, or filesystem paths); no hard-coded model names.
- **Journey Verification:** Automated dry-run intake-to-preflight integration check passes without mutating active families (non-UI onboarding card delivered in the orchestrator repository).
- **Delivery Protocol:** New branch and new PR in the orchestrator repository through the normal Gate A and Gate B gates; **no merge**.

---

## `AOUI-C1` — Foundation: Web Skeleton, Read-Only Adapters, Session RBAC, and Zero-Leak Masking

- **Title:** Build Stateless Web Skeleton, `aoui_ro` Read-Adapter Boundary, Session RBAC, and Zero-Leak Masking
- **Use-case mapping:**
  - UseCaseId: `UC-AOUI-01`
  - FeatureSetId: `AOUI-FS-01`
  - FeatureId: `AOUI-F01`
  - Gherkin: `features/access_control_and_masking.feature`
  - TemporalNamespace: current orchestrator namespace routing (dedicated family namespace follows the approved namespace-per-chief redesign when it lands)
  - WorkflowIdPattern: `aoui-card-{card_key}`
  - Repository: agentive-orchestrator-ui (private)

### Customer-Readable Summary
Establish the secure, lightweight application foundation for the Agentive Orchestrator UI. Users sign in through local credentials or single sign-on under explicit roles (`viewer`, `release-manager`, `owner`), every screen reads strictly through a read-only data boundary with zero database writes, every restricted or bypass attempt is denied and audited, and technical failure logs are automatically scrubbed of credentials and private infrastructure details before reaching the browser.

### Requirements
1. Create the stateless Python ASGI server-rendered HTML shell (WCAG 2.2 AA light/dark stylesheet, 4/8 px clean layout, vendored `<= 15 KB` hypermedia partial helper, `< 80 MiB` container RSS, twelve-factor env config, local-first CI pipeline).
2. Configure the `SELECT`-only relational database connection role (`aoui_ro`, statement timeout `<= 2s`, zero write privileges) and base Anti-Corruption Layer read-adapter interfaces for work tracker, code hosting, workflow visibility, and release event store (`Write = 0`).
3. Reuse and adapt local login + optional OIDC authentication from the existing orchestrator panel, binding sessions to `viewer`, `release-manager`, or `owner` (no agent UI approval role; no `auditor` role proliferation in Phase 1).
4. Enforce read-only Phase-1 request guards (rejecting any mutation or gate-override request with `ACCESS_DENIED` or `GATE_BYPASS_FORBIDDEN`), emit structured append-only audit events to stdout, and pass all outbound DTOs/errors through a deterministic zero-leak redaction filter stripping secrets, personal names, paths, hosts, ports, and stack traces into sanitized fault codes + correlation IDs.

### Acceptance Scenarios
- **Unauthenticated visitor is redirected to same-origin sign-in** (`@UC-AOUI-01 @ui @smoke`).
- **Signed-in viewer accesses read-only workspaces with zero mutation controls** (`@UC-AOUI-01 @ui @smoke`).
- **Viewer is denied restricted actions and the denial is audited** (`@UC-AOUI-01 @ui @regression`).
- **Failure credentials, personal names, paths, hosts, ports, and stack traces are masked** (`@UC-AOUI-01 @ui @smoke`).
- **Gate bypass is impossible for any role including owner** (`@UC-AOUI-01 @ui @regression`).

### COSMIC Size Table

| Functional Process | Trigger / Functional User | Entry (`E`) | Exit (`X`) | Read (`R`) | Write (`W`) | Subtotal (CFP) |
|---|---|---:|---:|---:|---:|---:|
| FP1: Authenticate session (local or OIDC) & bind role | Browser user | 1 | 2 | 2 | 0 | 5 |
| FP2: Evaluate RBAC & read-only/no-bypass request guard | Browser user | 1 | 2 | 1 | 0 | 4 |
| FP3: Redact & mask adapter faults with correlation ID | Browser user / error boundary | 1 | 2 | 2 | 0 | 5 |
| FP4: Report container readiness & read-only adapter health | Health check client | 1 | 1 | 1 | 0 | 3 |
| **Total** | **`AOUI-C1`** | **4** | **7** | **6** | **0** | **17 CFP** |

### Dependencies
- Blocked by `AOUI-C0` (and external prerequisites: owner-granted repository automation app access and locked `features/*.feature` specs committed by separate PR on the default branch of `agentive-orchestrator-ui`).

### Gates
- **TDD:** Red-first failing unit tests (redaction filter, RBAC matrix, read-only SQL guard) and failing browser acceptance scenarios committed before implementation.
- **Coverage:** `>= 85%` bundle-wide and `>= 85%` per module.
- **Test Integrity:** No test deleted, skipped, or weakened (`pending = 0`).
- **Golden Principles v4.0:** Open `BLOCKER` keeps Gate B red; zero-leak and anonymity scan clean; Per-PR I/O budget `<= 25 MiB`.
- **Browser Journey Verification:** Single-worker headless browser journey test against live containerized `BASE_URL` using `AUTH_USER_FILE`, verifying real login, same-origin redirect, masked error rendering, role denial, and container restart disposability.
- **Delivery Protocol:** New branch and new PR; **no merge**.

---

## `AOUI-C2` — Workspace W1 (Part A): Portfolio Health, Operational Headroom, and Metric Formulas

- **Title:** Implement Read-Only Portfolio Health Matrix, DORA/SPACE/Cost Formulas, Backpressure Bar, and Posture Badges
- **Use-case mapping:**
  - UseCaseId: `UC-AOUI-02`
  - FeatureSetId: `AOUI-FS-02`
  - FeatureId: `AOUI-F02`
  - Gherkin: `features/portfolio_health.feature`
  - TemporalNamespace: current orchestrator namespace routing (dedicated family namespace follows the approved namespace-per-chief redesign when it lands)
  - WorkflowIdPattern: `aoui-card-{card_key}`
  - Repository: agentive-orchestrator-ui (private)

### Customer-Readable Summary
Give leadership and delivery operators a single, honest overview of every product family's delivery health. Instead of decorative charts or gamified agent rankings, the Portfolio table presents passing and blocked gate counts, standard DORA delivery metrics, transparent efficiency and cost formulas with named inputs, live host memory/disk/WIP backpressure warnings, and clear badges distinguishing enforced controls from shadow, advisory, or roadmap items.

### Requirements
1. Implement read-adapter projections aggregating per-family card counts, Gate A/B pass and blocked totals, open `BLOCKER` counts, and the four DORA metrics (deployment frequency, lead time for changes, change failure rate, recovery time).
2. Render transparent SPACE shippable-yield (`merged shippable cards / assigned cards`) and model-routing cost formulas with all inputs explicitly named; exclude all gamified leaderboards and rank badges.
3. Render the Top Operational Bar showing host RAM, free disk percentage, and family WIP utilization against configured backpressure thresholds (`ADVISORY: BACKPRESSURE ACTIVE` on threshold breach), refreshed via HTTP `ETag` (`304`) and a single multiplexed SSE channel.
4. Display control-posture badges (`ENFORCED`, `SHADOW`, `ADVISORY`, `ROADMAP`) per family control from versioned configuration metadata.

### Acceptance Scenarios
- **Family portfolio displays gate summary, DORA metrics, and named cost and efficiency formulas** (`@UC-AOUI-02 @ui @smoke`).
- **Host resource or WIP threshold breach raises an advisory backpressure warning** (`@UC-AOUI-02 @ui @regression`).
- **Control posture badges distinguish enforced, shadow, advisory, and roadmap controls honestly** (`@UC-AOUI-02 @ui @regression`).

### COSMIC Size Table

| Functional Process | Trigger / Functional User | Entry (`E`) | Exit (`X`) | Read (`R`) | Write (`W`) | Subtotal (CFP) |
|---|---|---:|---:|---:|---:|---:|
| FP1: Project & render family gate & blocker summary matrix | Browser user | 1 | 1 | 3 | 0 | 5 |
| FP2: Compute & render DORA, SPACE yield & named cost formulas | Browser user | 1 | 2 | 3 | 0 | 6 |
| FP3: Stream host headroom, WIP backpressure & control posture | Browser user / SSE | 1 | 1 | 2 | 0 | 4 |
| **Total** | **`AOUI-C2`** | **3** | **4** | **8** | **0** | **15 CFP** |

### Dependencies
- Blocked by `AOUI-C1`.

### Gates
- **TDD:** Red-first failing unit and browser acceptance tests before production code; test ratchet enforced.
- **Coverage:** `>= 85%` bundle-wide and `>= 85%` per module.
- **Test Integrity:** No test deleted, skipped, or weakened (`pending = 0`).
- **Golden Principles v4.0:** Open `BLOCKER` keeps Gate B red; zero-leak and anonymity scan clean; p95 server render `<= 150 ms` on reference fixture.
- **Browser Journey Verification:** Headless browser journey test through real `BASE_URL` and real login verifying family matrix numbers, visible formula inputs, backpressure banner, posture badges, and post-restart recovery.
- **Delivery Protocol:** New branch and new PR; **no merge**.

---

## `AOUI-C3` — Workspace W1 (Part B): Run Ledger, Gate Evidence Drawer, and Read-Only Learning Returns

- **Title:** Implement Domain Run Milestone Ledger, Gate A/B Evidence & Lineage Drawer, and Read-Only Breaker/Learning Returns
- **Use-case mapping:**
  - UseCaseId: `UC-AOUI-02`
  - FeatureSetId: `AOUI-FS-02`
  - FeatureId: `AOUI-F03`
  - Gherkin: `features/run_ledger_and_evidence.feature`
  - TemporalNamespace: current orchestrator namespace routing (dedicated family namespace follows the approved namespace-per-chief redesign when it lands)
  - WorkflowIdPattern: `aoui-card-{card_key}`
  - Repository: agentive-orchestrator-ui (private)

### Customer-Readable Summary
Translate low-level workflow engine executions into clear business milestones (`Card -> Chief Role -> Gate A -> TDD Ratchet -> Gate B -> Pull Request`) and provide a one-click Evidence & Lineage Drawer that proves every merge requirement—from Product Charter and Gherkin specification to `>= 85%` test coverage, zero skipped tests, and open-blocker locks—while surfacing tripped Gate A breakers and learning returns read-only.

### Requirements
1. Implement the Workflow Engine Visibility Read Adapter translating orchestrator and child-workflow histories into canonical domain milestones without exposing raw internal stack traces.
2. Build the persistent slide-over **Evidence & Lineage Drawer** linking `Charter -> Spec (@UC-AOUI-*) -> Card -> Workflow Run -> Gate A/B Proofs -> Pull Request -> Release Hash`.
3. Enforce visual and domain evaluation of Golden Principles v4.0 and Gate B rules in the projection: a card displays `Gate B: PASS` (`ELIGIBLE`) only when CI is green, bundle and minimum module coverage are both `>= 85%`, skipped/deleted/weakened tests equal `0`, zero-leak scan is clean, and open `BLOCKER` count equals `0`.
4. Surface platform Gate A breaker states (`HALTED`, remaining retries) and recorded Red / Learning Returns (translated failure code and target lifecycle stage: `Intention / Spec`, `Routing`, or `Harness`) strictly in read-only mode.

### Acceptance Scenarios
- **Eligible card displays domain milestones, full lineage, and green Gate B proof** (`@UC-AOUI-02 @ui @smoke`).
- **Open blocker keeps Gate B red and ineligible despite passing test coverage** (`@UC-AOUI-02 @ui @regression`).
- **Skipped or weakened scenario fails Gate B** (`@UC-AOUI-02 @ui @regression`).
- **Tripped Gate A breaker and learning return appear read-only with translated cause** (`@UC-AOUI-02 @ui @regression`).

### COSMIC Size Table

| Functional Process | Trigger / Functional User | Entry (`E`) | Exit (`X`) | Read (`R`) | Write (`W`) | Subtotal (CFP) |
|---|---|---:|---:|---:|---:|---:|
| FP1: Project workflow visibility history into domain milestones | Browser user | 1 | 1 | 3 | 0 | 5 |
| FP2: Assemble lineage chain & Gate A/B proof ledger drawer | Browser user | 1 | 2 | 4 | 0 | 7 |
| FP3: Project read-only Gate A breaker & learning-return table | Browser user | 1 | 1 | 2 | 0 | 4 |
| **Total** | **`AOUI-C3`** | **3** | **4** | **9** | **0** | **16 CFP** |

### Dependencies
- Blocked by `AOUI-C1` and `AOUI-C2`.

### Gates
- **TDD:** Red-first failing unit and browser acceptance tests for milestone projection, open-blocker lock, skipped-test gate failure, and breaker/return display.
- **Coverage:** `>= 85%` bundle-wide and `>= 85%` per module.
- **Test Integrity:** No test deleted, skipped, or weakened (`pending = 0`).
- **Golden Principles v4.0:** Open `BLOCKER` keeps Gate B red; zero-leak and anonymity scan clean.
- **Browser Journey Verification:** Headless browser journey test through real `BASE_URL` and real login opening a family run row, inspecting the Evidence Drawer in `<= 3` clicks, verifying red blocker lock and read-only learning-return view, plus post-restart check.
- **Delivery Protocol:** New branch and new PR; **no merge**.

---

## `AOUI-C4` — Workspace W2: Cross-Family Plan, Dependency Graph, and Critical-Path Triage

- **Title:** Implement Cross-Family Blocker Matrix, Server-Rendered SVG Dependency DAG, and Missing/Cycle Fault Triage
- **Use-case mapping:**
  - UseCaseId: `UC-AOUI-03`
  - FeatureSetId: `AOUI-FS-03`
  - FeatureId: `AOUI-F04`
  - Gherkin: `features/plan_and_dependency_graph.feature`
  - TemporalNamespace: current orchestrator namespace routing (dedicated family namespace follows the approved namespace-per-chief redesign when it lands)
  - WorkflowIdPattern: `aoui-card-{card_key}`
  - Repository: agentive-orchestrator-ui (private)

### Customer-Readable Summary
Make cross-family delivery dependencies and blockers immediately visible without querying databases. Operators can inspect all blocking relationships, linked pull-request gate states, and critical-path slack in a fast keyboard-navigable Blocker Matrix or toggle to a clean topological dependency graph, with automatic alerts for missing upstream cards and circular dependency loops.

### Requirements
1. Implement the Work-Tracker & Code-Hosting Plan Read Adapter joining family cards, `blocks`/`subtask`/`related` relations, complexity bands, family WIP caps, and linked pull-request Gate A/B states across product families.
2. Compute topological order and critical-path slack (`0d` on active blocking chains), isolating directed cycles via Tarjan/Kahn cycle detection (`DEPENDENCY_CYCLE`) and flagging dangling card references (`MISSING_DEPENDENCY` with `Gate A: HALTED`) so bad graph data never crashes rendering.
3. Render **W2 Plan & Dependency Graph** with the accessible **Blocker Matrix** as default view and a keyboard-accessible toggle to a server-computed orthogonal inline SVG DAG (`<= 6 KB` pan/zoom enhancement, 1-hop and critical-path focus filters, zero heavy client canvas libraries).

### Acceptance Scenarios
- **Upstream red pull request marks downstream cross-family card blocked on the critical path** (`@UC-AOUI-03 @ui @smoke`).
- **Missing upstream dependency flags an integrity error and shows Gate A halted** (`@UC-AOUI-03 @ui @regression`).
- **Circular dependency across cards is detected and isolated from critical-path calculation** (`@UC-AOUI-03 @ui @regression`).
- **Keyboard toggle between blocker matrix and orthogonal DAG preserves selection and state** (`@UC-AOUI-03 @ui @regression`).

### COSMIC Size Table

| Functional Process | Trigger / Functional User | Entry (`E`) | Exit (`X`) | Read (`R`) | Write (`W`) | Subtotal (CFP) |
|---|---|---:|---:|---:|---:|---:|
| FP1: Project cross-family Blocker Matrix & critical-path slack | Browser user | 1 | 1 | 3 | 0 | 5 |
| FP2: Compute & render orthogonal inline SVG dependency DAG | Browser user | 1 | 1 | 2 | 0 | 4 |
| FP3: Detect & isolate missing dependencies and directed cycles | Plan load / integrity check | 1 | 2 | 2 | 0 | 5 |
| **Total** | **`AOUI-C4`** | **3** | **4** | **7** | **0** | **14 CFP** |

### Dependencies
- Blocked by `AOUI-C1` (can execute in parallel with `AOUI-C2`).

### Gates
- **TDD:** Red-first failing graph-algorithm unit tests (critical path, missing node, multi-family cycle) and failing browser acceptance tests before implementation.
- **Coverage:** `>= 85%` bundle-wide and `>= 85%` per module.
- **Test Integrity:** No test deleted, skipped, or weakened (`pending = 0`).
- **Golden Principles v4.0:** Open `BLOCKER` keeps Gate B red; zero-leak and anonymity scan clean; WCAG 2.2 AA contrast and keyboard parity verified between Blocker Matrix and SVG DAG.
- **Browser Journey Verification:** Headless browser journey test through real `BASE_URL` and real login verifying cross-family red-PR lock, missing-dependency badge, cycle isolation, keyboard toggle to SVG DAG, and container restart disposability.
- **Delivery Protocol:** New branch and new PR; **no merge**.
