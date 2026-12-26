@UC-AOUI-04 @AOUI-FS-04 @AOUI-F05 @phase2
Feature: Staged release governance, differential verification, and rollback lock
  In order to ship sustainable releases with human accountability and zero unrecoverable deployments
  As an owner or release manager
  I want hash-chained packages promoted through staged gates only when differential checks, adoption records, and rollback paths pass

  @ui @smoke
  Scenario: Owner promotes an eligible hash-chained release package after dry-run preview
    Given release package "REL-2026.12.1" for family "FAM-A" has green Gate B proofs, clean N-1 vs N reference comparison, recorded dependency adoption record, and verified rollback target "REL-2026.11.4"
    When an authenticated "owner" confirms promotion of "REL-2026.12.1" from "Staging" to "Limited Pilot" after reviewing the dry-run preview
    Then the orchestrator command API records a signed owner approval and advances "REL-2026.12.1" to "Limited Pilot"

  @ui @regression
  Scenario: Release promotion is blocked even for owner when rollback path is missing or a blocker is open
    Given release package "REL-2026.12.2" for family "FAM-A" lacks a verified rollback target or carries open blocker "FAM-A-09"
    When an authenticated "owner" views "REL-2026.12.2" in the release desk
    Then promotion controls are locked with reason "RELEASE_GATE_LOCKED" and any promotion API request is rejected and audited
