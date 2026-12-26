# Agentive Orchestrator UI: UX Architecture (DRAFT)

## Design Language
Minimal enterprise UI: dense tables, text badges (`PASS`, `BLOCKED`, `SHADOW`, `FAILED`), keyboard nav; no emoji, leaderboards, or ornamental charts/graphs. Stateless layer (~9 GiB RAM, ~8 GiB free disk) over existing stores; writes via orchestrator APIs only. Brand-, vendor-, and model-agnostic and anonymous ("owner" and role tiers only; no names, paths, hosts, ports, or locations).

## 1. Lifecycle Traceability Table (Before Screen Design)

| Stage | Requirement | Source (Owner A: H/P1-4; B: 1-3) | Screen / Feature |
|---|---|---|---|
| Intention / Spec | PRE-SEAT charter, bounded contexts, auth/RBAC, scale/I/O budgets, locked Gherkin; reject unclear specs pre-code. | Owner A-H, P1; SDD; BDD/Gherkin (North; Adzic); DDD (Evans) | **Studio**: PRE-SEAT + Gherkin, Gate A lint |
| Plan | Pre-dispatch complexity, WIP/backpressure, blocker chains/critical path, cost formulas, public preview. | Owner P2, B1; DDD (Evans) | **Plan**: Blocker Matrix, DAG, WIP/cost bar |
| Build by Agents | External durable state, domain steps over raw events, agent RBAC, failing-test-first graders, ratchet, proposals only. | Owner P2-3, B3; TDD | **Portfolio**: Family grid + child timeline |
| Verify (Gates/Tests) | PR Gate A/B: red-green BDD/browser tests, >=85% coverage, no deleted/skipped/weakened tests, N-1 diff, I/O budget, CVE/zero-leak, BLOCKER lock, human RACI sign-off. | Owner A-H, P4, B2-3; RACI; BDD/TDD | **Evidence Drawer**: Gate ledger, proofs, sign-off |
| Release | Hash-chained packages, cross-package checks, adoptions, human-gated rollout (staging/pilot/1-10-100%), mandatory rollback. | Owner P4, B2; Staged delivery & feature flags | **Releases**: Pipeline, adoptions, rollback lock |
| Operate | Host RAM/disk gate, DORA, nightly p95 (>10% fail) drift, read-only agent prod, honest control labels (enforced/shadow/advisory/roadmap). | Owner P2, P4, B1-3; DORA | **Portfolio** (bar): Host health, DORA, Posture |
| Learn (Feedback Loop) | Failed gates -> Red Returns; systemic defects (missing-card loops) -> Learning Returns to Spec/Routing/Harness; yield. | Owner A-H, P2, P4; CMMI L4; SPACE (Forsgren et al., 2021); Lean UX (Gothelf) | **Portfolio** (Learning): Taxonomy, breaker, PR |

**Screens**: Drops leaderboards, chat intake, and raw logs; merges Dashboard + Explorer into **Portfolio** + **Evidence Drawer** (**Portfolio**, **Plan**, **Releases**, **Studio**).

## 2. Users, Roles, RACI & Jobs to Be Done
- **Owner** (*Accountable, all RACI*): Set charters, check delivery/cost/host bounds, sign policy PRs, exceptions, and promotions.
- **Engineering Lead**: Govern WIP, routing cost, and backpressure; reset breakers; turn Learning Returns into fix PRs.
- **Chief Agents** (*Proposals; API/read-only*): Read specs, write failing tests first, propose code/evidence, read prod; never edit graders/gates or close cards.
- **Release Manager**: Build packages, check cross-package/N-1 diffs, log adoptions, verify rollbacks, run human-gated promotions.
- **Auditor**: Trace charter -> spec -> card -> run -> Gate A/B -> signed approval -> SHA -> hash-chained release; audit zero-leak and posture.
- **Customer (public board)**: Read one-way synced, anonymous business milestones and release notes; zero error/host data.

## 3. Core Journeys & Browser Journey Gate
1. **Why is this card blocked**: Click blocked card -> **Plan** shows card/PR/BLOCKER locks or backpressure -> **Evidence Drawer** gives cause ("Gate A breaker: missing card") and action.
2. **Approve/understand merge**: Open Gate B PR -> **Evidence Drawer** shows Verify proofs, ratchet, N-1 diff, adoption, and BLOCKER lock -> human approves or returns.
3. **Edit workflow without code -> PR**: Edit template/routing or Gherkin in **Studio** -> pass schema, PRE-SEAT, I/O, and anonymity lint -> check diff/dry-run -> API opens Gate A/B PR.
4. **Plan a release**: Group Gate-B PRs in **Releases** -> verify cross-package checks, adoptions, notes, and rollback (blocked without rollback or on open BLOCKER) -> human-gated staging -> pilot -> 1/10/100%.
5. **Trace a failure**: Open failed run in **Portfolio** -> view Card -> Chief -> Gate -> PR -> inspect trace/screenshot in **Evidence Drawer** -> file Red or Learning Return (Spec/Routing/Harness) PR.

**UI Journey Gate**: Each P0 journey has a RED-first headless browser test on the live URL (env base URL, external credentials, real login, same-origin redirects, role/text locators, visible outcomes, zero auth/console errors, failure trace, restart check).

## 4. Lean Interaction Model
- **Drill-Down**: Family row expands to child-workflow phases (raw JSON in audit toggle); gate/PR click opens **Evidence Drawer**.
- **Graph**: Keyboard **Blocker Matrix** default; toggles to static orthogonal DAG (1-hop/critical-path filter, card/PR/BLOCKER badges).
- **Studio**: Split template/Gherkin editor with Gate A, RBAC, zero-leak, and anonymity lint, diff, and public preview; submit opens a PR only.
- **Safe Commands**: No engine/DB writes; API actions require **Dry-Run Preview** (blast radius, preconditions, rollback), rule fallback on bad model output, and confirmation.
- **Notifications**: Exception-only queue: Gate B sign-off, BLOCKER halt, tripped breaker, automatic SLO rollback, or host backpressure.

## 5. Phase 1 Lean UX Hypotheses & Outcome Measures
Benchmark triage time and retry waste first; run weekly 3-12-1 cross-functional tests on live read-only data (Gothelf).
- **H1**: We believe read-only **Plan** for owner/Engineering Lead cuts triage; proven when median root-cause diagnosis is <=60s with zero CLI/DB queries.
- **H2**: We believe **Evidence Drawer** for owner/release manager stops blind reviews; proven when 100% of sampled reviews verify Gate B proof in <=3 clicks with zero escapes.
- **H3**: We believe **Learning** with a Concierge "Propose Fix PR" button cuts missing-card Gate A retries >=90% and proves edit demand before Phase 3 DSL build.

## 6. Disagreements with EL Outline & Additions
- **Deferring Feedback Loop**: Passive Phase 1 views leave raw errors and missing-card loops intact. *Change*: Ship failure translation, breaker state, and Learning Returns in Phase 1.
- **General No-Code Programming**: Arbitrary YAML control-flow creates untestable "YAML code" and bloats a 9 GiB host unvalidated. *Change*: Prove demand via Concierge PRs; limit Phase 3 **Studio** to templates, routing/gate policies, and PRE-SEAT/Gherkin specs while code runs steps.
- **Five Screens & Canvas Graph**: Separate Dashboard/Explorer views add switches; canvas graphs waste RAM. *Change*: Merge into **Portfolio** + drawer, drop leaderboards/chat, and lead with a Blocker Matrix + DAG.
- **Additions**: Block name/host/path leaks pre-sync, badge controls Enforced/Shadow/Advisory/Roadmap (dry-run -> pilot family shadow -> live), and gate AOUI with RED-green browser tests.
