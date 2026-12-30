@AOUI-2 @UC-AOUI-00 @AOUI-FS-00 @AOUI-F00 @kaneo-backlog
Feature: Register AOUI Product Family in Orchestrator Family Registry, Dispatch Allowlist, and Code Intake Map
  As the owner of the AOUI backlog
  I want Kaneo card AOUI-2 delivered as specified
  So that the queued card leaves the backlog with verified behaviour

  @happy
  Scenario: AOUI-2 is implemented as described
    Given the repository COPUR/agentive-orchestrator-ui at main
    When the change for "Register AOUI Product Family in Orchestrator Family Registry, Dispatch Allowlist, and Code Intake Map" is applied
    Then the acceptance checks for AOUI-2 pass and a pull request to main is opened

  @negative
  Scenario: Invalid or incomplete input for AOUI-2 fails closed
    Given an input that violates the rules of "Register AOUI Product Family in Orchestrator Family Registry, Dispatch Allowlist, and Code Intake Map"
    When the change handles that input
    Then it is rejected with an explicit error and no partial state is written

  @idempotency
  Scenario: Re-running AOUI-2 does not duplicate effects
    Given the change for AOUI-2 was already applied
    When the same operation runs again
    Then the result is unchanged and no duplicate record, file or pull request is created
