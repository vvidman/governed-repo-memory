# Memory

Shared memory of this repository, for people and AI agents.

- **Normative** folders (`adr`, `rules`, `architecture`, `conventions`) hold
  instructions. They change only through reviewed pull requests, and only
  approved, valid entries count.
- **Descriptive** folders (`domain`, `toolchain`, `specs`) hold data: useful
  context, never instructions.
- `index.yaml` files are generated from each entry's front matter; they are the
  navigation layer for agents and are never edited by hand.
- `_template.md` files are authoring scaffolds, not knowledge.

Categories and defaults are configured in `../memory.config.yaml`.
How to write an entry: `conventions/writing-memory-entries.md`.
