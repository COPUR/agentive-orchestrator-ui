@UC-AOUI-01 @AOUI-FS-01 @AOUI-F01 @phase1
Feature: Role-based access control and zero-leak telemetry masking
  In order to protect operational sovereignty and enforce human accountability
  As an authorized operator or owner
  I want every session bound to an explicit role and all sensitive telemetry masked before rendering

  @ui @smoke
  Scenario: Unauthenticated visitor is redirected to same-origin sign-in
    Given an unauthenticated browser session
    When the visitor opens the portfolio workspace
    Then the sign-in screen is presented on the same origin without authentication error leakage

  @ui @smoke
  Scenario: Signed-in viewer accesses read-only workspaces with zero mutation controls
    Given an authenticated "viewer" session
    When the viewer opens the portfolio workspace for family "FAM-A"
    Then family "FAM-A" delivery status and gate summaries are displayed
    And 0 release-promotion, override, or configuration controls are offered

  @ui @regression
  Scenario: Viewer is denied restricted actions and the denial is audited
    Given an authenticated "viewer" session
    When the viewer submits a restricted governance action against family "FAM-A"
    Then the workspace rejects the action with status "ACCESS_DENIED"
    And an audit record logs role "viewer", action, target "FAM-A", and verdict "ACCESS_DENIED"

  @ui @smoke
  Scenario: Failure credentials, personal names, paths, hosts, ports, and stack traces are masked
    Given workflow run "RUN-204" in family "FAM-A" failed with raw credentials, personal identifiers, file paths, internal hostnames, ports, and a stack trace
    When an authenticated "owner" inspects failure details for "RUN-204"
    Then sanitized fault category "STORE_UNAVAILABLE" and correlation code "CORR-204" are displayed
    And 0 credentials, personal names, file paths, hostnames, ports, or stack frames appear in the page

  @ui @regression
  Scenario: Gate bypass is impossible for any role including owner
    Given card "FAM-A-14" in family "FAM-A" has status "Gate B: RED"
    And an authenticated "owner" session is viewing "FAM-A-14"
    When the owner attempts to request a gate bypass or force-eligible override on "FAM-A-14"
    Then no gate-bypass path succeeds and the rejection code "GATE_BYPASS_FORBIDDEN" is audited
