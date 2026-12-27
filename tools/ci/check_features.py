"""Run the orchestrator Gherkin acceptance lint over every features/*.feature file.

Exit 1 when no feature file is found or any file fails the lint.
"""
import glob
import sys

from gherkin_lint import lint


def main() -> int:
    files = sorted(glob.glob("features/*.feature"))
    if not files:
        print("no features/*.feature files found")
        return 1
    failing = 0
    scenarios = 0
    for path in files:
        with open(path, encoding="utf-8") as fh:
            result = lint(fh.read())
        scenarios += result["scenarios"]
        if result["ok"]:
            print(f"ok   {path} ({result['scenarios']} scenarios)")
        else:
            failing += 1
            print(f"FAIL {path}")
            for err in result["errors"]:
                print(f"     - {err}")
    print(f"feature files: {len(files)}, scenarios: {scenarios}, failing: {failing}")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
