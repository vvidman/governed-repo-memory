"""Load and validate `memory.config.yaml`."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

CONFIG_FILE = "memory.config.yaml"


class ConfigError(ValueError):
    """Raised when the configuration file is missing or malformed."""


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
    root: str
    categories: dict[str, Category]
    proposal_expiry_days: int
    reconfirm_after_days: int
    agent_identities: tuple[str, ...] = ()
    proposal_label: str = "memory-proposal"
    raw: dict[str, Any] = field(default_factory=dict, compare=False, repr=False)

    @property
    def memory_dir(self) -> Path:
        return self.repo_root / self.root

    def normative_categories(self) -> list[Category]:
        return [c for c in self.categories.values() if c.normative]

    def normative_prefixes(self) -> list[str]:
        """Repository-relative path prefixes (POSIX) of normative categories."""
        return [f"{self.root}/{c.name}/" for c in self.normative_categories()]

    def is_normative_path(self, rel_path: str) -> bool:
        return any(rel_path.startswith(p) for p in self.normative_prefixes())


def _positive_int(value: Any, key: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"'{key}' must be a positive integer, got {value!r}")
    return value


def load_config(repo_root: Path) -> Config:
    path = repo_root / CONFIG_FILE
    if not path.is_file():
        raise ConfigError(f"{CONFIG_FILE} not found in {repo_root}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{CONFIG_FILE} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{CONFIG_FILE} must contain a mapping")

    root = raw.get("root")
    if not isinstance(root, str) or not root or root.startswith(("/", ".")) or "\\" in root:
        raise ConfigError("'root' must be a relative folder name such as 'knowledge'")
    root = root.strip("/")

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
        triggers = spec.get("triggers") or []
        if not isinstance(triggers, list) or not all(isinstance(t, str) for t in triggers):
            raise ConfigError(f"category '{name}': 'triggers' must be a list of strings")
        categories[name] = Category(
            name=name,
            normative=normative,
            description=str(spec.get("description", "")),
            priority=priority,
            triggers=tuple(triggers),
        )

    defaults = raw.get("defaults") or {}
    identities = raw.get("agent_identities") or []
    if not isinstance(identities, list) or not all(isinstance(i, str) for i in identities):
        raise ConfigError("'agent_identities' must be a list of strings")

    return Config(
        repo_root=repo_root,
        root=root,
        categories=categories,
        proposal_expiry_days=_positive_int(
            defaults.get("proposal_expiry_days", 30), "defaults.proposal_expiry_days"
        ),
        reconfirm_after_days=_positive_int(
            defaults.get("reconfirm_after_days", 182), "defaults.reconfirm_after_days"
        ),
        agent_identities=tuple(identities),
        proposal_label=str(raw.get("proposal_label", "memory-proposal")),
        raw=raw,
    )


def get_value(config: Config, dotted_key: str) -> Any:
    """Look up a dotted key in the raw config, applying documented defaults."""
    node: Any = config.raw
    for part in dotted_key.split("."):
        if not isinstance(node, dict) or part not in node:
            if dotted_key == "defaults.proposal_expiry_days":
                return config.proposal_expiry_days
            if dotted_key == "defaults.reconfirm_after_days":
                return config.reconfirm_after_days
            raise KeyError(dotted_key)
        node = node[part]
    return node
