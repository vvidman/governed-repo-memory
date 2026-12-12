"""Static checks on the memory tree. Platform-independent: needs only the files."""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import CONFIG_FILE, Config
from .documents import Document, load_all
from .index import build_indexes, stale_indexes


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def extend(self, other: "Report") -> None:
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_tree(config: Config, documents: list[Document] | None = None) -> Report:
    report = Report()
    if not config.memory_dir.is_dir():
        report.errors.append(f"memory folder '{config.root}/' does not exist")
        return report

    documents = load_all(config) if documents is None else documents

    for entry in sorted(config.memory_dir.iterdir()):
        if (
            entry.is_dir()
            and not entry.name.startswith(("_", "."))
            and entry.name not in config.categories
        ):
            report.errors.append(
                f"{config.root}/{entry.name}/: folder is not a category in {CONFIG_FILE}"
            )

    for doc in documents:
        report.errors.extend(f"{doc.rel_path}: {e}" for e in doc.errors)
        report.warnings.extend(f"{doc.rel_path}: {w}" for w in doc.warnings)

    pending = [
        d for d in documents
        if not d.errors and d.status == "proposed"
        and (cat := config.categories.get(d.dir_category or "")) is not None and cat.normative
    ]
    if pending:
        report.warnings.append(
            f"{len(pending)} normative entr{'y awaits' if len(pending) == 1 else 'ies await'} "
            "human approval and count as data until then (`grm review`)"
        )

    for path in stale_indexes(build_indexes(config, documents)):
        report.errors.append(
            f"{path.relative_to(config.repo_root).as_posix()}: index is out of date, "
            "run `python -m grm index`"
        )
    return report
