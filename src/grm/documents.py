"""Memory entries: front matter parsing and schema checks.

Every memory entry is a Markdown file with YAML front matter. The front matter
is the single source of metadata; indexes are generated from it.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

from .config import Config

PROVENANCE_VALUES = ("human", "agent", "machine", "generated")
STATUS_VALUES = ("proposed", "approved")

REQUIRED_KEYS = ("title", "category", "provenance", "source", "added", "covers")
OPTIONAL_KEYS = (
    "status",
    "reconfirmed",
    "reconfirm_after_days",
    "invalid_from",
    "superseded_by",
    # Reserved for later versions (code anchors, hash-based staleness).
    "anchors",
)
KNOWN_KEYS = frozenset(REQUIRED_KEYS + OPTIONAL_KEYS)

_FRONT_MATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)


class FrontMatterError(ValueError):
    pass


def split_front_matter(text: str) -> tuple[dict[str, Any], str]:
    match = _FRONT_MATTER.match(text)
    if not match:
        raise FrontMatterError("missing YAML front matter (file must start with '---')")
    try:
        data = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise FrontMatterError(f"front matter is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise FrontMatterError("front matter must be a mapping")
    return data, text[match.end():]


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value.strip())
    raise ValueError(f"not a date: {value!r}")


@dataclass
class Document:
    path: Path
    rel_path: str
    dir_category: str | None
    meta: dict[str, Any]
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    # Normalised fields, filled by `check_schema`.
    added: date | None = None
    reconfirmed: date | None = None
    invalid_from: date | None = None
    reconfirm_after_days: int | None = None

    @property
    def category(self) -> str | None:
        value = self.meta.get("category")
        return value if isinstance(value, str) else None

    @property
    def status(self) -> str | None:
        return self.meta.get("status")

    @property
    def has_anchors(self) -> bool:
        return bool(self.meta.get("anchors"))

    def is_invalid(self, today: date) -> bool:
        return self.invalid_from is not None and self.invalid_from <= today

    def reconfirm_due(self, config: Config) -> date | None:
        """Date after which an unanchored normative entry counts as uncertain."""
        cat = config.categories.get(self.dir_category or "")
        if not cat or not cat.normative or self.has_anchors:
            return None
        base = self.reconfirmed or self.added
        if base is None:
            return None
        days = self.reconfirm_after_days or config.reconfirm_after_days
        return base + timedelta(days=days)

    def is_uncertain(self, config: Config, today: date) -> bool:
        due = self.reconfirm_due(config)
        return due is not None and today > due


def load_document(path: Path, config: Config) -> Document:
    rel = path.relative_to(config.repo_root).as_posix()
    parts = path.relative_to(config.memory_dir).parts
    dir_category = parts[0] if len(parts) > 1 else None
    try:
        meta, _ = split_front_matter(path.read_text(encoding="utf-8"))
    except (FrontMatterError, UnicodeDecodeError) as exc:
        doc = Document(path=path, rel_path=rel, dir_category=dir_category, meta={})
        doc.errors.append(str(exc))
        return doc
    doc = Document(path=path, rel_path=rel, dir_category=dir_category, meta=meta)
    check_schema(doc, config)
    return doc


def check_schema(doc: Document, config: Config) -> None:
    meta = doc.meta
    err = doc.errors.append
    warn = doc.warnings.append

    for key in REQUIRED_KEYS:
        if key not in meta or meta[key] in (None, "", []):
            err(f"missing required key '{key}'")
    for key in sorted(set(meta) - KNOWN_KEYS - config.extra_keys):
        warn(f"unknown key '{key}'")

    category = config.categories.get(doc.dir_category or "")
    if category is None:
        err(f"not inside a configured category folder of '{config.root}/'")
    elif meta.get("category") not in (None, category.name):
        err(f"category '{meta.get('category')}' does not match folder '{category.name}'")

    if "provenance" in meta and meta["provenance"] not in PROVENANCE_VALUES:
        err(f"provenance must be one of {', '.join(PROVENANCE_VALUES)}")
    covers = meta.get("covers")
    if covers is not None and (
        not isinstance(covers, list) or not all(isinstance(c, str) for c in covers)
    ):
        err("covers must be a list of keywords")

    status = meta.get("status")
    if status is not None and status not in STATUS_VALUES:
        err(f"status must be one of {', '.join(STATUS_VALUES)}")

    for key in ("added", "reconfirmed", "invalid_from"):
        try:
            setattr(doc, key, _as_date(meta.get(key)))
        except ValueError:
            err(f"'{key}' must be a date in YYYY-MM-DD form")

    days = meta.get("reconfirm_after_days")
    if days is not None:
        if isinstance(days, int) and not isinstance(days, bool) and days > 0:
            doc.reconfirm_after_days = days
        else:
            err("reconfirm_after_days must be a positive integer")

    superseded_by = meta.get("superseded_by")
    if superseded_by is not None:
        if doc.invalid_from is None:
            err("superseded_by requires invalid_from")
        if not (config.repo_root / str(superseded_by)).is_file():
            err(f"superseded_by points to '{superseded_by}', which does not exist")

    if meta.get("anchors") is not None:
        warn("anchors are reserved and not evaluated in this version")

    if category is not None and category.normative and status is None:
        err("normative entries need a status (proposed or approved)")


def iter_memory_files(config: Config) -> list[Path]:
    """Markdown files that must be memory entries.

    Excluded: README.md, anything whose path has a part starting with `_`
    (templates, staging folders such as `_pending/`) or `.`, and the `ignore`
    globs of the configuration (matched against the path inside the memory folder).
    """
    if not config.memory_dir.is_dir():
        return []
    result = []
    for p in config.memory_dir.rglob("*.md"):
        rel = p.relative_to(config.memory_dir)
        if p.name == "README.md" or any(part.startswith(("_", ".")) for part in rel.parts):
            continue
        if any(fnmatch.fnmatchcase(rel.as_posix(), g) for g in config.ignore):
            continue
        result.append(p)
    return sorted(result)


def load_all(config: Config) -> list[Document]:
    return [load_document(p, config) for p in iter_memory_files(config)]


def insert_front_matter_line(text: str, line: str) -> str:
    """Append `line` at the end of the front matter block, keeping the rest intact."""
    match = _FRONT_MATTER.match(text)
    if not match:
        raise FrontMatterError("missing YAML front matter")
    body_end = match.end(1)
    newline = "\r\n" if "\r\n" in match.group(0) else "\n"
    return text[:body_end] + newline + line + text[body_end:]


def set_status(text: str, status: str) -> str:
    """Set `status:` in the front matter, replacing an existing value."""
    match = _FRONT_MATTER.match(text)
    if not match:
        raise FrontMatterError("missing YAML front matter")
    fm = match.group(1)
    if re.search(r"(?m)^status:", fm):
        new_fm = re.sub(r"(?m)^status:.*$", f"status: {status}", fm, count=1)
        return text[: match.start(1)] + new_fm + text[match.end(1):]
    return insert_front_matter_line(text, f"status: {status}")
