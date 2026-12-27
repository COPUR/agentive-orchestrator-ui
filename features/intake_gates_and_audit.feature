@UC-AOUI-08 @AOUI-FS-07 @AOUI-F11 @phase1b
Feature: Intake gate ratchets, versioned audit history, concurrency control, and fail-closed boundary
  In order to govern per-repository coverage transitions with full accountability and no weakened gates
  As an owner or viewer
  I want immutable gate floors, card-bounded baseline ratchets, append-only change history, optimistic concurrency, strict role enforcement, and fail-closed API handling

  @ui @smoke
  Scenario: Owner configures a one-time baseline coverage ratchet bounded by a terminal card while gates stay locked
    Given repository "SmartDock" enforces a mandatory "85%" coverage floor with test, Golden Principles v4.0, and review gates "LOCKED_ON"
    When an authenticated "owner" configures the one-time baseline ratchet for "SmartDock" using baseline card "SMD-12" and terminal card "SMD-23"
    Then the orchestrator configuration API records the ratchet ending automatically when "SMD-23" merges
    And test, Golden Principles v4.0, and review gates remain "LOCKED_ON" with "85%" bundle and per-module coverage enforced once "SMD-23" merges

  @ui @regression
  Scenario: Lowering the 85 percent coverage floor or disabling mandatory gates is rejected
    Given an authenticated "owner" is viewing gate settings for repository "SmartDock"
    When the owner attempts to set the coverage floor below "85%" or disable tests, Golden Principles v4.0, or review gates
    Then the change is rejected with code "GATE_FLOOR_IMMUTABLE" and the "85%" floor and mandatory gates remain active

  @ui @smoke
  Scenario: Append-only change history shows actor, timestamp, version, and before-and-after values
    Given repository "SmartDock" intake settings changed from version 1 ("DISABLED") to version 2 ("ENABLED") by role "owner"
    When an authenticated "viewer" inspects the intake configuration history for "SmartDock"
    Then version 2 displays actor "owner", timestamp, before state "DISABLED", and after state "ENABLED" with 0 secret values

  @ui @regression
  Scenario: Stale version submission fails optimistic concurrency without overwriting newer settings
    Given two "owner" sessions loaded "SmartDock" intake configuration at version 3 and the first session saved version 4
    When the second session submits an update carrying stale version 3
    Then the save is rejected with code "VERSION_CONFLICT", version 4 remains intact, and version 4 values are shown for review

  @ui @regression
  Scenario: Non-owner role is denied configuration mutations server-side and the denial is audited
    Given repository "SmartDock" intake configuration is at version 4
    When an authenticated "viewer" or "release-manager" submits a configuration write request for "SmartDock"
    Then the server responds with "ACCESS_DENIED", keeps version 4 unchanged, and appends an audit record

  @ui @regression
  Scenario: Configuration mutation without a valid CSRF token is rejected server-side
    Given repository "SmartDock" intake configuration is at version 4
    When an authenticated "owner" request submits a configuration mutation with a missing or invalid CSRF token
    Then the server rejects the mutation with "CSRF_INVALID" and leaves version 4 unchanged

  @ui @regression
  Scenario: Unreachable orchestrator configuration API fails closed with masked diagnostics and zero database writes
    Given the orchestrator configuration API is unreachable
    When an authenticated "owner" opens or submits intake configuration for "SmartDock"
    Then mutation controls fail closed showing sanitized code "ORCHESTRATOR_API_UNAVAILABLE" and a correlation ID
    And 0 direct database writes occur and 0 hostnames, ports, file paths, or stack traces appear
