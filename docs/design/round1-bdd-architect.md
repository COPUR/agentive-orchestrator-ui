# Agentive Orchestrator UI: BDD Design (R1)

## Lifecycle Traceability

| Stage | Requirement | Literature | Screen / Feature |
|---|---|---|---|
| Intention / spec | Charter (SLA, I/O, RBAC) & Gherkin first; missing card fails Gate A (0 retries). | Owner Holistic, P1; SDD; DDD (Evans); *Specification by Example* (Adzic); Lean UX (Gothelf) | Studio (`AOUI-F07`), Ledger (`F02`) |
| Plan | `blocks`/`subtask`/`related` DAG; critical path, WIP, cost formula. | Owner P1-2, Series B1; SPACE (Forsgren 2021) | Plan Graph (`AOUI-F03`) |
| Build by agents | Card, chief, red-first test, ratchet, PR per agent ID; proposals only, 0 self-close. | Owner P2-3, Series B2; TDD; RACI | Ledger (`F02`), Access (`F04`) |
| Verify (gates/tests) | PR gates: `pending=0`, 0 skipped/deleted, >=85% cov, N-1/N diff, I/O & p95, CVE/zero-leak, `BLOCKER` lock. | Owner Holistic, P4, Series B3; BDD; TDD | Ledger (`F01-02`), Release (`F05`) |
| Release | Staged flags (1/10/100%) via hash-chained store; owner sign-off, adoption, rollback, DORA. | Owner P4, Series B2; DORA; Progressive flags; RACI | Release Desk (`F05-06`) |
| Operate | RAM/disk backpressure, read-only agent prod, masking, audited APIs, staged trust. | Owner P2 & P4, Series B2-3; DORA recovery | Ledger (`F01`), Audit (`F04`, `F06`) |
| Learn (feedback) | Red gates, retries, shadow diffs -> learning returns (spec/routing/harness) & efficiency. | Owner Holistic, P2 & P4, Series B1-2; CMMI L4; SPACE | Ledger (`F02`), Comparator (`F08`) |

**Lean Workspaces:** Four survive: **Portfolio & Run Ledger** (dashboard, runs, learning returns), **Plan & Dependency Graph**, **Release & Governance Desk**, **Spec & Workflow Studio**; leaderboards, "boss cards", charts, and chat are cut.

## 1. Use-Case Map

**Phase 1**
- `UC-AOUI-01 | AOUI-FS-01 | AOUI-F01`: Family gates, coverage, blockers, headroom, DORA, efficiency.
- `UC-AOUI-01 | AOUI-FS-01 | AOUI-F02`: Run steps: card, chief, scenario, gate evidence, learning return.
- `UC-AOUI-02 | AOUI-FS-02 | AOUI-F03`: Card/PR DAG, critical path, blockers, cost formula.
- `UC-AOUI-03 | AOUI-FS-03 | AOUI-F04`: `viewer`/`release-manager`/`owner` RBAC & zero-leak masking.
**Phase 2**
- `UC-AOUI-04 | AOUI-FS-04 | AOUI-F05`: Hash-chained releases, N-1/N diff, scale/I/O, adoption.
- `UC-AOUI-05 | AOUI-FS-04 | AOUI-F06`: Owner-signed flags, rollback gate, audited commands.
**Phase 3**
- `UC-AOUI-06 | AOUI-FS-05 | AOUI-F07`: Charter, Gherkin, and routing studio opening Gate A/B PRs.
**Phase 4**
- `UC-AOUI-07 | AOUI-FS-06 | AOUI-F08`: Shadow comparator gating owner pilot sign-off.

## 2. Example Mapping Highlights

- **Gate bypass impossible**: *Rule*: No UI/API/role (`owner` included) promotes on red Gate A/B, skipped/deleted test, <85% cov, or open `BLOCKER`. *Ex*: `CARD-140` (90%/87%, 0 blockers)=`ELIGIBLE`; `CARD-142` (`CARD-118` open)=`RED`. *Q*: Rollback sole hotfix path?
- **Studio edit becomes PR**: *Rule*: Saves never mutate runs/main; edits open a Gate A/B PR. *Ex*: WIP edit -> `PR-312` (`AWAITING_GATE_A`); deleting `@regression` -> `TEST_DELETION_FORBIDDEN`. *Q*: Block PR on lint error, or red draft?
- **Dependency graph correctness**: *Rule*: `blocks`/`subtask`/PR links form a DAG; cycles/missing cards fail Gate A (0 retries). *Ex*: Red `PR-210` (`CARD-210` blocks `CARD-215`) locks `CARD-215` (`0d` slack); missing `CARD-999` halts. *Q*: `related` advisory only?
- **Masking**: *Rule*: Server strips secrets, names, paths, hosts, ports, traces. *Ex*: URI fault -> `STORE_UNAVAILABLE`, `CORR-88`, `[REDACTED]`. *Q*: Raw traces off HTTP for `owner`?
- **RBAC**: *Rule*: Sessions bind to `viewer`, `release-manager`, or `owner` (agents: 0 UI approval). *Ex*: `viewer` reads, `ACCESS_DENIED` on commands; `owner` signs. *Q*: Public board sanitized view only?

## 3. Draft Gherkin for Phase 1

```gherkin
# features/portfolio_run_ledger.feature
@UC-AOUI-01 @AOUI-FS-01 @AOUI-F01 @AOUI-F02
Feature: Portfolio ledger and run inspection
  @ui @smoke
  Scenario: Eligible card shows green Gate B
    Given "Payments" card "CARD-140" ("PR-140") has 90%/87% coverage, 24 passed, 0 skipped, 0 blockers
    When a viewer opens "Payments" in the ledger
    Then "CARD-140" shows steps to "Gate B: GREEN" as "ELIGIBLE"
  @ui @regression
  Scenario: Open blocker keeps Gate B red
    Given "Payments" card "CARD-142" has 90% coverage and open blocker "CARD-118"
    When a viewer opens "Payments" in the ledger
    Then "CARD-142" shows "Gate B: RED" for "Open blocker CARD-118"

# features/plan_dependency_graph.feature
@UC-AOUI-02 @AOUI-FS-02 @AOUI-F03
Feature: Cross-family dependency plan
  @ui @smoke
  Scenario: Red upstream PR blocks downstream critical path
    Given "CARD-210" ("PR-210" red) in "Payments" blocks "CARD-215" in "Lending"
    When a viewer opens the "Lending" plan
    Then "CARD-215" shows "Blocked by CARD-210" with 0d slack

# features/rbac_and_masking.feature
@UC-AOUI-03 @AOUI-FS-03 @AOUI-F04
Feature: Access control and zero-leak masking
  @ui @smoke
  Scenario: Failure secrets and traces are masked
    Given run "RUN-404" failed with a secret and stack trace
    When the owner views "RUN-404" failure details
    Then "STORE_UNAVAILABLE" and "CORR-88" show with 0 secrets, paths, hosts, or ports
  @api @regression
  Scenario: Viewer is denied commands
    Given a "viewer" session
    When the viewer requests lane pause on "Payments"
    Then the command fails with "ACCESS_DENIED" and is audited
```

## 4. UI Journey Verification & Spec Truth

- **Source of Truth:** `features/` owns specs; cards hold `@UC-AOUI-*`/`@AOUI-F*` tags only. `features/` and gates are a locked grader (edits need a Gate-A PR). CI runs lint, tag check, dry-run (`pending=0`), and stub-grep (`TODO`, `NotImplemented`, `pending`, constant-true).
- **Browser Journeys:** `.feature` specs bind to <=10-line steps and page/API helpers on the local stack. `@ui @smoke` runs a headless browser at an env base URL with secret-file credentials, hits root, checks same-origin redirect, polls role/text (0 sleeps), runs 1 worker (9 GiB RAM / 8 GiB disk), saves RED/GREEN traces, re-tests post-restart, and uses dry-run adapters (0 writes).

## 5. Disagreements & Additions

1. **No general YAML/JSON interpreter:** Untyped interpreters lose replay determinism and testability. Keep mechanics, sagas, and forbidden rules (0 gate bypass, 0 self-approval) in typed, tested templates; limit schema to routing, tiers, and thresholds.
2. **No direct cross-DB reads:** Engine/tracker table queries couple contexts and risk leaks. Read via a thin projection adapter over views and the release event store (0 new DBs) behind server redaction.
3. **Screens & Phase 1:** Merge Dashboard and Workflow Explorer into **Portfolio & Run Ledger** (4 screens), drop leaderboard/chat, and ship RBAC, masking, and 0-retry Gate A checks in Phase 1.
4. **Additions:** Learning-return & efficiency triage; PRE-SEAT I/O, N-1/N diff, & rollback evidence; Phase 4 shadow comparator.
