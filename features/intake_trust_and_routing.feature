@UC-AOUI-08 @AOUI-FS-07 @AOUI-F10 @phase1b
Feature: Public-repository intake trust policy, family routing, and secret-free credential references
  In order to protect automatic dispatch on a public repository while keeping credentials unexposed
  As an owner or viewer
  I want intake restricted to issues whose latest ready-for-agent label was applied by the owner or an allowlisted human without post-label edits by non-allowlisted authors, routed to the assigned chief, with refusal reasons recorded and zero secret values shown

  @ui @smoke
  Scenario: Owner configures public-repository human allowlist for ready-for-agent provenance and family chief routing
    Given public repository "SmartDock" uses intake source "github" with ready_label "ready-for-agent"
    When an authenticated "owner" saves allowlisted human accounts "owner-account" and "trusted-maintainer", family "PLT", and chief "PLT"
    Then the orchestrator configuration API persists the allowlist and routing policy for "SmartDock" with no second trust label
    And eligible "SmartDock" issues route to family "PLT" and chief "PLT" using distinct drafter and Gate A roles

  @ui @regression
  Scenario: Issue whose latest ready-for-agent label was applied by a non-allowlisted user is refused
    Given public repository "SmartDock" allows human account "owner-account" on ready_label "ready-for-agent"
    And open issue "SMD-31" was most recently labeled "ready-for-agent" by non-allowlisted user "external-user"
    When an authenticated "viewer" inspects the intake refusal log for "SmartDock"
    Then "SMD-31" is listed as "REFUSED" with reason "UNTRUSTED_LABEL_ACTOR" and plain-text data rendering only

  @ui @regression
  Scenario: Issue whose latest ready-for-agent label was applied by a bot or the orchestrator App is refused
    Given open issue "SMD-33" on public repository "SmartDock" was most recently labeled "ready-for-agent" by "chief-orchestrator[bot]"
    When an authenticated "owner" opens the intake refusal log for "SmartDock"
    Then "SMD-33" is listed as "REFUSED" with reason "UNTRUSTED_LABEL_ACTOR" and is not claimed

  @ui @regression
  Scenario: Non-allowlisted author editing title or body after allowlisted ready-for-agent labelling is refused
    Given open issue "SMD-32" on public repository "SmartDock" was authored by non-allowlisted user "external-user" and labeled "ready-for-agent" by "owner-account" at "10:00Z"
    And "external-user" edited the title or body of "SMD-32" at "10:05Z" after the label was applied
    When an authenticated "owner" opens the intake refusal log for "SmartDock"
    Then "SMD-32" is listed as "REFUSED" with reason "EDITED_AFTER_READY_LABEL" and is not claimed

  @ui @smoke
  Scenario: Credential binding exposes the single named GitHub App reference only and never displays secret values
    Given repository "SmartDock" binds GitHub App credential reference "github-app-default"
    When an authenticated "owner" inspects credential settings for "SmartDock"
    Then only the single named reference "github-app-default" is displayed
    And 0 secret values, raw tokens, or secret-value inputs appear in the page or API payload

  @ui @regression
  Scenario: Submitting an unregistered or raw-secret credential string is rejected
    Given an authenticated "owner" is editing the GitHub App credential reference for "SmartDock"
    When the owner submits an unregistered or token-shaped string as "app_credential_ref"
    Then the workspace rejects the submission with code "INVALID_CREDENTIAL_REFERENCE" and 0 secret values are stored or logged
