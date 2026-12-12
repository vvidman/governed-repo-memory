"""Locate and load the memory configuration.

The configuration lives inside the memory folder (`<root>/memory.config.yaml`),
so a host repository gains no extra top-level files. Its `schema` number
versions the configuration, the front matter and the generated indexes
together; see docs/COMPATIBILITY.md.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

CONFIG_FILE = "memory.config.yaml"

#: Schema versions this release can read. The newest one is written by `grm init`.
SUPPORTED_SCHEMAS = (1,)
CURRENT_SCHEMA = max(SUPPORTED_SCHEMAS)


class ConfigError(ValueError):
    """Raised when the configuration is missing, malformed or too new."""


@dataclass(frozen=True)
class Category:
    name: str
    normative: bool
    description: str = ""
    priority: int | None = None
    triggers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Config:
    repo_root: Path
    memory_dir: Path
    schema: int
    categories: dict[str, Category]
    proposal_expiry_days: int
    reconfirm_after_days: int
    agent_identities: tuple[str, ...] = ()
    proposal_label: str = "memory-proposal"
    extra_keys: frozenset[str] = frozenset()
    ignore: tuple[str, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict, compare=False, repr=False)

    @property
    def root(self) -> str:
        """Memory folder, relative to the repository root (POSIX)."""
        return self.memory_dir.relative_to(self.repo_root).as_posix()

    @property
    def config_path(self) -> Path:
        return self.memory_dir / CONFIG_FILE

    def normative_categories(self) -> list[Category]:
        return [c for c in self.categories.values() if c.normative]

    def normative_prefixes(self) -> list[str]:
        """Repository-relative path prefixes (POSIX) of normative categories."""
        return [f"{self.root}/{c.name}/" for c in self.normative_categories()]

    def is_normative_path(self, rel_path: str) -> bool:
        return any(rel_path.startswith(p) for p in self.normative_prefixes())


def default_repo_root(start: Path | None = None) -> Path:
    """The enclosing git work tree, or the start folder if there is none."""
    start = (start or Path.cwd()).resolve()
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=start, capture_output=True, text=True, check=True,
        ).stdout.strip()
        return Path(out).resolve() if out else start
    except (OSError, subprocess.CalledProcessError):
        return start


def find_memory_dir(repo_root: Path, explicit: str | None = None) -> Path:
    """Find the memory folder: explicit, or the one top-level folder holding a config."""
    if explicit:
        path = (repo_root / explicit).resolve()
        if not (path / CONFIG_FILE).is_file():
            raise ConfigError(f"no {CONFIG_FILE} in {explicit}/")
        return path

    # Layout of v0.1: config at the repository root, with a `root` key.
    legacy = repo_root / CONFIG_FILE
    if legacy.is_file():
        data = _read_yaml(legacy)
        if isinstance(data.get("root"), str):
            return (repo_root / data["root"]).resolve()

    found = sorted(
        p for p in repo_root.iterdir()
        if p.is_dir() and not p.name.startswith(".") and (p / CONFIG_FILE).is_file()
    )
    if not found:
        raise ConfigError(
            f"no memory folder found (a top-level folder with {CONFIG_FILE}); "
            "run `grm init` or pass --root"
        )
    if len(found) > 1:
        names = ", ".join(p.name for p in found)
        raise ConfigError(f"several memory folders found ({names}); pass --root")
    return found[0].resolve()


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path.name} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name} must contain a mapping")
    return data


def _positive_int(value: Any, key: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"'{key}' must be a positive integer, got {value!r}")
    return value


def _str_list(value: Any, key: str) -> list[str]:
    value = value or []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"'{key}' must be a list of strings")
    return value


def load_config(repo_root: Path, explicit_root: str | None = None) -> Config:
    repo_root = repo_root.resolve()
    memory_dir = find_memory_dir(repo_root, explicit_root)
    path = memory_dir / CONFIG_FILE
    if not path.is_file():  # legacy layout keeps the file at the repository root
        path = repo_root / CONFIG_FILE
    raw = _read_yaml(path)

    # `version` was the name of this key in v0.1.
    schema = raw.get("schema", raw.get("version", CURRENT_SCHEMA))
    if not isinstance(schema, int) or isinstance(schema, bool):
        raise ConfigError("'schema' must be an integer")
    if schema > CURRENT_SCHEMA:
        raise ConfigError(
            f"schema {schema} is newer than this grm supports ({CURRENT_SCHEMA}); upgrade grm"
        )
    if schema not in SUPPORTED_SCHEMAS:
        raise ConfigError(f"schema {schema} is no longer supported; run an older grm to migrate")

    cats_raw = raw.get("categories")
    if not isinstance(cats_raw, dict) or not cats_raw:
        raise ConfigError("'categories' must be a non-empty mapping")
    categories: dict[str, Category] = {}
    for name, spec in cats_raw.items():
        spec = spec or {}
        if not isinstance(spec, dict):
            raise ConfigError(f"category '{name}' must be a mapping")
        normative = spec.get("normative", False)
        if not isinstance(normative, bool):
            raise ConfigError(f"category '{name}': 'normative' must be true or false")
        priority = spec.get("priority")
        if normative:
            priority = _positive_int(priority, f"categories.{name}.priority")
        categories[name] = Category(
            name=name,
            normative=normative,
            description=str(spec.get("description", "")),
            priority=priority,
            triggers=tuple(_str_list(spec.get("triggers"), f"categories.{name}.triggers")),
        )

    defaults = raw.get("defaults") or {}
    return Config(
        repo_root=repo_root,
        memory_dir=memory_dir,
        schema=schema,
        categories=categories,
        proposal_expiry_days=_positive_int(
            defaults.get("proposal_expiry_days", 30), "defaults.proposal_expiry_days"
        ),
        reconfirm_after_days=_positive_int(
            defaults.get("reconfirm_after_days", 182), "defaults.reconfirm_after_days"
        ),
        agent_identities=tuple(_str_list(raw.get("agent_identities"), "agent_identities")),
        proposal_label=str(raw.get("proposal_label", "memory-proposal")),
        extra_keys=frozenset(_str_list(raw.get("extra_keys"), "extra_keys")),
        ignore=tuple(_str_list(raw.get("ignore"), "ignore")),
        raw=raw,
    )


def get_value(config: Config, dotted_key: str) -> Any:
    """Look up a dotted key in the raw config, applying documented defaults."""
    computed = {
        "root": config.root,
        "schema": config.schema,
        "defaults.proposal_expiry_days": config.proposal_expiry_days,
        "defaults.reconfirm_after_days": config.reconfirm_after_days,
        "proposal_label": config.proposal_label,
    }
    if dotted_key in computed:
        return computed[dotted_key]
    node: Any = config.raw
    for part in dotted_key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(dotted_key)
        node = node[part]
    return node
