@UC-AOUI-08 @AOUI-FS-07 @AOUI-F09 @phase1b
Feature: Per-repository intake source configuration, status mapping, and dry-run preview
  In order to switch a repository between Kaneo and GitHub Issues intake without editing files or restarting services
  As an owner
  I want to configure per-repository intake sources, ready-for-agent triggers, status labels, dry-run previews, and runtime activation through the orchestrator UI

  @ui @smoke
  Scenario: Repository intake list shows each repository's exclusive source and defaults new entries to disabled
    Given repository "chief-orchestrator" uses intake source "kaneo" with status "ENABLED"
    And repository "SmartDock" is registered with intake source "github" and no prior activation
    When an authenticated "owner" opens the intake configuration workspace
    Then "chief-orchestrator" displays source "kaneo" and state "ENABLED"
    And "SmartDock" displays exclusive source "github" and default state "DISABLED"

  @ui @smoke
  Scenario: Owner configures GitHub Issues ready label and single-active status labels without Kaneo writes
    Given repository "SmartDock" has GitHub Issues enabled with labels "ready-for-agent", "agent-claimed", "agent-in-progress", and "agent-blocked"
    When an authenticated "owner" saves "SmartDock" with source "github", ready_label "ready-for-agent", and status labels "agent-claimed", "agent-in-progress", and "agent-blocked"
    Then the orchestrator configuration API persists version 2 for "SmartDock" in state "DISABLED"
    And "SmartDock" is marked for GitHub Issues intake/write-back only with 0 Kaneo operations

  @ui @smoke
  Scenario: Dry-run preview lists candidate issues that would be claimed and refusal reasons without claiming work
    Given "SmartDock" is configured with source "github", ready_label "ready-for-agent", and seeded ledger item "SMD-10"
    And "SmartDock" holds open issue "SMD-24" labeled "ready-for-agent" by "owner", open issue "SMD-15" labeled "ready-for-agent" but blocked by unmerged "SMD-12", unlabelled open issue "SMD-25", and seeded open issue "SMD-10"
    When an authenticated "owner" runs a dry-run intake preview for "SmartDock"
    Then the preview lists "SMD-24" as "WOULD_CLAIM"
    And the preview lists refusals "SMD-15" ("UNMERGED_BLOCKER"), "SMD-25" ("MISSING_READY_LABEL"), and "SMD-10" ("ALREADY_CLAIMED") with 0 items claimed

  @ui @regression
  Scenario: Enabling GitHub intake without a configured ready label is rejected
    Given "SmartDock" has source "github" and no configured ready_label
    When an authenticated "owner" attempts to enable intake for "SmartDock"
    Then activation is rejected with reason "MISSING_READY_TRIGGER" and "SmartDock" stays "DISABLED" claiming 0 items

  @ui @smoke
  Scenario: Owner explicitly enables validated repository intake at runtime without restart
    Given "SmartDock" has validated source "github" with ready_label "ready-for-agent" in state "DISABLED"
    When an authenticated "owner" enables intake for "SmartDock"
    Then the orchestrator configuration API sets "SmartDock" to "ENABLED" for the next intake pass without restart and records an audit entry

  @ui @regression
  Scenario: Owner pauses active repository intake so subsequent passes claim nothing
    Given "SmartDock" intake is currently "ENABLED"
    When an authenticated "owner" pauses intake for "SmartDock"
    Then the orchestrator configuration API transitions "SmartDock" to "PAUSED" for subsequent passes and records an audit entry
