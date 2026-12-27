@UC-AOUI-09 @AOUI-FS-08 @AOUI-F13 @backlog
Feature: Live agent-fleet panel showing role, model, and effort per active agent
  In order to see which agents are working with which model and effort right now
  As an owner, release manager, or viewer
  I want a live panel of active agents with their role, resolved model, effort tier, current work, rework round, and capability tier

  @ui @smoke
  Scenario: Active agents are listed with role, resolved model, effort tier, current work, rework round, and capability tier
    Given agent "AGENT-CODER-1" with role "coder" is running card "FAM-A-12" in workflow "WF-312" with resolved model tier "T2", effort tier "high", rework round 2, and capability tier "standard"
    And agent "AGENT-REVIEWER-1" with role "reviewer" is running card "FAM-B-07" in workflow "WF-318" with resolved model tier "T1", effort tier "medium", rework round 1, and capability tier "standard"
    When a "viewer" opens the agent-fleet panel
    Then the panel lists "AGENT-CODER-1" with role "coder", model tier "T2", effort "high", workflow "WF-312", card "FAM-A-12", rework round 2, and capability tier "standard"
    And the panel lists "AGENT-REVIEWER-1" with role "reviewer", model tier "T1", effort "medium", workflow "WF-318", card "FAM-B-07", rework round 1, and capability tier "standard"
    And agents are shown by role-based logical names only

  @ui @regression
  Scenario: Fleet panel reflects a rework escalation to a more capable tier
    Given agent "AGENT-CODER-1" failed a merge gate on card "FAM-A-12" at rework round 2 with a sound input
    And the orchestrator routed card "FAM-A-12" to capability tier "escalated" at rework round 3
    When the agent-fleet panel refreshes
    Then the row for card "FAM-A-12" shows rework round 3 and capability tier "escalated"
    And the evidence drawer links the escalation decision recorded in the workflow engine history

  @ui @regression
  Scenario: Fleet panel states when dispatch metadata is not yet available
    Given the per-dispatch metadata ledger precondition is not yet delivered
    When a "viewer" opens the agent-fleet panel
    Then the panel shows "METADATA_NOT_AVAILABLE" with the missing precondition named
    And no model, effort, or cost value is guessed or shown as zero

  @ui @regression
  Scenario: Fleet panel masks sensitive dispatch details
    Given a dispatch record for card "FAM-A-12" contains a prompt body reference and a host name in a diagnostic field
    When a "viewer" opens the agent-fleet panel
    Then the prompt body is never displayed and the host name is replaced by a sanitized code
