@PLT-746 @UC-PLT-746 @PLT-FS-746 @PLT-F-746
Feature: AOUI-2: Implement stateless Agentive Orchestrator UI skeleton and read-only boundary
  As the owner
  I want a runnable stateless AOUI web skeleton with a read-only ledger adapter boundary, session RBAC, and zero-leak masking
  So that delivery status is safely visible without exposing internal runtime details or write paths

  Scenario: Stateless health and read-only ledger route
    Given a valid authenticated session queries the ledger endpoint
    When the read-only adapter fetches delivery summary data
    Then the response returns masked delivery rows with HTTP 200
    And no write operation is exposed

  Scenario: Unauthenticated requests fail closed
    Given a request arrives without a valid session
    When RBAC middleware evaluates the request
    Then HTTP 401 is returned with no internal details
    And no ledger data leaks

  Scenario: Zero-leak masking strips paths and PII
    Given underlying ledger metadata contains sensitive strings
    When the response serializer runs
    Then all paths and personal identifiers are masked
    And only logical role names appear
