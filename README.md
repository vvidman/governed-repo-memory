# governed-repo-memory

**A control layer for repo-based shared memory of humans and AI agents:
human-gated rules, visible provenance, computed staleness. Tool-agnostic.**

Keeping agent memory as versioned files in a repository is an established
pattern. What is still open is trust: who may prescribe behaviour, where a
claim came from, and what has gone stale. This repository is a template and
reference implementation of a model that answers those questions. It is not a
new storage medium.

> **Status: v0.1.** Entry level of the model: enforced change control,
> provenance in front matter, instruction/data separation, expiry and
> reconfirmation. See [ROADMAP.md](ROADMAP.md) for what comes later.

## The idea in four rules

1. **Agents propose, humans approve.** Entries that prescribe behaviour
   (normative) change only through a reviewed change, with a server-side gate.
   Deletion is replaced by invalidation (`invalid_from`), also through the gate.
2. **Provenance sits next to the claim.** Every entry's front matter says who
   produced it (`provenance`, `source`, `added`) and, separately, whether a
   human approved it (`status`).
3. **Instructions only from approved entries.** Readers take instructions only
   from approved, valid normative entries. Everything else is data.
   ([AGENTS.md](AGENTS.md))
4. **Nothing silently lives forever, nothing silently disappears.** Unapproved
   proposals expire (30 days by default). Unanchored rules need reconfirmation
   (about 6 months by default); overdue rules stay active but are marked
   uncertain, and a batched invalidation is proposed through the gate.

The full reasoning, with the five principles behind these rules, is in
[MODEL.md](MODEL.md).

## Layout

```
AGENTS.md              single entry point for agents; holds the memory protocol
memory.config.yaml     categories (normative or descriptive) and defaults
knowledge/             the memory
  index.yaml           generated navigation index (categories, triggers)
  <category>/          one folder per category; index.yaml generated, _template.md scaffold
grm/                   tooling (Python, PyYAML only); core is platform-independent
  bindings/            git and GitHub specific checks
bindings/github/       how the reference binding enforces the gate
.github/               reference binding files: CODEOWNERS, workflows
tests/
```

Normative categories: `adr`, `rules`, `architecture`, `conventions`.
Descriptive categories: `domain`, `toolchain`, `specs`. Both lists are
configurable.

## Quick start

1. Copy `AGENTS.md`, `memory.config.yaml`, `knowledge/`, `grm/` and
   `pyproject.toml` into your repository. On GitHub, also copy `.github/`.
2. Fill in the project part of `AGENTS.md`. If your agent tool reads another
   file (for example `CLAUDE.md`), make that file a one-line pointer to
   `AGENTS.md`.
3. Write entries from the `_template.md` in each category, then:

   ```sh
   pip install -e .          # or: pip install pyyaml
   python -m grm index       # regenerate indexes from front matter
   python -m grm validate    # schema, categories, index freshness
   python -m grm instructions  # what counts as an instruction today
   ```

4. Turn on the gate: [bindings/github/README.md](bindings/github/README.md).
   Without the server-side settings the gate is only a convention.

## Tool-agnostic by design

The model relies on five capabilities of the medium (atomic change with
metadata, immutable history, content addressing, pre-merge gate, server-side
enforcement), not on a product. git + GitHub is the reference binding because
it provides all five natively. Platform-specific parts live only in
`grm/bindings/`, `bindings/` and `.github/`; the rest is plain files and a
small CLI. If the platform already provides a mechanism (protected branches,
required checks, scheduling), the binding uses it instead of reimplementing it.

## Relation to the predecessor

This repository grew out of
[contributor-knowledge-base-templates](https://github.com/vvidman/contributor-knowledge-base-templates),
a documentation template for AI-assisted projects by the same author. Kept:
`AGENTS.md` as the single entry point, categories, progressive loading through
`index.yaml`, `covers`/`triggers` keyword routing, the review gate, the
validator. Changed: metadata moved into front matter with generated indexes;
the old `status` split into provenance and approval; the gate is enforced on
all normative files instead of only on generated drafts, and the pull request
itself replaces the `_pending/` staging folder. Left out: the Copilot-specific
layer, stack partitions, task orchestration, skill syncing, and the init
pipeline wired to specific agent CLIs.

## License

MIT, see [LICENSE](LICENSE).
