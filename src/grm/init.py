"""`grm init`: install governed memory into a host repository.

Principles:
- Never overwrite a file the tool did not create. Existing files are either left
  alone or extended with a marked block that later runs update in place.
- Idempotent: a second run changes nothing.
- `--dry-run` shows the plan without writing.

Two layouts are recognised:
- **fresh**: no memory yet; a `<root>/` folder is scaffolded.
- **ckb**: a repository built from contributor-knowledge-base-templates
  (`docs/index.yaml` with categories). It is adopted in place: the categories
  are kept, metadata moves from the indexes into front matter, and the old
  `inferred / reviewed / verified` status informs provenance; every normative
  document starts as `status: proposed` (fail-closed) until a human approves it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from . import __version__
from .config import CONFIG_FILE, CURRENT_SCHEMA, ConfigError, find_memory_dir, load_config
from .documents import FrontMatterError, load_all, split_front_matter
from .index import build_indexes

MD_BEGIN, MD_END = "<!-- grm:begin (managed by grm init; edit outside this block) -->", "<!-- grm:end -->"
HASH_BEGIN, HASH_END = "# grm:begin (managed by grm init; edit outside this block)", "# grm:end"
_MD_BLOCK = re.compile(r"<!-- grm:begin[^\n]*-->.*?<!-- grm:end -->", re.DOTALL)
_HASH_BLOCK = re.compile(r"^# grm:begin[^\n]*\n.*?^# grm:end$", re.DOTALL | re.MULTILINE)

CODEOWNERS_LOCATIONS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
PLACEHOLDER_OWNER = "@your-handle"

#: Default categories of a fresh install: (normative, description, triggers).
DEFAULT_CATEGORIES: dict[str, tuple[bool, str, list[str]]] = {
    "adr": (True, "Architecture decision records. Authoritative for structural decisions.",
            ["architecture", "decision", "pattern", "structure", "why", "approach"]),
    "rules": (True, "Business and domain rules that code must obey.",
              ["rule", "invariant", "business logic", "validation", "policy"]),
    "architecture": (True, "Design principles and how they apply in this repository.",
                     ["principle", "design", "layer", "dependency", "boundary"]),
    "conventions": (True, "Coding, naming, testing and writing conventions.",
                    ["code", "style", "lint", "format", "naming", "test", "convention"]),
    "domain": (False, "Domain concepts and context (descriptive; rules go to `rules`).",
               ["feature", "entity", "concept", "domain", "glossary"]),
    "toolchain": (False, "Build, CI and tooling how-tos.",
                  ["build", "deploy", "ci", "pipeline", "tooling", "setup"]),
    "specs": (False, "Feature specifications, consumed during implementation only.",
              ["spec", "requirement", "scope", "implement"]),
}

#: Categories that prescribe behaviour when adopting a ckb repository.
CKB_NORMATIVE = ("adr", "rules", "architecture", "conventions")
#: Front matter keys used by contributor-knowledge-base-templates, kept as-is.
CKB_EXTRA_KEYS = ["topic", "last_updated", "applies_to", "status_by", "status_date"]


@dataclass
class Change:
    path: str
    action: str  # create | update | append | regenerate | skip
    note: str = ""
    content: str | None = None


@dataclass
class Plan:
    layout: str
    root: str
    changes: list[Change] = field(default_factory=list)
    mappings: list[str] = field(default_factory=list)

    def add(self, path: str, action: str, note: str = "", content: str | None = None) -> None:
        self.changes.append(Change(path, action, note, content))


def _resource(name: str) -> str:
    return resources.files("grm").joinpath("resources", name).read_text(encoding="utf-8")


def _fill(text: str, **values: str) -> str:
    for key, value in values.items():
        text = text.replace(f"@@{key}@@", value)
    leftover = re.search(r"@@[a-z_]+@@", text)
    if leftover:
        raise ValueError(f"unfilled placeholder {leftover.group(0)}")
    return text


def detect_layout(repo: Path) -> str:
    index = repo / "docs" / "index.yaml"
    if index.is_file():
        try:
            data = yaml.safe_load(index.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            return "fresh"
        cats = data.get("categories") if isinstance(data, dict) else None
        if isinstance(cats, dict) and all(isinstance(v, dict) and "index" in v for v in cats.values()):
            return "ckb"
    return "fresh"


# --- blocks in existing files -------------------------------------------------

def upsert_block(existing: str | None, body: str, *, markdown: bool) -> str:
    begin, end = (MD_BEGIN, MD_END) if markdown else (HASH_BEGIN, HASH_END)
    block = f"{begin}\n{body.rstrip()}\n{end}"
    pattern = _MD_BLOCK if markdown else _HASH_BLOCK
    if existing is None or not existing.strip():
        return block + "\n"
    if pattern.search(existing):
        return pattern.sub(lambda _: block, existing, count=1)
    return existing.rstrip("\n") + "\n\n" + block + "\n"


def _plan_file(plan: Plan, repo: Path, rel: str, new_text: str, note: str = "") -> None:
    path = repo / rel
    if not path.exists():
        plan.add(rel, "create", note, new_text)
    elif path.read_text(encoding="utf-8") != new_text:
        plan.add(rel, "update", note, new_text)


def _plan_create_only(plan: Plan, repo: Path, rel: str, text: str, note: str = "") -> None:
    if (repo / rel).exists():
        plan.add(rel, "skip", "exists; left unchanged")
    else:
        plan.add(rel, "create", note, text)


# --- configuration ------------------------------------------------------------

def render_config(categories: dict[str, dict[str, Any]], extra: dict[str, Any] | None = None) -> str:
    data: dict[str, Any] = {"schema": CURRENT_SCHEMA, "categories": categories}
    data["defaults"] = {"proposal_expiry_days": 30, "reconfirm_after_days": 182}
    data["agent_identities"] = ["*[bot]*"]
    data["proposal_label"] = "memory-proposal"
    data.update(extra or {})
    header = (
        "# Governed repo memory configuration. Reference: docs/COMPATIBILITY.md and\n"
        "# https://github.com/vvidman/governed-repo-memory\n"
        "# normative: true -> instructions under change control; false -> data.\n"
        "# priority resolves conflicts between normative categories (lower wins).\n"
        "# agent_identities: commit authors (\"Name <email>\", only * is a wildcard)\n"
        "# that may not set status: approved or remove invalid_from.\n"
    )
    return header + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100)


def _fresh_categories() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    priority = 0
    for name, (normative, description, triggers) in DEFAULT_CATEGORIES.items():
        spec: dict[str, Any] = {"normative": normative}
        if normative:
            priority += 1
            spec["priority"] = priority
        spec["description"] = description
        spec["triggers"] = triggers
        out[name] = spec
    return out


def _ckb_categories(repo: Path) -> dict[str, dict[str, Any]]:
    data = yaml.safe_load((repo / "docs" / "index.yaml").read_text(encoding="utf-8")) or {}
    order = [c for c in data.get("conflict_priority", [])
             if c in CKB_NORMATIVE and c in data["categories"]]
    out: dict[str, dict[str, Any]] = {}
    for name, spec in data["categories"].items():
        normative = name in CKB_NORMATIVE
        entry: dict[str, Any] = {"normative": normative}
        if normative:
            entry["priority"] = (order.index(name) + 1) if name in order else len(order) + 1
        default = DEFAULT_CATEGORIES.get(name)
        entry["description"] = default[1] if default else ""
        entry["triggers"] = list(spec.get("triggers") or [])
        out[name] = entry
    return out


# --- ckb adoption: metadata into front matter ---------------------------------

def _ckb_index_entries(repo: Path) -> dict[str, dict[str, Any]]:
    """path -> index entry, from every docs/**/index.yaml (stack partitions included)."""
    entries: dict[str, dict[str, Any]] = {}
    for index in sorted((repo / "docs").rglob("index.yaml")):
        try:
            data = yaml.safe_load(index.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        for doc in (data.get("documents") or []) if isinstance(data, dict) else []:
            if isinstance(doc, dict) and doc.get("path"):
                entries[str(doc["path"]).lstrip("./")] = doc
    return entries


def _first_heading(body: str) -> str | None:
    match = re.search(r"^#\s+(.+?)\s*$", body, re.MULTILINE)
    return match.group(1) if match else None


def _is_placeholder(value: Any) -> bool:
    text = str(value or "")
    return not text or "TODO" in text or "YYYY" in text or text.startswith("[")


def ckb_front_matter(rel: str, text: str, entry: dict[str, Any], category: str,
                     normative: bool, today: date) -> tuple[dict[str, Any], str]:
    """Missing front matter keys for one ckb document, and a one-line mapping note.

    Fail-closed: every normative document becomes `status: proposed`, whatever
    its old status. A human approves each one in review. The old status only
    informs provenance.
    """
    try:
        meta, body = split_front_matter(text)
    except FrontMatterError:
        meta, body = {}, text

    old_status = entry.get("status") or meta.get("status")
    add: dict[str, Any] = {}
    if "title" not in meta:
        topic = meta.get("topic")
        add["title"] = topic if not _is_placeholder(topic) else (
            _first_heading(body) or Path(rel).stem.replace("-", " ").capitalize())
    if "category" not in meta:
        add["category"] = category
    if "covers" not in meta:
        covers = entry.get("covers") or meta.get("applies_to")
        add["covers"] = [c for c in (covers or []) if not _is_placeholder(c)] or [Path(rel).stem]

    if old_status == "inferred":
        provenance = "machine" if "codebase-map" in rel else "generated"
    elif old_status == "reviewed":  # promoted AI draft
        provenance = "generated"
    else:  # verified, or hand-written without status
        provenance = "human"
    if "provenance" not in meta:
        add["provenance"] = provenance
    if "source" not in meta:
        by = entry.get("status_by") or meta.get("status_by")
        add["source"] = str(by) if by else "adopted from contributor knowledge base"
    if "added" not in meta:
        for candidate in (entry.get("status_date"), meta.get("status_date"), meta.get("last_updated")):
            if not _is_placeholder(candidate):
                try:
                    add["added"] = date.fromisoformat(str(candidate)).isoformat()
                    break
                except ValueError:
                    pass
        else:
            add["added"] = today.isoformat()
    if normative and meta.get("status") not in ("proposed", "approved"):
        add["status"] = "proposed"

    note = (f"{rel}: status {old_status or '(none)'} -> provenance {meta.get('provenance', provenance)}"
            + (f", status {add.get('status', meta.get('status'))}" if normative else ""))
    return add, note


def apply_front_matter(text: str, add: dict[str, Any]) -> str:
    """Add keys to the front matter (creating it if needed). Existing lines are kept;
    a non-model `status:` value (e.g. `reviewed`) is replaced."""
    if not add:
        return text
    lines = yaml.safe_dump(add, sort_keys=False, allow_unicode=True, width=1000).rstrip("\n")
    match = re.match(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(\r?\n|\Z)", text, re.DOTALL)
    if not match:
        return f"---\n{lines}\n---\n\n{text}"
    fm = match.group(1)
    if "status" in add:
        fm = re.sub(r"(?m)^status:.*$\n?", "", fm).rstrip("\n")
    return f"---\n{fm}\n{lines}\n---{match.group(2)}{text[match.end():]}"


# --- planning -------------------------------------------------------------------

def build_plan(repo: Path, *, root: str | None, layout: str, owners: list[str],
               version: str, default_branch: str,
               today: date | None = None) -> Plan:
    repo = repo.resolve()
    today = today or date.today()
    layout = detect_layout(repo) if layout == "auto" else layout
    if root is None:
        try:  # already installed: keep the existing memory folder
            root = find_memory_dir(repo).relative_to(repo).as_posix()
        except ConfigError:
            root = "docs" if layout == "ckb" else "knowledge"
    plan = Plan(layout=layout, root=root)
    memory = repo / root
    owners_text = " ".join(owners) if owners else PLACEHOLDER_OWNER

    # 1. Configuration (created once; afterwards it belongs to the host).
    config_rel = f"{root}/{CONFIG_FILE}"
    if layout == "ckb":
        categories = _ckb_categories(repo)
        config_text = render_config(categories, {"extra_keys": CKB_EXTRA_KEYS})
    else:
        categories = _fresh_categories()
        config_text = render_config(categories)
    if (repo / config_rel).exists():
        plan.add(config_rel, "skip", "exists; left unchanged")
        existing = yaml.safe_load((repo / config_rel).read_text(encoding="utf-8")) or {}
        categories = existing.get("categories") or categories
    else:
        plan.add(config_rel, "create", f"schema {CURRENT_SCHEMA}", config_text)

    # 2. Folder scaffolding: README and one template per category.
    _plan_create_only(plan, repo, f"{root}/README.md", _resource("knowledge-README.md"))
    for name in categories:
        try:
            template = _resource(f"categories/{name}.md")
        except FileNotFoundError:
            continue
        _plan_create_only(plan, repo, f"{root}/{name}/_template.md", _fill(template, root=root))

    # 3. ckb adoption: metadata from indexes into front matter.
    if layout == "ckb":
        entries = _ckb_index_entries(repo)
        for path in sorted(memory.rglob("*.md")):
            rel_in = path.relative_to(memory)
            if (path.name == "README.md" or len(rel_in.parts) < 2
                    or any(p.startswith(("_", ".")) for p in rel_in.parts)):
                continue
            category = rel_in.parts[0]
            if category not in categories:
                continue
            rel = path.relative_to(repo).as_posix()
            text = path.read_text(encoding="utf-8")
            add, note = ckb_front_matter(
                rel, text, entries.get(rel, {}), category,
                bool(categories[category].get("normative")), today,
            )
            plan.mappings.append(note)
            if add:
                plan.add(rel, "update", "front matter: " + ", ".join(add), apply_front_matter(text, add))

    # 4. AGENTS.md: a managed block, appended or updated in place.
    agents = repo / "AGENTS.md"
    label = "memory-proposal"
    body = _fill(_resource("agents-block.md"), root=root, label=label)
    current = agents.read_text(encoding="utf-8") if agents.exists() else None
    _plan_file(plan, repo, "AGENTS.md", upsert_block(current, body, markdown=True), "memory protocol block")

    # 5. CODEOWNERS: a managed block at the end (last matching rule wins).
    co_rel = next((loc for loc in CODEOWNERS_LOCATIONS if (repo / loc).is_file()), ".github/CODEOWNERS")
    normative_lines = "\n".join(
        f"/{root}/{name}/ {owners_text}"
        for name, spec in categories.items() if (spec or {}).get("normative")
    )
    co_body = _fill(_resource("codeowners-block"), normative_lines=normative_lines,
                    owners=owners_text, root=root, codeowners_path=co_rel)
    co_current = (repo / co_rel).read_text(encoding="utf-8") if (repo / co_rel).exists() else None
    _plan_file(plan, repo, co_rel, upsert_block(co_current, co_body, markdown=False), "code owners block")

    # 6. Workflow: a thin caller of the pinned reusable workflows.
    workflow = _fill(_resource("workflow.yml"), version=version, default_branch=default_branch)
    _plan_create_only(plan, repo, ".github/workflows/grm.yml", workflow, f"pinned to {version}")
    return plan


def apply_plan(repo: Path, plan: Plan) -> None:
    for change in plan.changes:
        if change.action in ("create", "update") and change.content is not None:
            path = repo / change.path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(change.content, encoding="utf-8")

    # Indexes are derived; regenerate them from the (new) front matter.
    config = load_config(repo, plan.root)
    for path, text in build_indexes(config, load_all(config)).items():
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            plan.add(path.relative_to(repo).as_posix(), "regenerate", "index from front matter")


def default_version() -> str:
    return f"v{__version__}"
