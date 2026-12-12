"""Reference binding: change-control checks over a git commit range.

The model needs an atomic change unit with metadata and an immutable history
(capabilities 1 and 2). In git these are commits; this module reads them.
These checks are defence in depth. The gate itself is the server-side required
human review (capability 5), which a client-side check cannot replace.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..config import Config
from ..validate import Report

_SETS_APPROVED = re.compile(r"""^\+\s*status:\s*["']?approved["']?\s*(#.*)?$""")
_REMOVES_INVALIDATION = re.compile(r"^-\s*invalid_from:")


class GitError(RuntimeError):
    pass


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


@dataclass(frozen=True)
class Commit:
    sha: str
    author: str  # "Name <email>"


def commits_in_range(repo: Path, base: str, head: str) -> list[Commit]:
    out = _git(repo, "log", "--no-merges", "--format=%H%x1f%an <%ae>", f"{base}..{head}")
    commits = []
    for line in out.splitlines():
        sha, _, author = line.partition("\x1f")
        commits.append(Commit(sha=sha, author=author))
    return commits


def is_agent(author: str, patterns: tuple[str, ...]) -> bool:
    """Match "Name <email>" against patterns where only `*` is a wildcard
    (so "[bot]" is literal, unlike in fnmatch)."""
    return any(
        re.fullmatch(".*".join(re.escape(part) for part in p.split("*")), author, re.IGNORECASE)
        for p in patterns
    )


def check_change_control(config: Config, base: str, head: str) -> Report:
    """Checks for a proposed change (e.g. a pull request) from `base` to `head`."""
    repo = config.repo_root
    report = Report()

    # 1. Invalidation instead of deletion: normative entries never disappear.
    status = _git(repo, "diff", "--name-status", "-M", f"{base}...{head}")
    for line in status.splitlines():
        fields = line.split("\t")
        kind = fields[0]
        if kind == "D" and _is_entry(config, fields[1]):
            report.errors.append(
                f"{fields[1]}: normative entries are not deleted; set invalid_from "
                "(and superseded_by, if replaced) instead"
            )
        elif kind.startswith("R") and _is_entry(config, fields[1]) and not config.is_normative_path(
            fields[2]
        ):
            report.errors.append(
                f"{fields[1]} -> {fields[2]}: moving an entry out of a normative category "
                "removes it from change control; invalidate it instead"
            )

    # 2. Agents propose, humans approve.
    normative_paths = [p.rstrip("/") for p in config.normative_prefixes()]
    for commit in commits_in_range(repo, base, head):
        if not is_agent(commit.author, config.agent_identities):
            continue
        diff = _git(repo, "show", "--format=", "-U0", commit.sha, "--", *normative_paths)
        current = None
        for line in diff.splitlines():
            if line.startswith("+++ "):
                current = line[6:] if line.startswith("+++ b/") else line[4:]
                continue
            if line.startswith("--- "):
                continue
            if _SETS_APPROVED.match(line):
                report.errors.append(
                    f"{current}: commit {commit.sha[:10]} by agent identity "
                    f"'{commit.author}' sets status: approved; only a human approver may"
                )
            elif _REMOVES_INVALIDATION.match(line):
                report.errors.append(
                    f"{current}: commit {commit.sha[:10]} by agent identity "
                    f"'{commit.author}' removes invalid_from; only a human approver may"
                )
    return report


def _is_entry(config: Config, rel_path: str) -> bool:
    name = rel_path.rsplit("/", 1)[-1]
    return (
        config.is_normative_path(rel_path)
        and name.endswith(".md")
        and name != "README.md"
        and not name.startswith("_")
    )
