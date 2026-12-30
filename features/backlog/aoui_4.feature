@AOUI-4 @UC-AOUI-02 @AOUI-FS-02 @AOUI-F02 @kaneo-backlog
Feature: Implement Read-Only Portfolio Health Matrix, DORA/SPACE/Cost Formulas, Backpressure Bar, and Posture Badges
  As the owner of the AOUI backlog
  I want Kaneo card AOUI-4 delivered as specified
  So that the queued card leaves the backlog with verified behaviour

  @happy
  Scenario: AOUI-4 is implemented as described
    Given the repository COPUR/agentive-orchestrator-ui at main
    When the change for "Implement Read-Only Portfolio Health Matrix, DORA/SPACE/Cost Formulas, Backpressure Bar, and Posture Badges" is applied
    Then the acceptance checks for AOUI-4 pass and a pull request to main is opened

  @negative
  Scenario: Invalid or incomplete input for AOUI-4 fails closed
    Given an input that violates the rules of "Implement Read-Only Portfolio Health Matrix, DORA/SPACE/Cost Formulas, Backpressure Bar, and Posture Badges"
    When the change handles that input
    Then it is rejected with an explicit error and no partial state is written

  @idempotency
  Scenario: Re-running AOUI-4 does not duplicate effects
    Given the change for AOUI-4 was already applied
    When the same operation runs again
    Then the result is unchanged and no duplicate record, file or pull request is created
