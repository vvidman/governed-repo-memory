# Adopting governed memory in an existing repository

## 1. Plan, then apply

```sh
grm init --dry-run --owner @you      # nothing is written
grm init --owner @you                # apply on a branch, open a pull request
```

`grm init` never overwrites a file it did not create. It appends marked blocks
to `AGENTS.md` and `CODEOWNERS` (updated in place on later runs) and skips any
file that already exists. Running it again changes nothing.

Options: `--root <folder>` (default `knowledge`, or the existing memory
folder), `--owner` (repeatable), `--grm-version <tag>` (workflow pin),
`--default-branch`, `--layout auto|fresh|ckb`.

## 2. Repositories built from contributor-knowledge-base-templates

Detected when `docs/index.yaml` lists categories. The repository is adopted
in place, without a parallel structure:

| Before | After |
| --- | --- |
| `docs/` with categories and `index.yaml` files | unchanged location; `docs/memory.config.yaml` added |
| metadata in `index.yaml` entries (`covers`, `status`, `status_by`, `status_date`) | moved into each document's front matter; indexes regenerated from it |
| front matter `category`, `topic`, `last_updated`, `applies_to` | kept as they are (declared in `extra_keys`); `title` taken from `topic` or the first heading |
| `adr`, `architecture`, `conventions` (and `rules`, if present) | normative categories, priority from `conflict_priority` |
| `domain`, `specs`, `toolchain` and any other category | descriptive (data) |
| `_pending/` drafts | untouched; ignored as data. Propose them as pull requests instead |
| `AGENTS.md` navigation protocol | kept; the appended memory protocol decides what counts as an instruction |
| `validate-kb.py` and its workflow | untouched; both validators pass side by side |

Status mapping. The old status only informs provenance. **Every normative
document starts as `status: proposed`**, because generated or unreviewed
decisions must not become instructions by default:

| Old `status` | `provenance` | `status` (normative only) | `source` |
| --- | --- | --- | --- |
| `inferred` | `machine` (codebase map) or `generated` | `proposed` | `status_by`, if any |
| `reviewed` (promoted AI draft) | `generated` | `proposed` | `status_by` |
| `verified`, or none (hand-written) | `human` | `proposed` | `status_by`, if any |

`grm init` prints this mapping for every document, so it can be checked in the
adoption pull request.

## 3. Make the approval review fast

Right after adoption the agents have **no** memory instructions: everything
normative is `proposed`, so it counts as data. `grm validate` passes and warns
how many entries await approval. Work the backlog down in small batches:

```sh
grm review                               # pending entries, grouped by category
git switch -c memory/approve-adr
grm approve --category adr               # or: grm approve docs/adr/0001-db.md ...
git commit -am "memory: approve ADRs"    # commit as yourself, not as an agent
```

- One category, or a handful of entries, per pull request keeps each review
  readable. Start with the category that has the highest priority (`adr`).
- Edit or invalidate (`invalid_from`) what is wrong instead of approving it.
- `grm approve` is for humans. The change-control check rejects commits by
  configured agent identities that set `status: approved`.
- Proposed entries already on the default branch do not expire; only open
  proposal pull requests do.
- Planned: `grm triage` will sort the backlog by evidence found in the code
  (supported, contradicted, none) to speed this up; it will not approve.

## 4. Turn on the gate

See [binding-github.md](binding-github.md): branch ruleset with required
code-owner review and the `memory / memory-check` status check, real owners in
the `CODEOWNERS` block, and a `MEMORY_BOT_TOKEN` for the scheduled workflow.
