@AOUI-1 @UC-AOUI-00 @UC-AOUI-01 @UC-AOUI-02 @UC-AOUI-03 @AOUI-FS-00 @AOUI-FS-01 @AOUI-FS-02 @AOUI-FS-03 @AOUI-F00 @AOUI-F01 @AOUI-F02 @AOUI-F03 @AOUI-F04 @kaneo-backlog
Feature: Agentive Orchestrator UI: Read-Only Enterprise Delivery Ledger, Gate Lineage, and Cross-Family Plan Graph
  As the owner of the AOUI backlog
  I want Kaneo card AOUI-1 delivered as specified
  So that the queued card leaves the backlog with verified behaviour

  @happy
  Scenario: AOUI-1 is implemented as described
    Given the repository COPUR/agentive-orchestrator-ui at main
    When the change for "Agentive Orchestrator UI: Read-Only Enterprise Delivery Ledger, Gate Lineage, and Cross-Family Plan Graph" is applied
    Then the acceptance checks for AOUI-1 pass and a pull request to main is opened

  @negative
  Scenario: Invalid or incomplete input for AOUI-1 fails closed
    Given an input that violates the rules of "Agentive Orchestrator UI: Read-Only Enterprise Delivery Ledger, Gate Lineage, and Cross-Family Plan Graph"
    When the change handles that input
    Then it is rejected with an explicit error and no partial state is written

  @idempotency
  Scenario: Re-running AOUI-1 does not duplicate effects
    Given the change for AOUI-1 was already applied
    When the same operation runs again
    Then the result is unchanged and no duplicate record, file or pull request is created
