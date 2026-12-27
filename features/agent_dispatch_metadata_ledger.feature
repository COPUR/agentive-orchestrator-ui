@UC-AOUI-09 @AOUI-FS-08 @AOUI-F12 @backlog @precondition
Feature: Orchestrator per-dispatch agent metadata emission and durable append-only ledger
  In order to account for which agents ran with which model and effort, live and historically
  As an owner or release manager
  I want the orchestrator to emit role, resolved model, effort, and cost metadata for every dispatch and persist it durably

  Background:
    Given the orchestrator resolves each dispatch model from role-based, provider-agnostic routing configuration

  @smoke
  Scenario: Every dispatch emits one metadata record with the agent-economics fields
    Given card "FAM-A-12" in family "FAM-A" is dispatched to role "coder" at rework round 1
    When the orchestrator sends the dispatch
    Then exactly one metadata record is emitted for that dispatch
    And the record carries timestamp, family, logical agent id, prompt file reference and prompt sha256, role, complexity band, risk flags, step budget, effort tier, resolved model, routing floor and ceiling, rework-round count, chosen capability tier, workflow id, card key, units, tokens, and estimated cost
    And the record contains no prompt body, secret, personal name, host, port, or filesystem path

  @smoke
  Scenario: Emitted metadata is persisted durably to the append-only ledger
    Given a dispatch metadata record was emitted for card "FAM-A-12"
    When the ledger writer stores the record
    Then the record is appended to the durable ledger in the agent-economics schema of the VM PostgreSQL store
    And the stored record is still readable after an orchestrator restart

  @regression
  Scenario: Ledger records cannot be updated or deleted
    Given the append-only ledger holds a record for card "FAM-A-12"
    When a writer attempts to update or delete that record
    Then the attempt is refused and the original record stays unchanged
    And a correction is stored only as a new appended record that references the original

  @regression
  Scenario: Metadata logging never blocks a dispatch
    Given the ledger store is unavailable
    When card "FAM-A-14" in family "FAM-A" is dispatched
    Then the dispatch proceeds without waiting for the ledger
    And the unwritten record is kept in a local spool and appended later with its original timestamp
    And the gap is reported as "LEDGER_WRITE_DEFERRED" with a count, never silently dropped

  @regression
  Scenario: Unknown usage is recorded as unknown, never invented
    Given the provider adapter reports no token usage for a dispatch of card "FAM-A-16"
    When the metadata record is emitted
    Then units and tokens are recorded as "unknown" and estimated cost is recorded as "unknown"
    And any estimated value is flagged as an estimate with its rate source and rate date
