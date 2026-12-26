@UC-AOUI-02 @AOUI-FS-02 @AOUI-F03 @phase1
Feature: Run ledger, gate evidence drawer, and read-only learning returns
  In order to verify durable workflow runs from requirement to merge proof without inspecting raw engine events
  As an owner, release manager, or viewer
  I want runs projected as domain milestones with recorded Gate A/B proofs, blocker locks, and read-only learning returns

  @ui @smoke
  Scenario: Eligible card displays domain milestones, full lineage, and green Gate B proof
    Given card "FAM-A-12" with pull request "PR-112" in family "FAM-A" completed all durable workflow steps
    And "PR-112" recorded 91% bundle coverage, 88% minimum module coverage, 28 passed scenarios, 0 skipped, 0 deleted, clean zero-leak scan, and 0 open blockers
    When a "viewer" selects card "FAM-A-12" in the run ledger
    Then milestones "Card -> Chief Role -> Gate A: PASS -> TDD Ratchet: PASS -> Gate B: PASS" are displayed
    And the evidence drawer traces charter, specification "@UC-AOUI-02", card "FAM-A-12", run, and "PR-112" as "ELIGIBLE"

  @ui @regression
  Scenario: Open blocker keeps Gate B red and ineligible despite passing test coverage
    Given card "FAM-A-14" with pull request "PR-114" in family "FAM-A" recorded 92% bundle coverage, 89% minimum module coverage, and 0 skipped tests
    And card "FAM-A-14" has open blocker "FAM-A-09"
    When a "release-manager" selects card "FAM-A-14" in the run ledger
    Then "FAM-A-14" displays "Gate B: RED / BLOCKED" and status "INELIGIBLE"
    And the evidence drawer lists blocking reason "Open blocker FAM-A-09"

  @ui @regression
  Scenario: Skipped or weakened scenario fails Gate B
    Given card "FAM-A-16" with pull request "PR-116" in family "FAM-A" recorded 90% bundle coverage and 1 skipped regression scenario
    When a "viewer" inspects Gate B evidence for "FAM-A-16"
    Then "FAM-A-16" displays "Gate B: RED / BLOCKED" with reason "Skipped or weakened test detected (1 skipped)"

  @ui @regression
  Scenario: Tripped Gate A breaker and learning return appear read-only with translated cause
    Given workflow run "RUN-209" in family "FAM-A" tripped the platform Gate A breaker for a missing card specification
    And a learning return targeting "Intention / Spec" was recorded for "RUN-209"
    When a "viewer" opens the learning-returns filter in the run ledger
    Then "RUN-209" displays breaker state "HALTED (0 retries remaining)", translated cause "MISSING_CARD_SPEC", and target stage "Intention / Spec" in read-only mode
