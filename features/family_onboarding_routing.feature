@UC-AOUI-00 @AOUI-FS-00 @AOUI-F00 @phase0
Feature: Family onboarding and orchestrator routing registration
  In order to dispatch and verify Agentive Orchestrator UI delivery cards safely
  As an owner
  I want family "AOUI" registered in orchestrator routing, allowlists, and intake mapping under current namespace routing

  @smoke
  Scenario: Registered AOUI family card passes dry-run intake and routing preflight
    Given family "AOUI" is registered in the orchestrator family registry, dispatch allowlist, in-code intake map, and isolated working area under current namespace routing
    And the owner has granted repository automation application access and locked specifications are present on the default branch of private repository "agentive-orchestrator-ui"
    When ready card "AOUI-C1" referencing "@UC-AOUI-01" is evaluated in dry-run intake
    Then the orchestrator routes "AOUI-C1" under current namespace routing with status "PREFLIGHT_READY"
    And sanitized card metadata is queued for one-way public board synchronization

  @regression
  Scenario: Unallowlisted family card is rejected before dispatch
    Given family "FAM-Z" is absent from the orchestrator dispatch allowlist
    When card "FAM-Z-01" enters intake evaluation
    Then dispatch is halted with reason "FAMILY_NOT_ALLOWLISTED" and 0 retries scheduled
