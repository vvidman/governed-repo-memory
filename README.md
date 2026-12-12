# governed-repo-memory

**A control layer for repo-based shared memory of humans and AI agents:
human-gated rules, visible provenance, computed staleness. AI- and tool-agnostic.**

Keeping agent memory as versioned files in a repository is an established
pattern. What is still open is trust: who may prescribe behaviour, where a
claim came from, and what has gone stale. `grm` is a small, versioned CLI that
installs a governed memory into an existing repository and enforces it.

> **Status: v0.3.** Entry level of the model: enforced change control,
> provenance in front matter, instruction/data separation, expiry and
> reconfirmation. See [docs/ROADMAP.md](docs/ROADMAP.md).

## The idea in four rules

1. **Agents propose, humans approve.** Normative entries (rules, decisions,
   conventions) count as instructions only once a human has approved them
   through a reviewed change. Deletion is replaced by invalidation (`invalid_from`).
2. **Provenance sits next to the claim.** Each entry's front matter says who
   produced it (`provenance`, `source`, `added`) and, separately, whether a
   human approved it (`status`).
3. **Instructions only from approved entries.** Everything else is data.
4. **Nothing silently lives forever, nothing silently disappears.** Unapproved
   proposals expire (30 days by default); unanchored rules need reconfirmation
   (about 6 months by default) and are otherwise proposed for invalidation.

The reasoning behind them is the conceptual model: [design/model.md](design/model.md).

## Install into a repository

```sh
pipx install git+https://github.com/vvidman/governed-repo-memory@v0.3.0
cd your-repo
grm init --dry-run --owner @you     # see the plan
grm init --owner @you               # apply it
```

What `grm init` adds, and nothing else:

| Path | What |
| --- | --- |
| `knowledge/` | the memory: categories, templates, `memory.config.yaml`, generated `index.yaml` files |
| `AGENTS.md` | a marked *memory protocol* block, appended (the file is created if missing) |
| `.github/CODEOWNERS` | a marked block naming the human approvers, appended |
| `.github/workflows/grm.yml` | a thin workflow calling the pinned reusable workflows of this repository |

Existing files are never overwritten: blocks are appended once and updated in
place on later runs; files that exist are skipped. Running it twice changes
nothing.

**Repositories built from
[contributor-knowledge-base-templates](https://github.com/vvidman/contributor-knowledge-base-templates)**
are detected (`docs/index.yaml` with categories) and adopted in place: `docs/`
stays the memory folder, metadata moves from the indexes into front matter,
and every normative document starts as `proposed` until a human approves it.
Details and the review workflow: [docs/adoption.md](docs/adoption.md).

Then turn on the gate on the platform: [docs/binding-github.md](docs/binding-github.md).

## Daily use

```sh
grm index          # regenerate indexes after editing entries
grm validate       # schema, categories, index freshness
grm review         # normative entries awaiting approval
grm triage --report triage.md        # evidence from the code, via an agent of your choice
grm approve --category conventions   # humans only, in a reviewed pull request
grm instructions   # what counts as an instruction today
```

A full sample host repository: [examples/sample-host](examples/sample-host).

## Versioning

`grm` follows semantic versioning, and the memory format is versioned
separately (`schema` in `memory.config.yaml`). Within a schema version, newer
`grm` releases keep accepting what older ones accepted. The rules:
[docs/COMPATIBILITY.md](docs/COMPATIBILITY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## Tool-agnostic by design

The model relies on five capabilities of the medium (atomic change with
metadata, immutable history, content addressing, pre-merge gate, server-side
enforcement), not on a product. git + GitHub is the reference binding. The
core of `grm` reads only files; git and GitHub specifics live in
`src/grm/bindings/` and the workflows. Where the platform provides a
mechanism (protected branches, required checks, scheduling), the binding uses
it instead of reimplementing it.

## Development

```sh
pip install -e ".[test]"
python -m pytest -q
```

## License

MIT, see [LICENSE](LICENSE).
