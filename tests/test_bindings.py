from __future__ import annotations

from conftest import entry

from grm.bindings.git import check_change_control
from grm.bindings.github import check_codeowners

AGENT = "Helper Bot [bot] <bot@example.com>"
AGENT_BY_EMAIL = "Some Agent <agent@example.com>"


def _base(git_repo):
    git_repo.write("knowledge/conventions/a.md", entry("conventions"))
    return git_repo.commit("base")


def _errors(git_repo, base):
    return check_change_control(git_repo.config(), base, "HEAD").errors


def test_deleting_normative_entry_fails(git_repo):
    base = _base(git_repo)
    git_repo.git("rm", "-q", "knowledge/conventions/a.md")
    git_repo.commit("delete")
    assert any("are not deleted" in e for e in _errors(git_repo, base))


def test_invalidating_instead_of_deleting_passes(git_repo):
    base = _base(git_repo)
    git_repo.write("knowledge/conventions/a.md", entry("conventions", extra="invalid_from: 2026-12-12"))
    git_repo.commit("invalidate", author=AGENT)
    assert _errors(git_repo, base) == []


def test_moving_entry_out_of_normative_area_fails(git_repo):
    base = _base(git_repo)
    git_repo.git("mv", "knowledge/conventions/a.md", "knowledge/domain/a.md")
    git_repo.commit("move")
    assert any("removes it from change control" in e for e in _errors(git_repo, base))


def test_renaming_within_normative_area_passes(git_repo):
    base = _base(git_repo)
    git_repo.git("mv", "knowledge/conventions/a.md", "knowledge/conventions/b.md")
    git_repo.commit("rename")
    assert _errors(git_repo, base) == []


def test_agent_cannot_set_approved(git_repo):
    base = _base(git_repo)
    git_repo.write("knowledge/conventions/new.md", entry("conventions", status="approved"))
    git_repo.commit("agent approves", author=AGENT_BY_EMAIL)
    errors = _errors(git_repo, base)
    assert len(errors) == 1
    assert "knowledge/conventions/new.md" in errors[0] and "sets status: approved" in errors[0]


def test_human_approves_agent_proposal(git_repo):
    base = _base(git_repo)
    git_repo.write("knowledge/conventions/new.md", entry("conventions", status="proposed", provenance="agent"))
    git_repo.commit("agent proposes", author=AGENT)
    git_repo.write("knowledge/conventions/new.md", entry("conventions", status="approved", provenance="agent"))
    git_repo.commit("human approves")
    assert _errors(git_repo, base) == []


def test_agent_cannot_remove_invalidation(git_repo):
    git_repo.write("knowledge/conventions/a.md", entry("conventions", extra="invalid_from: 2026-01-01"))
    base = git_repo.commit("base")
    git_repo.write("knowledge/conventions/a.md", entry("conventions"))
    git_repo.commit("revive", author=AGENT)
    assert any("removes invalid_from" in e for e in _errors(git_repo, base))


def test_agent_may_edit_descriptive_entries(git_repo):
    base = _base(git_repo)
    git_repo.write("knowledge/domain/d.md", entry("domain", status="approved", provenance="agent"))
    git_repo.commit("agent writes data", author=AGENT)
    assert _errors(git_repo, base) == []


def test_codeowners_must_cover_protected_paths(repo):
    assert any("no CODEOWNERS file" in e for e in check_codeowners(repo.config()).errors)
    repo.write(".github/CODEOWNERS", "/knowledge/conventions/ @alice\n")
    errors = check_codeowners(repo.config()).errors
    assert ".github/CODEOWNERS: no owner for 'knowledge/adr/'" in errors
    assert ".github/CODEOWNERS: no owner for 'AGENTS.md'" in errors
    repo.write(".github/CODEOWNERS", "* @alice\n")
    assert check_codeowners(repo.config()).ok


def test_codeowners_last_rule_wins(repo):
    repo.write(".github/CODEOWNERS", "* @alice\n/knowledge/adr/\n")
    errors = check_codeowners(repo.config()).errors
    assert errors == [".github/CODEOWNERS: no owner for 'knowledge/adr/'"]


def test_agent_identity_patterns_are_literal_except_star():
    from grm.bindings.git import is_agent

    patterns = ("*[bot]*",)
    assert is_agent("dependabot[bot] <x@users.noreply.github.com>", patterns)
    assert not is_agent("Bob <bob@example.com>", patterns)
