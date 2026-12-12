"""Reference binding: GitHub-specific static checks.

Only checks what can be seen in the repository. Whether the branch ruleset
actually requires code-owner review and the status check is a platform setting
that the repository cannot prove about itself; see bindings/github/README.md.
"""

from __future__ import annotations

from ..config import CONFIG_FILE, Config
from ..validate import Report

CODEOWNERS_LOCATIONS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")


def _covers(pattern: str, path: str) -> bool:
    """Simplified CODEOWNERS matching, enough for directory and file rules."""
    if pattern in ("*", "/*", "**", "/**"):
        return True
    pattern = pattern.lstrip("/")
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if pattern.endswith("/**"):
        return path.startswith(pattern[:-2])
    return path == pattern or path.startswith(pattern + "/")


def check_codeowners(config: Config) -> Report:
    report = Report()
    location = next(
        (loc for loc in CODEOWNERS_LOCATIONS if (config.repo_root / loc).is_file()), None
    )
    if location is None:
        report.errors.append(
            "no CODEOWNERS file: normative areas have no designated human approvers"
        )
        return report

    rules: list[tuple[str, list[str]]] = []
    for raw in (config.repo_root / location).read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            pattern, *owners = line.split()
            rules.append((pattern, owners))

    required = list(config.normative_prefixes())
    required += [
        "AGENTS.md",
        f"{config.root}/{CONFIG_FILE}",
        location,
        ".github/workflows/grm.yml",
    ]
    placeholders = []
    for path in required:
        # Last matching rule wins, as on GitHub.
        owners = None
        for pattern, rule_owners in rules:
            if _covers(pattern, path):
                owners = rule_owners
        if not owners:
            report.errors.append(f"{location}: no owner for '{path}'")
        elif any(o.startswith("@OWNER") or o == "@your-handle" for o in owners):
            placeholders.append(path)
    if placeholders:
        report.warnings.append(
            f"{location}: placeholder owner for {len(placeholders)} protected path(s); "
            "replace @your-handle with real approvers"
        )
    return report
