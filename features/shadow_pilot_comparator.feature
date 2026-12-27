@UC-AOUI-06 @AOUI-FS-06 @AOUI-F07 @phase4
Feature: Pilot family shadow-mode comparator and staged trust cutover
  In order to earn operational trust empirically before enabling live workflow changes
  As an owner
  I want pilot family shadow runs compared silently against actual outcomes before promoting trust posture

  @ui @smoke
  Scenario: Owner advances pilot family from shadow to advisory after clean parity comparison
    Given pilot family "FAM-A" completed 20 shadow evaluation runs with 100% gate-verdict agreement against actual human-governed outcomes
    When an authenticated "owner" signs trust-posture promotion for family "FAM-A" from "SHADOW" to "ADVISORY"
    Then family "FAM-A" displays trust posture "ADVISORY" with a signed RACI audit record

  @ui @regression
  Scenario: Asymmetric gate divergence in shadow mode blocks promotion to live posture
    Given pilot family "FAM-A" recorded 1 shadow run that recommended approval while actual Gate B remained "RED / BLOCKED"
    When an authenticated "owner" inspects cutover eligibility for family "FAM-A"
    Then live cutover is locked with reason "SHADOW_FALSE_APPROVAL_DETECTED"
