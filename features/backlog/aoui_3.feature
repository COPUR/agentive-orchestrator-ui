@AOUI-3 @UC-AOUI-01 @AOUI-FS-01 @AOUI-F01 @kaneo-backlog
Feature: Build Stateless Web Skeleton, aoui_ro Read-Adapter Boundary, Session RBAC, and Zero-Leak Masking
  As the owner of the AOUI backlog
  I want Kaneo card AOUI-3 delivered as specified
  So that the queued card leaves the backlog with verified behaviour

  @happy
  Scenario: AOUI-3 is implemented as described
    Given the repository COPUR/agentive-orchestrator-ui at main
    When the change for "Build Stateless Web Skeleton, aoui_ro Read-Adapter Boundary, Session RBAC, and Zero-Leak Masking" is applied
    Then the acceptance checks for AOUI-3 pass and a pull request to main is opened

  @negative
  Scenario: Invalid or incomplete input for AOUI-3 fails closed
    Given an input that violates the rules of "Build Stateless Web Skeleton, aoui_ro Read-Adapter Boundary, Session RBAC, and Zero-Leak Masking"
    When the change handles that input
    Then it is rejected with an explicit error and no partial state is written

  @idempotency
  Scenario: Re-running AOUI-3 does not duplicate effects
    Given the change for AOUI-3 was already applied
    When the same operation runs again
    Then the result is unchanged and no duplicate record, file or pull request is created
