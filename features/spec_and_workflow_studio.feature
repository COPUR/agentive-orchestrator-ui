@UC-AOUI-05 @AOUI-FS-05 @AOUI-F06 @phase3
Feature: No-code specification and declarative workflow studio opening pull requests
  In order to evolve specifications and workflow policies without bypassing verification gates or breaking replay determinism
  As a release manager or owner
  I want studio edits limited to PRE-SEAT charters, Gherkin scenarios, and typed step templates that submit Gate A/B pull requests

  @ui @smoke
  Scenario: Studio composition of typed step templates opens a pull request without mutating active runs
    Given active workflow run "RUN-301" in family "FAM-A" is pinned to workflow definition version "v3"
    When an authenticated "release-manager" updates routing thresholds using approved step templates in the studio and submits the proposal
    Then a new pull request for definition version "v4" is opened awaiting Gate A and Gate B
    And active run "RUN-301" continues executing against pinned version "v3"

  @ui @regression
  Scenario: Studio blocks pull-request submission on deleted regression scenarios or anonymity leaks
    Given an authenticated "release-manager" edits a specification in the studio
    When the draft deletes an existing "@regression" scenario or introduces an internal hostname or personal identifier
    Then pre-submit lint blocks pull-request creation with violation codes "TEST_DELETION_FORBIDDEN" and "ZERO_LEAK_VIOLATION"
