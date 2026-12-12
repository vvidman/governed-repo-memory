from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

CONFIG = """\
version: 1
root: knowledge
categories:
  conventions:
    normative: true
    priority: 2
    triggers: [code]
  adr:
    normative: true
    priority: 1
  domain:
    normative: false
defaults:
  proposal_expiry_days: 30
  reconfirm_after_days: 100
agent_identities: ["*[bot]*", "*<agent@example.com>"]
"""


def entry(category: str, *, status: str | None = "approved", added: str = "2026-01-01",
          provenance: str = "human", extra: str = "", title: str = "Example") -> str:
    lines = [
        "---",
        f"title: {title}",
        f"category: {category}",
        "covers: [example]",
        f"provenance: {provenance}",
        "source: tester",
        f"added: {added}",
    ]
    if status:
        lines.append(f"status: {status}")
    if extra:
        lines.append(extra.rstrip("\n"))
    lines += ["---", "", f"# {title}", ""]
    return "\n".join(lines)


class Repo:
    def __init__(self, root: Path):
        self.root = root

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def git(self, *args: str, author: str | None = None) -> str:
        cmd = ["git"]
        if author:
            name, email = author.split(" <")
            cmd += ["-c", f"user.name={name}", "-c", f"user.email={email.rstrip('>')}"]
        result = subprocess.run(cmd + list(args), cwd=self.root, capture_output=True,
                                text=True, check=True)
        return result.stdout.strip()

    def commit(self, message: str, author: str = "Alice <alice@example.com>") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, author=author)
        return self.git("rev-parse", "HEAD")

    def config(self):
        from grm.config import load_config

        return load_config(self.root)


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    r = Repo(tmp_path)
    r.write("memory.config.yaml", CONFIG)
    for cat in ("conventions", "adr", "domain"):
        (tmp_path / "knowledge" / cat).mkdir(parents=True)
    return r


@pytest.fixture
def git_repo(repo: Repo) -> Repo:
    repo.git("init", "-q", "-b", "main")
    return repo
