---
title: Writing memory entries
category: conventions
covers: [memory, knowledge, front matter, provenance, proposal, invalidation]
provenance: human
source: governed-repo-memory template
added: 2026-12-12
status: approved
---

# Writing memory entries

## Purpose
Every entry states where it came from and whether a human approved it, so that
readers (people and agents) can tell instructions from data.

## Rules
- One topic per file, in the folder of its category. Normative categories
  (`adr`, `rules`, `architecture`, `conventions`) prescribe behaviour; the
  others describe.
- Fill the front matter from the category's `_template.md`. `provenance` says who
  produced the content (`human`, `agent`, `machine`, `generated`), `source` says
  which person, session or tool, `added` says when.
- Agents write normative entries only as proposals: `status: proposed`, on a
  branch, in a pull request. A human approver sets `status: approved`.
- Never delete a normative entry. Set `invalid_from` (and `superseded_by` if a
  new entry replaces it) through the same review.
- To keep an entry after its reconfirmation date, set `reconfirmed` to the date
  a human checked it.
- Do not edit `index.yaml` files. Run `python -m grm index`.

## Exceptions
None.
