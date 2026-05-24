"""Lore Guard — pre-flight secret scanner.
Scans only newly-added lines in a diff before anything leaves the machine.
"""

import re
from dataclasses import dataclass
from typing import List

_PATTERNS = [
    ("AWS Access Key",    r'AKIA[0-9A-Z]{16}'),
    ("AWS Secret Key",    r'(?i)aws_secret[_a-z]*\s*[=:]\s*[\'"]?[A-Za-z0-9/+]{40}[\'"]?'),
    ("Generic API Key",   r'(?i)(api[_-]?key|apikey)\s*[=:]\s*[\'"][A-Za-z0-9\-_]{16,}[\'"]'),
    ("Generic Secret",    r'(?i)secret[_-]?key\s*[=:]\s*[\'"][A-Za-z0-9\-_!@#$%]{10,}[\'"]'),
    ("Password",          r'(?i)(password|passwd|pwd)\s*[=:]\s*[\'"][^\'"]{6,}[\'"]'),
    ("Database URL",      r'(?i)(postgres|mysql|mongodb|redis)://[^:]+:[^@\s]+@'),
    ("Private Key",       r'-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    ("JWT Token",         r'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]+'),
    ("Stripe Key",        r'sk_(live|test)_[A-Za-z0-9]{24,}'),
    ("GitHub Token",      r'gh[pousr]_[A-Za-z0-9]{36,}'),
    ("Bearer Token",      r'(?i)bearer\s+[A-Za-z0-9\-_\.]{20,}'),
    ("Generic Token",     r'(?i)(token|access_token)\s*[=:]\s*[\'"][A-Za-z0-9\-_\.]{20,}[\'"]'),
]


@dataclass
class SecretMatch:
    line_number: int
    line_preview: str   # First 80 chars, safe to show
    secret_type: str


def scan_diff(diff: str) -> List[SecretMatch]:
    """Return a list of secrets found in newly-added lines of a diff."""
    matches: List[SecretMatch] = []
    for i, line in enumerate(diff.splitlines(), 1):
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for secret_type, pattern in _PATTERNS:
            if re.search(pattern, line):
                matches.append(SecretMatch(
                    line_number=i,
                    line_preview=line[:80],
                    secret_type=secret_type,
                ))
                break
    return matches


def redact_diff(diff: str, matches: List[SecretMatch]) -> str:
    """Replace secret values with [REDACTED] in the diff string."""
    lines = diff.splitlines()
    matched = {m.line_number - 1 for m in matches}
    result = []
    for i, line in enumerate(lines):
        if i in matched:
            # Redact the value portion of key=value patterns
            redacted = re.sub(
                r'([=:]\s*[\'"]?)([A-Za-z0-9\-_/+@#$%!\.]{8,})([\'"]?)',
                r'\1[REDACTED]\3',
                line,
            )
            result.append(redacted)
        else:
            result.append(line)
    return "\n".join(result)
