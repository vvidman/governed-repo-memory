"""`grm triage`: evidence-based review assist for proposed normative entries.

For each entry awaiting approval, a configurable agent command searches the
code and returns a verdict with code locations. grm checks every cited location
and writes a report. It never changes an entry: approval stays a human act.

AI-agnostic: the agent is any command that reads the prompt on stdin and
prints one JSON object (see resources/triage-prompt.md).
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
from dataclasses import dataclass, field
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

from .config import Config
from .documents import Document

VERDICTS = ("contradicted", "supported", "no_evidence")
DEFAULT_TIMEOUT = 600


class TriageError(RuntimeError):
    pass


@dataclass
class Evidence:
    path: str
    line: int | None
    symbol: str | None
    note: str
    verified: bool

    @property
    def anchor(self) -> str:
        if self.symbol:
            return f"{self.path}#{self.symbol}"
        return f"{self.path}#L{self.line}" if self.line else self.path


@dataclass
class Result:
    doc: Document
    verdict: str  # one of VERDICTS, or "failed"
    summary: str = ""
    evidence: list[Evidence] = field(default_factory=list)
    problem: str = ""

    @property
    def verified(self) -> list[Evidence]:
        return [e for e in self.evidence if e.verified]


def agent_command(config: Config, override: str | None) -> tuple[list[str], int]:
    spec = (config.raw.get("triage") or {}) if isinstance(config.raw.get("triage"), dict) else {}
    command: Any = override if override is not None else spec.get("command")
    if not command:
        raise TriageError(
            "no agent command: set triage.command in memory.config.yaml or pass --command"
        )
    argv = shlex.split(command) if isinstance(command, str) else command
    if not isinstance(argv, list) or not all(isinstance(a, str) for a in argv) or not argv:
        raise TriageError("triage.command must be a string or a list of strings")
    timeout = spec.get("timeout_seconds", DEFAULT_TIMEOUT)
    if not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0:
        raise TriageError("triage.timeout_seconds must be a positive integer")
    return argv, timeout


def build_prompt(doc: Document) -> str:
    template = resources.files("grm").joinpath("resources", "triage-prompt.md").read_text(
        encoding="utf-8"
    )
    # The entry content goes in last, so that text inside it is never treated
    # as a placeholder.
    head, _, tail = template.partition("@@content@@")
    for key, value in (("path", doc.rel_path), ("category", doc.dir_category or ""),
                       ("title", str(doc.meta.get("title", "")))):
        head = head.replace(f"@@{key}@@", value)
    return head + doc.path.read_text(encoding="utf-8") + tail


def parse_reply(stdout: str) -> dict[str, Any]:
    """The JSON object from an agent reply, tolerating fences or surrounding text."""
    candidates = [stdout.strip()]
    candidates += re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", stdout, re.DOTALL)
    start, end = stdout.find("{"), stdout.rfind("}")
    if start != -1 and end > start:
        candidates.append(stdout[start:end + 1])
    for text in candidates:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise TriageError("agent reply is not a JSON object")


def verify_evidence(repo: Path, raw: Any) -> list[Evidence]:
    result = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            continue
        rel = item["path"].strip().lstrip("./")
        line = item.get("line") if isinstance(item.get("line"), int) else None
        symbol = item.get("symbol") if isinstance(item.get("symbol"), str) else None
        target = (repo / rel).resolve()
        verified = target.is_file() and target.is_relative_to(repo.resolve())
        if verified and line is not None:
            try:
                count = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
            except OSError:
                count = 0
            verified = 1 <= line <= count
        result.append(Evidence(rel, line, symbol or None, str(item.get("note", "")), verified))
    return result


def triage_one(config: Config, doc: Document, argv: list[str], timeout: int) -> Result:
    try:
        proc = subprocess.run(
            argv, input=build_prompt(doc), cwd=config.repo_root,
            capture_output=True, text=True, timeout=timeout, check=False,
        )
    except FileNotFoundError as exc:
        raise TriageError(f"agent command not found: {argv[0]}") from exc
    except subprocess.TimeoutExpired:
        return Result(doc, "failed", problem=f"agent timed out after {timeout}s")
    if proc.returncode != 0:
        return Result(doc, "failed",
                      problem=f"agent exited with {proc.returncode}: {proc.stderr.strip()[:300]}")
    try:
        data = parse_reply(proc.stdout)
    except TriageError as exc:
        return Result(doc, "failed", problem=str(exc))

    verdict = data.get("verdict")
    if verdict not in VERDICTS:
        return Result(doc, "failed", problem=f"unknown verdict {verdict!r}")
    result = Result(doc, verdict, summary=str(data.get("summary", "")).strip(),
                    evidence=verify_evidence(config.repo_root, data.get("evidence")))
    # A verdict about the code needs at least one location that really exists.
    if verdict != "no_evidence" and not result.verified:
        result.problem = f"agent said {verdict}, but none of its cited locations exist"
        result.verdict = "no_evidence"
    return result


def triage(config: Config, docs: list[Document], argv: list[str], timeout: int) -> list[Result]:
    return [triage_one(config, doc, argv, timeout) for doc in docs]


_SECTIONS = (
    ("contradicted", "Contradicted: review these first",
     "The code disagrees with the entry. Either the entry is wrong (edit or invalidate it) "
     "or the code is (keep the entry, fix the code)."),
    ("supported", "Supported",
     "The code follows the entry. Check the evidence, then approve in a batch."),
    ("no_evidence", "No evidence in the code",
     "Process rules or intentions the code cannot show. Decide on their own merit."),
    ("failed", "Not triaged", "The agent call failed; triage these by hand or run again."),
)


def render_report(results: list[Result], argv: list[str], today: date) -> str:
    counts = {key: sum(1 for r in results if r.verdict == key) for key, _, _ in _SECTIONS}
    lines = [
        f"# Triage report ({today.isoformat()})",
        "",
        f"Agent command: `{shlex.join(argv)}`. Entries: {len(results)} "
        f"(contradicted {counts['contradicted']}, supported {counts['supported']}, "
        f"no evidence {counts['no_evidence']}, not triaged {counts['failed']}).",
        "",
        "> This report approves nothing. Code shows how things are, not how they should be.",
        "> Approve with `grm approve <path> ...` after reading the evidence.",
    ]
    for key, heading, hint in _SECTIONS:
        group = [r for r in results if r.verdict == key]
        if not group:
            continue
        lines += ["", f"## {heading} ({len(group)})", "", hint]
        for r in group:
            lines += ["", f"### `{r.doc.rel_path}`: {r.doc.meta.get('title')}"]
            if r.summary:
                lines += ["", r.summary]
            if r.problem:
                lines += ["", f"_Note: {r.problem}_"]
            if r.evidence:
                lines.append("")
                for e in r.evidence:
                    where = f"{e.path}:{e.line}" if e.line else e.path
                    mark = "" if e.verified else " **(not found, ignored)**"
                    lines.append(f"- `{where}`{mark}: {e.note}")
            if key == "supported" and r.verified:
                anchors = ", ".join(e.anchor for e in r.verified)
                lines += ["", f"Suggested anchors (not written; anchors are not evaluated yet): `[{anchors}]`"]
    hint = approve_hint(results)
    if hint:
        lines += ["", "## Batch approval (after reading the evidence)", "", "```sh", hint, "```"]
    return "\n".join(lines) + "\n"


def approve_hint(results: list[Result]) -> str:
    supported = [r.doc.rel_path for r in results if r.verdict == "supported"]
    return ("grm approve " + " ".join(supported)) if supported else ""
