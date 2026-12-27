@UC-AOUI-08 @AOUI-FS-07 @AOUI-F10 @phase1b
Feature: Public-repository intake trust policy, family routing, and secret-free credential references
  In order to protect automatic dispatch on a public repository while keeping credentials unexposed
  As an owner or viewer
  I want intake restricted to allowlisted authors or owner-labeled items, routed to the assigned chief, with refusal reasons recorded and zero secret values shown

  @ui @smoke
  Scenario: Owner configures public-repository author allowlist, owner-only label, and family chief routing
    Given public repository "SmartDock" uses intake source "github" on board 38
    When an authenticated "owner" saves allowlisted authors "owner-account" and "trusted-maintainer", owner-only label "intake:approved", family "PLT", and chief "PLT"
    Then the orchestrator configuration API persists the trust and routing policy for "SmartDock"
    And eligible "SmartDock" items route to family "PLT" and chief "PLT" using distinct drafter and Gate A roles

  @ui @regression
  Scenario: Outsider-authored item without the owner-only label is refused with a recorded reason
    Given public repository "SmartDock" allows author "owner-account" and owner-only label "intake:approved"
    And ready item "SMD-31" was authored by non-allowlisted user "external-user" without label "intake:approved"
    When an authenticated "viewer" inspects the intake refusal log for "SmartDock"
    Then "SMD-31" is listed as "REFUSED" with reason "UNTRUSTED_AUTHOR" and plain-text data rendering only

  @ui @regression
  Scenario: Outsider-authored item edited after the owner-only label was applied is refused
    Given ready item "SMD-32" on public repository "SmartDock" was authored by "external-user" and labeled "intake:approved" by "owner-account" at "10:00Z"
    And "external-user" edited "SMD-32" at "10:05Z" after the label was applied
    When an authenticated "owner" opens the intake refusal log for "SmartDock"
    Then "SMD-32" is listed as "REFUSED" with reason "EDITED_AFTER_TRUST_LABEL" and is not claimed

  @ui @regression
  Scenario: Owner-only label applied by a non-allowlisted user is refused
    Given ready item "SMD-33" on public repository "SmartDock" was authored by "external-user" and labeled "intake:approved" by non-allowlisted user "peer-user"
    When an authenticated "owner" opens the intake refusal log for "SmartDock"
    Then "SMD-33" is listed as "REFUSED" with reason "UNTRUSTED_LABEL_ACTOR" and is not claimed

  @ui @smoke
  Scenario: Credential bindings expose named references only and never display secret values
    Given repository "SmartDock" binds repository credential reference "github-app-default" and board credential reference "github-projects-board"
    When an authenticated "owner" inspects credential settings for "SmartDock"
    Then only named references "github-app-default" and "github-projects-board" are displayed
    And 0 secret values, raw tokens, or secret-value inputs appear in the page or API payload

  @ui @regression
  Scenario: Submitting an unregistered or raw-secret credential string is rejected
    Given an authenticated "owner" is editing credential references for "SmartDock"
    When the owner submits an unregistered or token-shaped string as the board credential reference
    Then the workspace rejects the submission with code "INVALID_CREDENTIAL_REFERENCE" and 0 secret values are stored or logged
