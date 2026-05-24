"""Diff computation and significance classification."""

import difflib
import re
from dataclasses import dataclass

# Patterns that indicate a structurally significant change
_STRUCTURAL = [
    (r'^\+\s*(def |async def |class )',       "new function/class added"),
    (r'^\-\s*(def |async def |class )',       "function/class removed"),
    (r'^\+\s*(import |from .+ import)',       "import added"),
    (r'^\-\s*(import |from .+ import)',       "import removed"),
    (r'^\+.*\b(raise |throw |Exception|Error)\b', "error handling added"),
    (r'^\+\s*return ',                        "return statement added"),
    (r'^\+.*[A-Z_]{3,}\s*=',                 "constant/config added"),
    (r'^\-.*[A-Z_]{3,}\s*=',                 "constant/config removed"),
    (r'^\+\s*(try:|except |finally:)',        "try/except block added"),
]

# A line is trivial if it's only whitespace or a comment
_TRIVIAL = re.compile(r'^[+-]\s*(#.*|//.*|/\*.*|\*.*|""".*|\'\'\'.*|\s*)$')


@dataclass
class DiffResult:
    diff: str
    is_significant: bool
    reason: str
    added: int
    removed: int


def compute_diff(old: str, new: str, filename: str) -> DiffResult:
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)

    diff_lines = list(difflib.unified_diff(
        old_lines, new_lines,
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        lineterm="",
    ))

    if not diff_lines:
        return DiffResult("", False, "no changes", 0, 0)

    diff_str = "\n".join(diff_lines)

    changed = [l for l in diff_lines if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))]
    added   = sum(1 for l in changed if l.startswith("+"))
    removed = sum(1 for l in changed if l.startswith("-"))

    # All trivial?
    if all(_TRIVIAL.match(l) for l in changed) and len(changed) < 5:
        return DiffResult(diff_str, False, "whitespace/comment only", added, removed)

    # Structural match?
    for pattern, reason in _STRUCTURAL:
        for line in diff_lines:
            if re.search(pattern, line):
                return DiffResult(diff_str, True, reason, added, removed)

    # Volume threshold
    if added + removed >= 8:
        return DiffResult(diff_str, True, f"{added + removed} lines changed", added, removed)

    return DiffResult(diff_str, False, "minor change", added, removed)
