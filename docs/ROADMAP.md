# Roadmap

v0.2 covers the entry level of the model. The items below are deliberately not
built yet. Reserved names are listed so that later versions stay compatible.

| Item | Principle | Plan | Reserved |
| --- | --- | --- | --- |
| **Episodes** | 3 | Immutable per-task record of an agent session (machine-collected facts + short agent rationale + anchors), written by agent lifecycle hooks; human side via a `Why:` commit trailer on sensitive areas. Episodes are data, never instructions. | `<root>/episodes/` (not a category yet), `provenance: agent` |
| **Anchors and computed staleness** | 2 | Entries reference code (`path#symbol@rev`) and store an input hash; a scheduled run marks entries suspect when inputs change. Anchored entries skip time-based reconfirmation (already implemented). | `anchors` front matter key (accepted, not evaluated) |
| **Deterministic skeleton** | 1 | Machine extractors (e.g. tree-sitter based code maps) produce the structure; output carries `provenance: machine`. A code-only Graphify pass is a candidate extractor. | `provenance: machine` |
| **Dreaming** | 4 | Scheduled consolidation that links episodes to the skeleton, finds patterns by rules, and only *proposes* promotions through the gate. | proposal label |
| **`grm triage`** (next) | 2, 4 | Review assist for the approval backlog: for each proposed normative entry, a configurable, AI-agnostic agent command looks for evidence in the code and sorts entries into *supported* (with code locations), *contradicted* and *no evidence*, in a report. It never approves; humans approve supported entries in batches, contradicted ones first. Found locations become proposed anchors. Entries under triage are data to the agent, not instructions. Agent-specific skills only as thin adapters. | `agent_command` config key |
| **Measurement** | – | Replay study on a public repository: does the memory improve agent outcomes, at what cost. | – |
| **PyPI release** | – | Publish `governed-repo-memory` once the CLI settles; git tags until then. | – |

Out of scope: task orchestration, tool-specific instruction layers,
organisation-wide rules.
