# Versioning and compatibility

Two things are versioned separately:

| What | Version | Where |
| --- | --- | --- |
| The `grm` tool (CLI, reusable workflows) | semantic version, e.g. `0.2.0` | git tag `v0.2.0`, `grm --version` |
| The memory format: `memory.config.yaml`, front matter keys, generated `index.yaml`, managed blocks | integer **schema**, currently `1` | `schema:` in `memory.config.yaml`, `version:` in generated indexes |

## Promises

Within one schema version:

1. **Nothing that validated becomes invalid.** A newer `grm` accepts every
   memory folder an older `grm` of the same schema accepted. New checks start
   as warnings; they become errors only with a new schema version.
2. **New keys are optional.** New front matter or config keys always have a
   default. Unknown keys produce a warning, never an error, so an older `grm`
   can read memory written for a newer minor release. Host-specific keys can be
   declared in `extra_keys` to silence the warning.
3. **Meanings do not change.** A key or value keeps its meaning (for example
   `status: approved`, `invalid_from`). Renaming or redefining one requires a
   new schema version.
4. **Generated files are disposable.** `index.yaml` files may gain fields in a
   minor release; they are regenerated with `grm index`, never edited.

Across schema versions:

5. **A newer schema is refused, not guessed.** `grm` stops with an error when
   `schema` is higher than it supports, and asks for an upgrade.
6. **Migration is explicit.** A new schema ships with a migration command and
   notes in `CHANGELOG.md`. A `grm` release reads the current and the previous
   schema, so hosts can upgrade the tool first and migrate later.
7. **Deprecation before removal.** Anything to be removed is deprecated, with a
   warning, for at least one minor release first.

## Tool versions

- **Patch** (`0.2.x`): fixes only.
- **Minor** (`0.x.0` before 1.0, `1.x.0` after): new commands, options,
  warnings and optional keys; may raise the supported schema.
- **Major**: may drop support for an old schema or change the CLI.
- Before 1.0, a minor release may also change CLI options, but never the
  promises on the memory format above.

## Pinning

`grm init` pins the workflow to its own tag (`--grm-version`). Upgrade by
changing the tag in `.github/workflows/grm.yml` (and your local install). The
pin also protects the gate: a pull request in the host cannot change the
checker it is judged by.

## History

- **Schema 1** (grm 0.1–0.2). grm 0.1 kept `memory.config.yaml` at the
  repository root with `version:` and `root:` keys; grm 0.2 still reads that
  layout. grm 0.2 moved the file into the memory folder and renamed `version`
  to `schema`.
