# Changelog

All notable changes. Versioning rules: [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

## 0.3.0

- **Added** `grm triage`: runs a configurable agent command per proposed
  normative entry, verifies the cited code locations, and writes a report
  (contradicted, supported, no evidence, not triaged) with suggested anchors.
  It never edits or approves entries. New optional config section `triage`
  (`command`, `timeout_seconds`); schema unchanged.

## 0.2.0

From template repository to installable CLI.

- **Added** `grm init`: installs governed memory into an existing repository.
  Appends marked blocks to `AGENTS.md` and `CODEOWNERS`, creates the memory
  folder and a thin `.github/workflows/grm.yml`; never overwrites files;
  idempotent; `--dry-run`.
- **Added** adoption of repositories built from contributor-knowledge-base-templates:
  `docs/` kept in place, index metadata moved into front matter, old status
  mapped to provenance; every normative document starts as `proposed`.
- **Added** `grm review` and `grm approve` for batched human approval.
- **Added** reusable workflows `check.yml` and `maintenance.yml`, pinned by tag
  from host repositories.
- **Added** `schema`, `extra_keys` and `ignore` configuration keys; paths whose
  parts start with `_` or `.` are never memory entries.
- **Changed** `memory.config.yaml` lives inside the memory folder; `version`
  is now `schema`. The 0.1 layout (config at the root with `root:`) still loads.
- **Changed** a proposed normative entry no longer fails validation: it is
  reported as awaiting approval and counts as data until approved.
- **Changed** package moved to `src/grm`, command `grm` (`python -m grm` still works).

## 0.1.0

First version as a template repository: front matter schema, generated
indexes, change-control checks, AGENTS.md memory protocol, expiry and
reconfirmation workflows.
