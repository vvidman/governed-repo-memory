"""Time-based lifecycle of normative entries: reconfirmation and invalidation.

Unanchored normative entries need human reconfirmation after a configured
period. An overdue entry stays active but readers treat it as uncertain; the
scheduled processor proposes a batched invalidation that goes through the gate.
Nothing is deleted.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .config import Config
from .documents import Document, insert_front_matter_line, set_status


@dataclass(frozen=True)
class ActiveInstruction:
    doc: Document
    priority: int
    uncertain: bool


def active_instructions(config: Config, documents: list[Document], today: date) -> list[ActiveInstruction]:
    """Entries a reader may take as instructions today, in conflict-priority order."""
    result = []
    for doc in documents:
        cat = config.categories.get(doc.dir_category or "")
        if (
            cat is None
            or not cat.normative
            or doc.errors
            or doc.status != "approved"
            or doc.is_invalid(today)
        ):
            continue
        result.append(
            ActiveInstruction(
                doc=doc, priority=cat.priority or 0, uncertain=doc.is_uncertain(config, today)
            )
        )
    return sorted(result, key=lambda a: (a.priority, a.doc.rel_path))


def overdue_entries(config: Config, documents: list[Document], today: date) -> list[Document]:
    """Active normative entries past their reconfirmation date, not yet scheduled to expire."""
    return [
        a.doc
        for a in active_instructions(config, documents, today)
        if a.uncertain and a.doc.invalid_from is None
    ]


def propose_invalidation(docs: list[Document], today: date) -> None:
    """Write `invalid_from: <today>` into each entry. The change is a proposal:
    it takes effect only once a human approves and merges it."""
    for doc in docs:
        text = doc.path.read_text(encoding="utf-8")
        doc.path.write_text(
            insert_front_matter_line(text, f"invalid_from: {today.isoformat()}"),
            encoding="utf-8",
        )


def invalidation_report(config: Config, docs: list[Document], today: date) -> str:
    lines = [
        "## Reconfirmation needed",
        "",
        f"These normative entries were not reconfirmed in time (checked {today.isoformat()}).",
        "Until this proposal is decided they stay active, and readers treat them as uncertain.",
        "",
        "For **each** entry, either:",
        "",
        "- **keep it:** in this pull request, replace the `invalid_from` line with",
        f"  `reconfirmed: {today.isoformat()}`;",
        "- **retire it:** leave the `invalid_from` line (add `superseded_by` if replaced).",
        "",
        "Merging records the decision; nothing is deleted. If this pull request is not",
        f"approved within {config.proposal_expiry_days} days it expires, and the entries stay",
        "uncertain until the next run proposes them again.",
        "",
        "| Entry | Last confirmed | Due |",
        "| --- | --- | --- |",
    ]
    for doc in docs:
        base = doc.reconfirmed or doc.added
        due = doc.reconfirm_due(config)
        lines.append(
            f"| `{doc.rel_path}` ({doc.meta.get('title')}) | {base} | {due} |"
        )
    return "\n".join(lines) + "\n"


def pending_approval(config: Config, documents: list[Document],
                     category: str | None = None) -> list[Document]:
    """Normative entries with `status: proposed`, optionally of one category."""
    result = []
    for doc in documents:
        cat = config.categories.get(doc.dir_category or "")
        if cat is None or not cat.normative or doc.errors or doc.status != "proposed":
            continue
        if category and cat.name != category:
            continue
        result.append(doc)
    return sorted(result, key=lambda d: (config.categories[d.dir_category].priority or 0, d.rel_path))


def approve(docs: list[Document]) -> None:
    """Set `status: approved`. Run by a human, committed in a reviewed pull request;
    the change-control check rejects agent commits that do this."""
    for doc in docs:
        doc.path.write_text(set_status(doc.path.read_text(encoding="utf-8"), "approved"),
                            encoding="utf-8")
