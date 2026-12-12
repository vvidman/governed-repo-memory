---
title: Running the memory tooling
category: toolchain
covers: [grm, validate, index, reconfirm, instructions, cli]
provenance: human
source: governed-repo-memory template
added: 2026-12-12
---

# Running the memory tooling

Requires Python 3.10+ and PyYAML (`pip install -e .`, or `pip install pyyaml`).

| Command | What it does |
| --- | --- |
| `python -m grm index` | Regenerates every `index.yaml` from front matter. |
| `python -m grm validate` | Checks schema, categories and index freshness. |
| `python -m grm validate --base <rev>` | Also checks a change range: no deleted normative entries, no agent commit that sets `approved` or removes `invalid_from`. |
| `python -m grm instructions` | Lists the entries a reader may take as instructions today; flags overdue ones as uncertain. |
| `python -m grm reconfirm --apply --report out.md` | Proposes invalidation for overdue entries (used by the scheduled workflow). |

Agent identities for the change-range check are set in `memory.config.yaml`.
