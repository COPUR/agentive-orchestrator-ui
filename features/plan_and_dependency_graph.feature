@UC-AOUI-03 @AOUI-FS-03 @AOUI-F04 @phase1
Feature: Cross-family dependency plan, critical-path slack, and graph integrity
  In order to unblock delivery critical paths in under a minute without database queries
  As an owner or release manager
  I want cross-family card and pull-request dependencies shown as both an accessible blocker matrix and a directed graph

  @ui @smoke
  Scenario: Upstream red pull request marks downstream cross-family card blocked on the critical path
    Given card "FAM-A-12" with red pull request "PR-112" in family "FAM-A" blocks card "FAM-B-04" in family "FAM-B"
    When a "viewer" opens the dependency plan filtered to family "FAM-B"
    Then card "FAM-B-04" displays status "RED / BLOCKED", upstream lock "Blocked by FAM-A-12 (PR-112 RED)", and critical-path slack "0d"

  @ui @regression
  Scenario: Missing upstream dependency flags an integrity error and shows Gate A halted
    Given card "FAM-A-18" in family "FAM-A" declares a blocking dependency on nonexistent card "FAM-A-99"
    When a "viewer" opens the dependency plan for family "FAM-A"
    Then card "FAM-A-18" displays integrity badge "MISSING_DEPENDENCY: FAM-A-99" and gate status "Gate A: HALTED"

  @ui @regression
  Scenario: Circular dependency across cards is detected and isolated from critical-path calculation
    Given card "FAM-A-15" in family "FAM-A" blocks card "FAM-B-08" in family "FAM-B"
    And card "FAM-B-08" in family "FAM-B" blocks card "FAM-A-15" in family "FAM-A"
    When a "viewer" opens the cross-family dependency plan
    Then both "FAM-A-15" and "FAM-B-08" display fault badge "DEPENDENCY_CYCLE"
    And the remaining acyclic cards continue to display computed critical-path slack without page failure

  @ui @regression
  Scenario: Keyboard toggle between blocker matrix and orthogonal DAG preserves selection and state
    Given card "FAM-A-12" blocks card "FAM-B-04" on the critical path
    When a "viewer" toggles the dependency plan from "Blocker Matrix" to "Dependency DAG" using keyboard navigation
    Then nodes "FAM-A-12" and "FAM-B-04" render in topological order with identical "RED / BLOCKED" and "0d" slack indicators
