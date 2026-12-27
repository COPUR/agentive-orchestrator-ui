# Per-Repo GitHub Intake & Runtime Configuration Design Note

## 1. Source Adapter & Exclusivity
- Each repository has exactly one runtime intake `source` (`kaneo` | `github`) in the orchestrator database; `COPUR/SmartDock` (public fork, user-owned Projects v2 board 38, Issues disabled) is the first `github` repo while all other repos stay `kaneo`.
- `GitHubSource` (`SourcePort`) and `GitHubSink` (`SinkPort`) register in `orchestrator.intake.ports` (distinct from PLT-208, which only polls GitHub into Kaneo for `kaneo` repos).
- `GitHubSource` polls user-owned Projects v2 items (draft or issue) matching the configured `ready_status`, plus repo Issues matching `ready_label` only when `issues_enabled=true`. Missing or unmatched ready status/label claims nothing (fail closed).

## 2. Trust Policy on Public Repositories
- Item titles, descriptions and board fields are parsed strictly as inert data (use-case mapping, blockers, Gherkin); comments are never read as instructions or passed into drafting prompts.
- An item is eligible only if: (a) its author is `owner` or in the per-repo `allowlist`, or (b) it carries the configured owner-only `trust_label` applied by `owner` or an allowlisted actor and content `edited_at <= label_applied_at`.
- Post-label edits by non-allowlisted accounts are refused (`refused_edited_after_trust_label`). Every refusal is stored with item ID, actor, reason code and UTC timestamp.

## 3. Idempotent Claim, Blockers & Pipeline Hand-off
- The orchestrator database claim ledger—never the board—is the authority: unique key `(repo_slug, source_item_id)` plus `content_sha256` and deterministic Temporal workflow ID (`gh-intake-{repo_slug}-{item_id}-{hash12}`) in namespace `agentops`. Duplicate polls or restarts never enqueue twice (aligned with PLT-189 / PLT-226).
- Declared blockers (`Blocked by` references) must be merged before claim; unmerged blockers hold the item (`refused_unmerged_blocker`).
- Claimed items reuse the standard pipeline without Kaneo: `## Use-case mapping` check -> provider-agnostic role-based order draft -> Gate A verification by a distinct role (`gate_a_role != drafter_role`, zero self-approval) -> SHA-256 order-bound approval check -> `ChiefWorkflow.enqueue` on the configured chief queue.

## 4. Write-Back & Zero-Kaneo Isolation
- `GitHubSink` maps orchestrator states (`claimed`/`in_progress`, `in_review`, `blocked`, `done`) to configured board `Status` options and writes the PR URL to board text field `"PR"` (or masked issue comment/label when issue-backed). `Done` is written strictly after verified PR merge.
- For `source=github` repos, a hard guard blocks every Kaneo read/write across intake, dispatch and Gate B (`0` Kaneo calls), and the 30-minute Kaneo-to-GitHub-Projects sync excludes the repo's board.

## 5. Runtime Config Store & HTTP API Contract
- PostgreSQL schema `chief_intake_cfg` stores versioned `repo_intake_configs` rows (optimistic concurrency via `version`), append-only hash-chained `repo_intake_audit` (`actor`, `before`, `after`, `reason`, `ts`, DB trigger blocking `UPDATE`/`DELETE`), and `claim_ledger`.
- YAML is a one-time seed on empty tables only; every intake pass reads the database live (no restart, no file edits). Unreadable, invalid or chain-broken store fails closed (claims nothing).
- Only the orchestrator API writes the database (UI never touches DB). RBAC: `owner` mutates (session + `X-CSRF-Token` + `expected_version`); `viewer` reads. Only named credential references are stored or returned—never secret values.
- Endpoints:
  - `GET /api/intake/config/repos` — list per-repo intake summaries (`viewer`+).
  - `GET /api/intake/config/repos/{slug}` — versioned repo config and active gate/ratchet state (`viewer`+).
  - `PUT /api/intake/config/repos/{slug}` — update source, board/issue selectors, status map, allowlist, routing, gates (`owner`, `409` on stale `expected_version`, `422` on floor/secret/model violation).
  - `POST /api/intake/config/repos/{slug}/state` — explicit `enable` or `pause` with audit reason (`owner`; default `disabled` on creation).
  - `POST /api/intake/config/repos/{slug}/dry-run` — side-effect-free poll preview returning `would_claim` and `refused` with reason codes (`viewer`+).
  - `POST /api/intake/config/repos/{slug}/seed-claims` — idempotent pre-cutover ledger seeding (`owner`).
  - `GET /api/intake/config/repos/{slug}/audit` — paginated append-only change history (`viewer`+).
  - `GET /api/intake/credentials` — allowed credential reference names and kinds (`viewer`+).
  - `GET /api/intake/sync-exclusions` — boards/repos excluded from Kaneo-to-GitHub sync (`viewer`+).

## 6. Agentive Orchestrator UI (`COPUR/agentive-orchestrator-ui`) Screens
Intake settings form the first write surface beyond read-only Phase 1:
1. **Repo List**: all repos with `kaneo`/`github` badge, enabled/paused pill, routed chief/family, gate status.
2. **Source Tab**: `kaneo` vs `github` selector, Projects v2 board number, issues toggle, named credential ref dropdowns.
3. **Ready & Status Mapping Tab**: ready board status / ready issue label, lifecycle map (`claimed`, `in_review`, `blocked`, `done` -> board options), `"PR"` text field mapping.
4. **Trust & Allowlist Tab**: `owner` login, allowlisted GitHub handles, owner-only trust label, post-label edit refusal indicator.
5. **Chief & Family Routing Tab**: target chief, family queue, provider-agnostic role profiles for drafter and Gate A (no model literals).
6. **Gates & Coverage Ratchet Tab**: locked `85%` coverage floor (non-lowerable), locked ON tests/golden-principles/review gates, one time-boxed baseline ratchet naming baseline card (`SMD-12`) and terminal card (`SMD-23`) that auto-expires on `SMD-23` merge.
7. **Enable / Pause Bar**: created `disabled`; explicit confirmation modal with mandatory audit reason to enable or pause.
8. **Dry-Run Preview Panel**: on-demand table of `would_claim` items vs `refused` items with trust/blocker/mapping reasons.
9. **Change History Tab**: append-only timeline of versions, `actor`, timestamp, and `before -> after` JSON diff.

## 7. Credentials
- GitHub App installation credential ref: least-privilege repo contents, PRs, issue reads/comments, label events (cannot read/update user-owned Projects v2 items, which return redacted / `viewerCanUpdate=false`).
- Separate project-scoped credential ref: used exclusively for user-owned Projects v2 GraphQL item reads and status/`"PR"` field updates. Resolved via `SecretReader`; never logged or returned.

## 8. SmartDock Cutover Sequence
1. Owner adds `Ready` (and optional `In Review`/`Blocked`) status option and `"PR"` text field on board 38.
2. Register `COPUR/SmartDock` (board 38) in sync exclusions so the 30-minute Kaneo-to-GitHub job skips it; verify 0 overwrites.
3. Seed `claim_ledger` with in-flight wave (`SMD-10`, `SMD-11`, `SMD-13`, `SMD-14`, `SMD-16` open PRs; `SMD-12`, `SMD-15` held on blockers).
4. Configure SmartDock in AOUI (`source=github`, board 38, issues off, allowlist, chief routing, ratchet ending on `SMD-23` from `SMD-12` baseline, `disabled`).
5. Run AOUI dry-run preview; confirm seeded wave is skipped and untrusted/non-ready items are refused.
6. Owner explicitly flips SmartDock to `enabled` via AOUI.

## 9. Key Risks & Mitigations
- **Sync overwrite**: enabling `github` fails closed unless board 38 is active in `sync-exclusions`.
- **Public-fork prompt injection**: data-only parsing, comments ignored, post-label edit refusal, distinct Gate A role.
- **Project token expiry/redaction**: GraphQL `viewerCanUpdate`/redaction probe fails closed and surfaces masked health error in dry-run.
- **Ratchet drift**: Gate B auto-disables ratchet upon `SMD-23` merge, locking strict `>=85%` bundle and per-module floor.

## 10. Review decisions
- SmartDock routes to the platform chief (PLT); routing is a setting.
- Claimed content is frozen by hash; later edits never change an order.
- Only the dedicated Gate A worker writes approvals.
- Intake settings are Phase 1b: the first write surface after the read-only Phase 1.
- Until the adapter ships, SmartDock waves are still queued by hand.

Drafted by Gemini via agy; reviewed and accepted by Engineering Lead on 27 Dec 2026. The drafter did not approve.
