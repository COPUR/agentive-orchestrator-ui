@UC-AOUI-09 @AOUI-FS-08 @AOUI-F14 @backlog
Feature: Cost and effort accounting panel with historical rollups from the durable ledger
  In order to account for agent spend and effort over time, not only at this moment
  As an owner or release manager
  I want units, tokens, and estimated cost per agent, role, and job, with day and week rollups and status against daily caps

  @ui @smoke
  Scenario: Cost and effort are totalled per agent, role, and job
    Given the durable ledger holds dispatches for role "coder" on card "FAM-A-12" totalling 120 units and 48000 tokens
    And the durable ledger holds dispatches for role "reviewer" on card "FAM-A-12" totalling 30 units and 9000 tokens
    When a "release-manager" opens the cost and effort accounting panel for card "FAM-A-12"
    Then role "coder" shows 120 units and 48000 tokens and role "reviewer" shows 30 units and 9000 tokens
    And card "FAM-A-12" shows a total of 150 units and 57000 tokens
    And each total shows the effort tier and model tier mix with its estimated cost and the estimate basis

  @ui @regression
  Scenario: Historical day and week rollups are available from the persisted ledger
    Given the durable ledger holds dispatch records across the last 14 days
    When a "viewer" selects the week rollup grouped by role
    Then the panel shows per-day and per-week totals of units, tokens, and estimated cost per agent, role, and job
    And the rollups include dispatches that are no longer running

  @ui @regression
  Scenario: Daily cap usage is shown against the configured cap
    Given the configured daily cap for the top model tier is 6 units and 5 units were consumed today
    When a "release-manager" opens the cap status view
    Then the top model tier shows "5 / 6" units used today and status "WITHIN_CAP"
    And when consumption reaches the cap the status changes to "ADVISORY: CAP REACHED"

  @ui @regression
  Scenario: Unknown usage is shown as unknown and never as zero
    Given a ledger record for card "FAM-A-16" has units and tokens recorded as "unknown"
    When a "viewer" opens the cost and effort accounting panel for card "FAM-A-16"
    Then the row shows "unknown" for units, tokens, and estimated cost
    And the totals state how many records have unknown usage
