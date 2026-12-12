---
title: Running the memory tooling
category: toolchain
covers: [grm, validate, index, review, triage, approve, reconfirm, instructions, cli]
provenance: human
source: governed-repo-memory example
added: 2026-12-12
---

# Running the memory tooling

Install: `pipx install git+https://github.com/vvidman/governed-repo-memory@v0.3.0`
(or `pip install` into a virtual environment).

| Command | What it does |
| --- | --- |
| `grm index` | Regenerates every `index.yaml` from front matter. |
| `grm validate` | Checks schema, categories and index freshness. |
| `grm validate --base <rev>` | Also checks a change range: no deleted normative entries, no agent commit that sets `approved` or removes `invalid_from`. |
| `grm review` | Lists normative entries awaiting human approval, by category. |
| `grm triage --report triage.md` | Asks the configured agent for code evidence per pending entry; report only, never approves. |
| `grm approve --category <name>` | Approves them (humans only; commit as yourself, merge through review). |
| `grm instructions` | Lists the entries a reader may take as instructions today; flags overdue ones as uncertain. |
| `grm reconfirm --apply --report out.md` | Proposes invalidation for overdue entries (used by the scheduled workflow). |
