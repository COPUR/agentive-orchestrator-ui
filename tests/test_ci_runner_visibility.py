"""Guardrail tests for visibility-based free-only CI runner selection (PLT-303)."""
from __future__ import annotations

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
FEATURE_FILE = ROOT / "features" / "ci_runner_by_repository_visibility.feature"

EXPECTED_PRIVATE_LABELS = ["self-hosted", "linux", "copur-free"]
EXPECTED_PUBLIC_RUNNER = "ubuntu-latest"
PAID_RUNNER_PATTERNS = (
    "ubuntu-latest-4-cores",
    "ubuntu-latest-8-cores",
    "ubuntu-latest-16-cores",
    "macos-",
    "windows-",
)


def _extract_runs_on_entries(workflow_text: str) -> list[str]:
    """Return every runs-on value declared in a GitHub Actions workflow."""
    entries: list[str] = []
    for raw_line in workflow_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"^runs-on\s*:\s*(.+)$", stripped)
        if match:
            entries.append(match.group(1).strip())
    return entries


def _evaluate_visibility_runs_on(expr_value: str, *, is_private: bool):
    """Evaluate a GitHub Actions visibility ternary expression for runs-on."""
    unquoted = expr_value.strip()
    if (unquoted.startswith('"') and unquoted.endswith('"')) or (
        unquoted.startswith("'") and unquoted.endswith("'")
    ):
        unquoted = unquoted[1:-1].strip()

    expr_match = re.fullmatch(r"\$\{\{\s*(.+?)\s*\}\}", unquoted)
    if not expr_match:
        raise AssertionError(
            f"runs-on must be a visibility-based GitHub Actions expression, got: {expr_value!r}"
        )
    expr = expr_match.group(1)

    # Support either:
    #   github.event.repository.private && fromJSON('[...]') || 'ubuntu-latest'
    # or:
    #   github.event.repository.visibility == 'public' && 'ubuntu-latest' || fromJSON('[...]')
    private_first = re.fullmatch(
        r"github\.event\.repository\.private\s*&&\s*(.+?)\s*\|\|\s*(.+)",
        expr,
    )
    if private_first:
        selected = private_first.group(1).strip() if is_private else private_first.group(2).strip()
        return _parse_actions_literal(selected)

    public_first = re.fullmatch(
        r"github\.event\.repository\.visibility\s*==\s*['\"]public['\"]\s*&&\s*(.+?)\s*\|\|\s*(.+)",
        expr,
    )
    if public_first:
        selected = public_first.group(1).strip() if not is_private else public_first.group(2).strip()
        return _parse_actions_literal(selected)

    raise AssertionError(f"Unsupported visibility runs-on expression: {expr!r}")


def _parse_actions_literal(token: str):
    """Parse a GitHub Actions string literal or fromJSON('...') expression."""
    from_json = re.fullmatch(r"fromJSON\(\s*'([^']+)'\s*\)", token)
    if from_json:
        return json.loads(from_json.group(1))
    from_json_dq = re.fullmatch(r'fromJSON\(\s*"([^"]+)"\s*\)', token)
    if from_json_dq:
        return json.loads(from_json_dq.group(1).replace('\\"', '"'))
    if (token.startswith("'") and token.endswith("'")) or (
        token.startswith('"') and token.endswith('"')
    ):
        return token[1:-1]
    raise AssertionError(f"Unsupported GitHub Actions literal: {token!r}")


class TestCiRunnerByRepositoryVisibility(unittest.TestCase):
    def setUp(self) -> None:
        self.workflow_text = CI_WORKFLOW.read_text(encoding="utf-8")
        self.runs_on_entries = _extract_runs_on_entries(self.workflow_text)

    def test_feature_file_exists_and_declares_required_scenarios(self) -> None:
        self.assertTrue(FEATURE_FILE.is_file(), f"Missing feature file: {FEATURE_FILE}")
        text = FEATURE_FILE.read_text(encoding="utf-8")
        for tag in ("@PLT-303", "@UC-AOUI-08", "@AOUI-FS-07", "@AOUI-F11"):
            self.assertIn(tag, text)
        scenarios = [line.strip() for line in text.splitlines() if line.strip().startswith("Scenario:")]
        self.assertEqual(len(scenarios), 3)

    def test_no_hardcoded_self_hosted_or_paid_runner_remains(self) -> None:
        self.assertEqual(len(self.runs_on_entries), 1, "Expected exactly 1 CI job in ci.yml")
        entry = self.runs_on_entries[0]
        self.assertTrue(
            entry.startswith("${{") or entry.startswith('"${{') or entry.startswith("'${{"),
            f"Hard-coded runs-on entry must be replaced by a visibility expression: {entry!r}",
        )
        lowered = entry.lower()
        for paid in PAID_RUNNER_PATTERNS:
            self.assertNotIn(paid, lowered, f"Paid runner pattern {paid!r} is forbidden")

    def test_public_repository_resolves_to_free_ubuntu_latest(self) -> None:
        self.assertEqual(len(self.runs_on_entries), 1)
        resolved = _evaluate_visibility_runs_on(self.runs_on_entries[0], is_private=False)
        self.assertEqual(resolved, EXPECTED_PUBLIC_RUNNER)

    def test_private_repository_restores_free_self_hosted_runner(self) -> None:
        self.assertEqual(len(self.runs_on_entries), 1)
        resolved = _evaluate_visibility_runs_on(self.runs_on_entries[0], is_private=True)
        self.assertEqual(resolved, EXPECTED_PRIVATE_LABELS)

    def test_existing_spec_lint_job_and_gates_remain_intact(self) -> None:
        self.assertIn("spec-lint:", self.workflow_text)
        self.assertIn("permissions:\n  contents: read", self.workflow_text)
        self.assertIn("sha256sum -c <<'SUMS'", self.workflow_text)
        self.assertIn("tools/ci/check_features.py", self.workflow_text)
        self.assertIn("tools/ci/markdown_lint.py", self.workflow_text)


if __name__ == "__main__":
    unittest.main()
