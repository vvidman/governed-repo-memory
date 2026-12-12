# The model in brief

A shared memory of a code repository is trustworthy when every claim's origin
is visible, its staleness is computed, an agent's reasoning is not lost, the
part that prescribes behaviour changes under the same change control as code,
and readers accept instructions only from that approved part.

The model guarantees visibility and control, not truth.

## Framing conditions

- **AI-agnostic:** no principle depends on a specific AI tool, model or language.
- **Tool-agnostic medium:** the model relies on capabilities, not products
  (see below). git + GitHub is a reference binding.
- **Reuse the platform:** if the medium provides a needed mechanism, use it;
  do not rebuild it in the model.
- **Repository scope:** rules for one repository, not across an organisation.

## Five principles

| # | Principle | In this version |
| --- | --- | --- |
| 1 | **Provenance is visible.** Every entry says who or what produced it (human, agent, machine, generated) and from what. | `provenance`, `source`, `added` in front matter; required by `grm validate`. |
| 2 | **Staleness is computed.** Derived knowledge stores its inputs; a change marks it suspect. Unanchored rules get time-based reconfirmation. | Reconfirmation only (`reconfirmed`, `reconfirm_after_days`, scheduled proposal). Anchors and hashes: later. |
| 3 | **An agent session's reasoning is not lost.** A hook writes an immutable episode at the end of a session. | Not yet (see ROADMAP). |
| 4 | **Normative knowledge is under change control.** AI proposes, rules filter, humans decide. Deletion happens as invalidation, through the same gate. Fail-closed when review lapses. | Required code-owner review, required check, no deletion, `invalid_from`, proposals expire. |
| 5 | **Instructions come only from approved sources; context is targeted.** Everything else is labelled data. | `AGENTS.md` memory protocol, `grm instructions`, generated indexes for progressive loading. |

## Capabilities required from the medium

| Capability | Needed for | Reference binding (git + GitHub) |
| --- | --- | --- |
| Atomic change unit with metadata | provenance, reasoning | commit, trailers |
| Immutable history | audit, "when did we know" | commit history, no force-push on the default branch |
| Content addressing | staleness | blob and tree hashes (or computed by the tool) |
| Pre-merge gate | change control | pull request with required status check |
| Server-side enforcement | gate cannot be bypassed from a client | branch ruleset, `CODEOWNERS` |

Portable: the knowledge files and their front matter. Bound to the platform:
gate configuration, code owners, workflows, bot identity. Changing platforms
means rewriting the binding, not the principles.

## What this does not claim

- A label does not make a claim true, and data marking does not stop prompt
  injection; the closed instruction source reduces it.
- A single developer approving their own proposals gets a deliberate pause,
  not independent control.
- Whether the memory improves agent outcomes is an empirical question, to be
  measured on a working system.
