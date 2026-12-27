# Per-Repo GitHub Issues Intake & Runtime Configuration Design Note

## 1. Source Adapter & Exclusivity
- Each repository has exactly one runtime intake `source` (`kaneo` | `github`) in PostgreSQL `chief_intake_cfg`; `COPUR/SmartDock` (public fork, GitHub Issues enabled) is the first `github` repo while all other repos stay `kaneo`.
- GitHub Issues in the target repository is the primary and sole `github` intake and write-back source; GitHub Projects boards are optional / out of scope for intake and write-back. Pull requests are never work items.
- `GitHubSource` (`SourcePort`) and `GitHubSink` (`SinkPort`) register in `orchestrator.intake.ports` (distinct from PLT-208, which applies only to `kaneo` repos). Missing `ready_label` or status label mapping claims nothing (fail closed).
- Card key: title prefix `SMD-n:` (or `<PREFIX>-n:`) when present, else `GH-<issue_number>`. `## Use-case mapping` lives in the issue body.

## 2. Trust Policy on Public Repositories
- One label `ready-for-agent` is both ready trigger and trust signal (no separate trust label, no epic labels).
- An open issue carrying `ready-for-agent` qualifies **only** if the **latest** application of `ready-for-agent` in the issue's label events was made by `owner` or an allowlisted human account—bots and the orchestrator GitHub App never count (`refused_untrusted_label_actor`).
- If the issue author is not `owner` or allowlisted, neither title nor body may have been edited after that latest qualifying labelling (`refused_edited_after_ready_label`).
- Issue title and body are parsed strictly as inert data; issue comments are never read; every refusal is persisted in PostgreSQL with issue reference, actor, reason code, and UTC timestamp.

## 3. Idempotent Claim, Blockers & Pipeline Hand-off
- PostgreSQL `claim_ledger` is the sole claim authority: unique `(repo_slug, source_item_id)`, frozen `content_sha256` snapshot, and deterministic Temporal workflow ID (`gh-intake-{repo_slug}-{item_id}-{hash12}`) in `agentops`. Duplicate polls or restarts never enqueue twice.
- `Blocked by` references (`#n` or card key) hold the issue (`refused_unmerged_blocker`) until every blocker is closed by a verified merged pull request.
- Claimed issues reuse the standard pipeline without Kaneo: issue-body `## Use-case mapping` gate -> provider-agnostic role-based order draft -> distinct-role Gate A verification (`gate_a_role != drafter_role`, zero self-approval) -> SHA-256 order-bound approval check -> `ChiefWorkflow.enqueue` on the configured chief queue.

## 4. Write-Back & Zero-Kaneo Isolation
- `GitHubSink` updates issue labels via `app_credential_ref`: claim replaces `ready-for-agent` with `agent-claimed`; active execution sets `agent-in-progress`; blocked state sets `agent-blocked`—keeping **exactly one** agent status label at a time.
- A single hidden-marker comment on the issue holds the masked PR link and is updated in place (never duplicated). The issue is closed as `completed` and all agent labels are removed **only** after verified PR merge (`merge_sha`).
- For `source=github` repos, a hard guard (`ZeroKaneoGuardError`) blocks every Kaneo read/write across intake, `vm_dispatch`, workflows, and Gate B. A no-conversion guard for SmartDock drafts is already active on the board sync job, and SmartDock is removed from Kaneo-to-GitHub board sync at cutover.

## 5. Runtime Config Store & HTTP API Contract
- PostgreSQL schema `chief_intake_cfg` stores versioned `repo_intake_configs` (`source`, `app_credential_ref`, `ready_label`, `status_labels`, `allowlist`, `chief`/`queue`, role profiles, `gates`, `enabled`), append-only hash-chained `repo_intake_audit` (DB trigger blocking `UPDATE`/`DELETE`), `claim_ledger`, and refusals.
- YAML seeds empty tables at most once; every intake pass reads PostgreSQL live without restart. Unreachable, invalid, or chain-broken store fails closed (claims nothing).
- Only the orchestrator API writes PostgreSQL (UI never touches DB). RBAC: `owner` mutates (session + `X-CSRF-Token` + `expected_version`); `viewer` reads.
- Endpoints:
  - `GET /api/intake/config/repos` & `GET /api/intake/config/repos/{slug}` — list/read versioned repo configs (`viewer`+).
  - `PUT /api/intake/config/repos/{slug}` — update source, `app_credential_ref`, `ready_label`, `status_labels`, `allowlist`, routing, role profiles, gates (`owner`; `409` stale version, `422` floor/secret/model violation).
  - `POST /api/intake/config/repos/{slug}/state` — explicit `enable` or `pause` with audit reason (`owner`; default `disabled`).
  - `POST /api/intake/config/repos/{slug}/dry-run` — side-effect-free poll preview returning `would_claim` and `refused` (`viewer`+).
  - `GET /api/intake/config/repos/{slug}/audit` & `GET /api/intake/credentials` — append-only history and registered `app_credential_ref` catalogue (`viewer`+).

## 6. Agentive Orchestrator UI (`COPUR/agentive-orchestrator-ui`) Screens
Intake settings form the Phase 1b write surface:
1. **Repo List**: all repos with `kaneo`/`github` badge, enabled/paused pill, routed chief/family, gate status.
2. **Source & Credential Tab**: `kaneo` vs `github` (Issues) selector and single named GitHub App credential reference dropdown (zero secrets).
3. **Ready & Status Labels Tab**: `ready-for-agent` trigger and single-active status labels (`agent-claimed`, `agent-in-progress`, `agent-blocked`), single marker PR comment + post-merge close summary.
4. **Trust & Allowlist Tab**: `owner` + allowlisted human GitHub accounts governing latest `ready-for-agent` labeller and post-label edit refusal.
5. **Chief & Family Routing Tab**: target chief, family queue, provider-agnostic drafter and Gate A role profiles (no model literals).
6. **Gates & Coverage Ratchet Tab**: locked `85%` floor, locked ON mandatory gates, one time-boxed baseline ratchet (`SMD-12` baseline -> auto-expires on `SMD-23` merge).
7. **Enable / Pause Bar**, **Dry-Run Preview Panel**, and **Change History Tab**.

## 7. Credentials
- One named GitHub App credential reference (`app_credential_ref`) resolved via `SecretReader` covers all GitHub Issues reads, label-event checks, label updates, marker PR comments, closures, and PR merge verification. No project-scoped credential is used.

## 8. SmartDock Cutover Sequence
1. Confirm Issues enabled and labels `ready-for-agent`, `agent-claimed`, `agent-in-progress`, `agent-blocked` exist on `COPUR/SmartDock` (no epic labels).
2. Remove SmartDock from the Kaneo-to-GitHub board sync job (no-conversion draft guard already in place).
3. Run the cutover seed script in dry-run, then once with `--apply`: dynamically checks live card/PR states (one-time migration read, not intake), creates one issue per open (not done) `SMD` card with board title/content, back-link to `https://github.com/users/COPUR/projects/38`, and hidden idempotency marker; never applies `ready-for-agent`; sets matching agent status label and seeds PostgreSQL `claim_ledger` for in-flight `SMD-10..16` (zero duplicates on rerun).
4. Save `COPUR/SmartDock` config in AOUI (`source=github`, `app_credential_ref`, `ready-for-agent`, status labels, allowlist, chief `PLT`, `SMD-12`->`SMD-23` ratchet, `disabled`), verify dry-run preview, then explicitly `enable`.

## 9. Key Risks & Mitigations
- **Public-fork prompt injection / label spoofing**: latest `ready-for-agent` actor must be `owner` or allowlisted human (bots/App rejected); post-label title/body edits by non-allowlisted authors refused; comments and PRs ignored; distinct Gate A role.
- **Duplicate cutover issues or claims**: hidden HTML marker on seeded issues + PostgreSQL `claim_ledger` unique constraint + frozen `content_sha256`.
- **Board sync interference**: draft no-conversion guard already active; SmartDock removed from board sync at cutover.
- **Ratchet drift**: Gate B auto-retires ratchet upon `SMD-23` merge, locking `>=85%` bundle and per-module floor.

## 10. Review decisions
- SmartDock uses GitHub Issues only (`COPUR/SmartDock`); Projects board is out of scope and needs no project credential.
- SmartDock routes to the platform chief (PLT); routing is a setting.
- Claimed content is frozen by hash; later edits never change an order.
- Only the dedicated Gate A worker writes approvals; intake settings are Phase 1b.

Drafted by Gemini via agy; reviewed and accepted by Engineering Lead on 27 Dec 2026. The drafter did not approve.
