from __future__ import annotations

from datetime import date

from conftest import entry

from grm.documents import load_all
from grm.index import build_indexes, write_indexes
from grm.lifecycle import active_instructions, overdue_entries, propose_invalidation
from grm.validate import validate_tree


def _validate(repo):
    config = repo.config()
    write_indexes(build_indexes(config, load_all(config)))
    return validate_tree(config)


def test_valid_tree_passes(repo):
    repo.write("knowledge/conventions/a.md", entry("conventions"))
    repo.write("knowledge/domain/b.md", entry("domain", status=None, provenance="agent"))
    report = _validate(repo)
    assert report.ok, report.errors


def test_missing_front_matter_and_keys(repo):
    repo.write("knowledge/domain/none.md", "# no front matter\n")
    repo.write("knowledge/domain/partial.md", "---\ntitle: x\ncategory: domain\n---\n")
    errors = "\n".join(_validate(repo).errors)
    assert "none.md: missing YAML front matter" in errors
    assert "partial.md: missing required key 'provenance'" in errors


def test_invalid_values(repo):
    repo.write("knowledge/domain/a.md", entry("domain", status=None, provenance="llm"))
    repo.write("knowledge/domain/b.md", entry("domain", status=None, added="12/01/2026"))
    repo.write("knowledge/domain/c.md", entry("conventions", status=None))
    errors = "\n".join(_validate(repo).errors)
    assert "a.md: provenance must be one of" in errors
    assert "b.md: 'added' must be a date" in errors
    assert "c.md: category 'conventions' does not match folder 'domain'" in errors


def test_proposed_normative_entry_is_pending_not_active(repo):
    repo.write("knowledge/conventions/a.md", entry("conventions", status="proposed"))
    report = _validate(repo)
    assert report.ok
    assert any("await" in w and "human approval" in w for w in report.warnings)
    config = repo.config()
    assert active_instructions(config, load_all(config), date(2026, 7, 1)) == []


def test_review_and_approve(repo, capsys):
    from grm.cli import main

    repo.write("knowledge/conventions/a.md", entry("conventions", status="proposed"))
    repo.write("knowledge/adr/b.md", entry("adr", status="proposed"))
    root = str(repo.root)
    assert main(["--repo", root, "index"]) == 0
    assert main(["--repo", root, "review"]) == 0
    out = capsys.readouterr().out
    assert out.index("adr (1)") < out.index("conventions (1)")
    assert main(["--repo", root, "approve", "--category", "conventions"]) == 0
    text = (repo.root / "knowledge/conventions/a.md").read_text()
    assert "status: approved" in text and "status: proposed" not in text
    assert "status: proposed" in (repo.root / "knowledge/adr/b.md").read_text()
    assert main(["--repo", root, "validate"]) == 0  # indexes were refreshed
    assert main(["--repo", root, "approve", str(repo.root / "knowledge/conventions/a.md")]) == 1


def test_normative_entry_needs_status(repo):
    repo.write("knowledge/adr/a.md", entry("adr", status=None))
    assert any("need a status" in e for e in _validate(repo).errors)


def test_unknown_category_folder_and_loose_file(repo):
    repo.write("knowledge/misc/a.md", entry("domain", status=None))
    repo.write("knowledge/loose.md", entry("domain", status=None))
    errors = "\n".join(_validate(repo).errors)
    assert "knowledge/misc/: folder is not a category" in errors
    assert "loose.md: not inside a configured category folder" in errors


def test_templates_and_readmes_are_ignored(repo):
    repo.write("knowledge/conventions/_template.md", "no front matter")
    repo.write("knowledge/conventions/README.md", "no front matter")
    assert _validate(repo).ok


def test_stale_index_is_reported(repo):
    config = repo.config()
    write_indexes(build_indexes(config, load_all(config)))
    repo.write("knowledge/conventions/a.md", entry("conventions"))
    errors = validate_tree(repo.config()).errors
    assert any("index is out of date" in e for e in errors)


def test_index_is_deterministic_and_carries_lifecycle(repo):
    repo.write("knowledge/conventions/a.md", entry("conventions", extra="reconfirmed: 2026-03-01"))
    config = repo.config()
    first = build_indexes(config, load_all(config))
    second = build_indexes(config, load_all(config))
    assert first == second
    text = first[repo.root / "knowledge/conventions/index.yaml"]
    assert "reconfirm_due: '2026-06-09'" in text  # 2026-03-01 + 100 days
    assert "conflict_priority:\n- adr\n- conventions" in first[repo.root / "knowledge/index.yaml"]


def test_superseded_by_requires_invalid_from_and_target(repo):
    repo.write("knowledge/adr/old.md", entry("adr", extra="superseded_by: knowledge/adr/new.md"))
    errors = "\n".join(_validate(repo).errors)
    assert "superseded_by requires invalid_from" in errors
    assert "does not exist" in errors


def test_active_instructions(repo):
    repo.write("knowledge/conventions/ok.md", entry("conventions", added="2026-06-01"))
    repo.write("knowledge/conventions/old.md", entry("conventions", added="2026-01-01"))
    repo.write("knowledge/adr/gone.md", entry("adr", extra="invalid_from: 2026-05-01"))
    repo.write("knowledge/adr/later.md", entry("adr", extra="invalid_from: 2027-01-01"))
    repo.write("knowledge/domain/data.md", entry("domain", status="approved"))
    config = repo.config()
    active = active_instructions(config, load_all(config), date(2026, 7, 1))
    by_path = {a.doc.rel_path.rsplit("/", 1)[1]: a for a in active}
    assert list(by_path) == ["later.md", "ok.md", "old.md"]  # adr before conventions
    assert by_path["old.md"].uncertain
    assert not by_path["ok.md"].uncertain


def test_anchored_entries_have_no_time_based_reconfirmation(repo):
    repo.write("knowledge/conventions/a.md", entry("conventions", extra="anchors: [src/x.py]"))
    config = repo.config()
    assert overdue_entries(config, load_all(config), date(2030, 1, 1)) == []


def test_reconfirm_proposes_invalidation_and_keeps_body(repo):
    original = entry("conventions", added="2026-01-01") + "Body stays.\n"
    path = repo.write("knowledge/conventions/old.md", original)
    config = repo.config()
    today = date(2026, 7, 1)
    overdue = overdue_entries(config, load_all(config), today)
    assert [d.rel_path for d in overdue] == ["knowledge/conventions/old.md"]
    propose_invalidation(overdue, today)
    text = path.read_text()
    assert "invalid_from: 2026-07-01\n---" in text
    assert text.endswith("Body stays.\n")
    # Once proposed, it is no longer reported as overdue.
    assert overdue_entries(repo.config(), load_all(repo.config()), today) == []


def test_cli_end_to_end(repo, capsys):
    from grm.cli import main

    repo.write("knowledge/conventions/old.md", entry("conventions", added="2026-01-01"))
    root = str(repo.root)
    assert main(["--repo", root, "index"]) == 0
    assert main(["--repo", root, "validate"]) == 0
    assert main(["--repo", root, "instructions", "--today", "2026-07-01"]) == 0
    assert "UNCERTAIN" in capsys.readouterr().out
    report = repo.root / "body.md"
    assert main(["--repo", root, "reconfirm", "--today", "2026-07-01", "--apply",
                 "--report", str(report)]) == 0
    assert "knowledge/conventions/old.md" in report.read_text()
    # The proposal itself is a valid tree: the entry is now invalid, indexes refreshed.
    assert main(["--repo", root, "validate"]) == 0
    assert main(["--repo", root, "config-get", "defaults.proposal_expiry_days"]) == 0
    assert capsys.readouterr().out.strip().endswith("30")


def test_newer_schema_is_refused(repo):
    import pytest

    from grm.config import ConfigError, load_config

    path = repo.root / "knowledge/memory.config.yaml"
    path.write_text(path.read_text().replace("schema: 1", "schema: 99"))
    with pytest.raises(ConfigError, match="newer than this grm supports"):
        load_config(repo.root)


def test_v01_layout_still_loads(tmp_path):
    from conftest import CONFIG

    from grm.config import load_config

    (tmp_path / "memory.config.yaml").write_text(
        CONFIG.replace("schema: 1", "version: 1\nroot: knowledge"))
    (tmp_path / "knowledge/conventions").mkdir(parents=True)
    config = load_config(tmp_path)
    assert config.root == "knowledge" and config.schema == 1


def test_extra_keys_and_ignore(repo):
    path = repo.root / "knowledge/memory.config.yaml"
    path.write_text(path.read_text() + "extra_keys: [topic]\nignore: ['domain/skip-*.md']\n")
    repo.write("knowledge/domain/a.md", entry("domain", status=None, extra="topic: x"))
    repo.write("knowledge/domain/skip-me.md", "no front matter")
    repo.write("knowledge/domain/_pending/draft.md", "no front matter")
    report = _validate(repo)
    assert report.ok and report.warnings == []
