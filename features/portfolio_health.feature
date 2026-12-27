@UC-AOUI-02 @AOUI-FS-02 @AOUI-F02 @phase1
Feature: Portfolio delivery health, operational headroom, and transparent metric formulas
  In order to steer agentic delivery quantitatively without unmetered claims or gamified rankings
  As an owner or release manager
  I want family gate health, DORA metrics, SPACE efficiency formulas, host headroom, and control posture shown honestly

  @ui @smoke
  Scenario: Family portfolio displays gate summary, DORA metrics, and named cost and efficiency formulas
    Given family "FAM-A" has 6 passing cards, 1 blocked card, lead time "14h", change failure rate "4%", and recovery time "22m"
    And family "FAM-A" logged 8 assigned cards, 6 merged shippable cards, and model routing cost inputs
    When a "viewer" opens the portfolio workspace
    Then family "FAM-A" displays "6 PASS", "1 RED / BLOCKED", and all four DORA metrics
    And the efficiency indicator displays "75% shippable yield (6 merged / 8 assigned)" with its formula and named cost inputs
    And 0 gamified leaderboards or agent rank badges appear

  @ui @regression
  Scenario: Host resource or WIP threshold breach raises an advisory backpressure warning
    Given host free disk is "7.4%" below the "10.0%" safety threshold and family "FAM-A" is at "4 / 4" active WIP
    When a "release-manager" opens the portfolio workspace
    Then the operational bar displays "ADVISORY: BACKPRESSURE ACTIVE" with memory, disk, and WIP figures

  @ui @regression
  Scenario: Control posture badges distinguish enforced, shadow, advisory, and roadmap controls honestly
    Given family "FAM-A" has "Gate B Coverage Lock" as "ENFORCED", "Routing Model Advisor" as "SHADOW", and "Automated Incident Triage" as "ROADMAP"
    When a "viewer" inspects the control posture panel for family "FAM-A"
    Then each control displays its exact verification posture badge without claiming roadmap items as active
