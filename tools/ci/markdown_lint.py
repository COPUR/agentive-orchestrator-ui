"""Lightweight markdown lint for the specification documents (standard library only).

Checks every *.md file in the repository (hidden directories skipped):
  MD000  file is valid UTF-8 and not empty
  MD001  file starts with a level-1 heading
  MD002  exactly one level-1 heading
  MD003  ATX headings have a space after the hashes and are not empty
  MD004  heading levels increase by at most one
  MD005  fenced code blocks are closed
  MD006  no tab characters
  MD009  no trailing whitespace, except a two-space hard line break
  MD012  no more than one consecutive blank line
  MD047  file ends with a single newline
  MD052  relative links and images point to files that exist
Lines inside fenced code blocks are exempt from MD003, MD004, MD006, MD009 and MD012.
Exit 1 when any finding is reported or no markdown file is found.
"""
import os
import re
import sys

FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
HEADING = re.compile(r"^\s{0,3}(#{1,6})(.*)$")
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def md_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in sorted(filenames):
            if name.endswith(".md"):
                yield os.path.join(dirpath, name)


def lint_file(path: str):
    findings = []
    raw = open(path, "rb").read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return [("MD000", 0, "file is not valid UTF-8")]
    if not text.strip():
        return [("MD000", 0, "file is empty")]
    if not text.endswith("\n") or text.endswith("\n\n"):
        findings.append(("MD047", 0, "file must end with a single newline"))
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    base = os.path.dirname(path)
    in_fence = False
    fence_marker = ""
    fence_line = 0
    h1_count = 0
    prev_level = 0
    blank_run = 0
    first_content_seen = False
    for idx, line in enumerate(lines, start=1):
        m = FENCE.match(line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence, fence_marker, fence_line = True, marker, idx
            elif marker[0] == fence_marker[0] and len(marker) >= len(fence_marker):
                in_fence = False
            first_content_seen = True
            blank_run = 0
            continue
        if in_fence:
            continue
        if "\t" in line:
            findings.append(("MD006", idx, "tab character"))
        stripped = line.rstrip(" ")
        trailing = len(line) - len(stripped)
        if trailing and not (trailing == 2 and stripped):
            findings.append(("MD009", idx, "trailing whitespace"))
        if not line.strip():
            blank_run += 1
            if blank_run == 2:
                findings.append(("MD012", idx, "multiple consecutive blank lines"))
            continue
        blank_run = 0
        h = HEADING.match(line)
        if h:
            level = len(h.group(1))
            rest = h.group(2)
            if rest and not rest.startswith(" "):
                findings.append(("MD003", idx, "heading hashes must be followed by a space"))
            elif not rest.strip().strip("#").strip():
                findings.append(("MD003", idx, "empty heading"))
            if level == 1:
                h1_count += 1
                if not first_content_seen:
                    pass
            if not first_content_seen and level != 1:
                findings.append(("MD001", idx, "first content must be a level-1 heading"))
            if prev_level and level > prev_level + 1:
                findings.append(("MD004", idx, f"heading level jumps from {prev_level} to {level}"))
            prev_level = level
        elif not first_content_seen:
            findings.append(("MD001", idx, "first content must be a level-1 heading"))
        first_content_seen = True
        for target in LINK.findall(line):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                continue
            rel = target.split("#", 1)[0]
            if rel and not os.path.exists(os.path.normpath(os.path.join(base, rel))):
                findings.append(("MD052", idx, f"relative link target not found: {rel}"))
    if in_fence:
        findings.append(("MD005", fence_line, "fenced code block is not closed"))
    if h1_count == 0:
        findings.append(("MD002", 0, "no level-1 heading"))
    elif h1_count > 1:
        findings.append(("MD002", 0, f"{h1_count} level-1 headings"))
    return findings


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    files = list(md_files(root))
    if not files:
        print("no markdown files found")
        return 1
    total = 0
    for path in files:
        findings = lint_file(path)
        rel = os.path.relpath(path, root)
        if findings:
            for rule, line, msg in findings:
                print(f"FAIL {rel}:{line} {rule} {msg}")
            total += len(findings)
        else:
            print(f"ok   {rel}")
    print(f"markdown files: {len(files)}, findings: {total}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
