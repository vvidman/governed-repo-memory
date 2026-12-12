from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

from grm.cli import main
from grm.init import apply_plan, build_plan, upsert_block


def _init(repo: Path, **kwargs):
    defaults = dict(root=None, layout="auto", owners=["@alice"], version="v0.2.0",
                    default_branch="main", today=date(2026, 12, 12))
    defaults.update(kwargs)
    plan = build_plan(repo, **defaults)
    apply_plan(repo, plan)
    return plan


def _validate(root: Path, *extra: str) -> int:
    return main(["--repo", str(root), "validate", *extra])


# --- fresh install -----------------------------------------------------------

def test_fresh_init_creates_minimal_footprint(tmp_path):
    plan = _init(tmp_path)
    assert plan.layout == "fresh"
    top_level = sorted(p.name for p in tmp_path.iterdir())
    assert top_level == [".github", "AGENTS.md", "knowledge"]
    assert (tmp_path / "knowledge/memory.config.yaml").is_file()
    assert (tmp_path / "knowledge/conventions/_template.md").is_file()
    assert (tmp_path / "knowledge/index.yaml").is_file()
    workflow = (tmp_path / ".github/workflows/grm.yml").read_text()
    assert "check.yml@v0.2.0" in workflow and "grm-version: v0.2.0" in workflow
    assert "/knowledge/adr/ @alice" in (tmp_path / ".github/CODEOWNERS").read_text()
    assert _validate(tmp_path, "--binding", "github") == 0


def test_init_is_idempotent(tmp_path):
    _init(tmp_path)
    snapshot = {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()}
    plan = _init(tmp_path)
    assert all(c.action == "skip" for c in plan.changes)
    assert snapshot == {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()}


def test_dry_run_writes_nothing(tmp_path, capsys):
    assert main(["--repo", str(tmp_path), "init", "--dry-run"]) == 0
    assert list(tmp_path.iterdir()) == []
    assert "dry run" in capsys.readouterr().out


def test_existing_files_are_extended_not_overwritten(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# My project\n\nKeep me.\n")
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/CODEOWNERS").write_text("* @team\n")
    (tmp_path / ".github/workflows/grm.yml").write_text("name: mine\n")
    _init(tmp_path)
    agents = (tmp_path / "AGENTS.md").read_text()
    assert agents.startswith("# My project\n\nKeep me.\n")
    assert agents.count("grm:begin") == 1 and "Memory protocol" in agents
    codeowners = (tmp_path / ".github/CODEOWNERS").read_text()
    assert codeowners.startswith("* @team\n") and codeowners.rstrip().endswith("# grm:end")
    assert (tmp_path / ".github/workflows/grm.yml").read_text() == "name: mine\n"


def test_managed_block_is_updated_in_place():
    first = upsert_block("intro\n", "one", markdown=True)
    second = upsert_block(first + "\noutro\n", "two", markdown=True)
    assert second.count("grm:begin") == 1
    assert "two" in second and "one" not in second
    assert second.startswith("intro\n") and second.rstrip().endswith("outro")


def test_custom_root(tmp_path):
    _init(tmp_path, root="memory")
    assert (tmp_path / "memory/memory.config.yaml").is_file()
    assert "`memory/index.yaml`" in (tmp_path / "AGENTS.md").read_text()
    assert _validate(tmp_path) == 0


# --- adoption of a contributor-knowledge-base repository ---------------------

def _ckb_repo(root: Path) -> None:
    def write(rel: str, text: str) -> None:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    write("AGENTS.md", "# Project\n\n## AI Navigation Protocol\nRead docs/index.yaml.\n")
    write("docs/index.yaml", yaml.safe_dump({
        "version": "1.0",
        "conflict_priority": ["adr", "domain", "architecture", "conventions", "toolchain"],
        "categories": {
            "conventions": {"index": "docs/conventions/index.yaml", "triggers": ["code"]},
            "adr": {"index": "docs/adr/index.yaml", "triggers": ["decision"]},
            "domain": {"index": "docs/domain/index.yaml", "triggers": ["feature"]},
            "toolchain": {"index": "docs/toolchain/index.yaml", "triggers": ["build"]},
        },
    }))
    write("docs/README.md", "human navigation\n")
    write("docs/conventions/index.yaml", yaml.safe_dump({"category": "conventions", "documents": [
        {"path": "docs/conventions/style.md", "covers": ["naming", "format"]}]}))
    write("docs/conventions/style.md",
          "---\ncategory: conventions\ntopic: \"Code style\"\nlast_updated: \"2026-05-01\"\n"
          "applies_to: [\"*.py\"]\n---\n\n# Code style\n\nUse snake_case.\n")
    write("docs/conventions/_template.md", "---\ntopic: \"[TOPIC]\"\n---\n")
    write("docs/adr/index.yaml", yaml.safe_dump({"category": "adr", "documents": [
        {"path": "docs/adr/0001-db.md", "covers": ["database"], "status": "verified",
         "status_by": "viktor", "status_date": "2026-03-01"}]}))
    write("docs/adr/0001-db.md", "# ADR 1: Use Postgres\n\nWe use Postgres.\n")
    write("docs/domain/index.yaml", yaml.safe_dump({"category": "domain", "documents": [
        {"path": "docs/domain/orders.md", "covers": ["orders"], "status": "reviewed",
         "status_by": "viktor", "status_date": "2026-07-01"}]}))
    write("docs/domain/orders.md", "---\ncategory: domain\n---\n# Orders\n")
    write("docs/domain/_pending/billing.md", "# Billing draft\n")
    write("docs/toolchain/index.yaml", yaml.safe_dump({"category": "toolchain", "documents": [
        {"path": "docs/toolchain/codebase-map.md", "covers": ["map"], "status": "inferred"}]}))
    write("docs/toolchain/codebase-map.md", "# Codebase map\n")


def test_ckb_adoption_in_place(tmp_path):
    _ckb_repo(tmp_path)
    plan = _init(tmp_path)
    assert plan.layout == "ckb" and plan.root == "docs"
    assert not (tmp_path / "knowledge").exists()

    config = yaml.safe_load((tmp_path / "docs/memory.config.yaml").read_text())
    assert config["schema"] == 1
    assert config["categories"]["adr"] == {
        "normative": True, "priority": 1, "description": config["categories"]["adr"]["description"],
        "triggers": ["decision"]}
    assert config["categories"]["conventions"]["priority"] == 2
    assert config["categories"]["domain"]["normative"] is False

    style = (tmp_path / "docs/conventions/style.md").read_text()
    assert 'topic: "Code style"' in style  # original lines kept
    assert "title: Code style" in style and "covers:\n- naming\n- format" in style
    assert "provenance: human" in style and "status: proposed" in style
    assert "added: '2026-05-01'" in style

    adr = (tmp_path / "docs/adr/0001-db.md").read_text()
    assert adr.startswith("---\ntitle: 'ADR 1: Use Postgres'")
    assert "source: viktor" in adr and "status: proposed" in adr  # fail-closed, even if verified

    orders = (tmp_path / "docs/domain/orders.md").read_text()
    assert "provenance: generated" in orders and "status:" not in orders
    assert "provenance: machine" in (tmp_path / "docs/toolchain/codebase-map.md").read_text()
    assert (tmp_path / "docs/domain/_pending/billing.md").read_text() == "# Billing draft\n"

    index = yaml.safe_load((tmp_path / "docs/conventions/index.yaml").read_text())
    assert index["documents"][0]["covers"] == ["naming", "format"]
    agents = (tmp_path / "AGENTS.md").read_text()
    assert agents.startswith("# Project\n") and "`docs/index.yaml`" in agents

    assert _validate(tmp_path) == 0
    assert main(["--repo", str(tmp_path), "instructions"]) == 0


def test_ckb_adoption_is_idempotent(tmp_path):
    _ckb_repo(tmp_path)
    _init(tmp_path)
    snapshot = {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()}
    _init(tmp_path)
    assert snapshot == {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()}


def test_generated_workflow_is_valid_yaml(tmp_path):
    _init(tmp_path)
    workflow = yaml.safe_load((tmp_path / ".github/workflows/grm.yml").read_text())
    assert set(workflow["jobs"]) == {"memory", "maintenance"}


def test_repository_workflows_are_valid_yaml():
    root = Path(__file__).resolve().parent.parent
    for path in (root / ".github/workflows").glob("*.yml"):
        assert isinstance(yaml.safe_load(path.read_text()), dict), path
