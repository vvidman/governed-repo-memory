# Reference binding: git + GitHub

The model asks for capabilities; this binding maps them to native GitHub
mechanisms. Nothing here is reimplemented in the tooling if GitHub already
provides it.

| Model element | GitHub mechanism | File |
| --- | --- | --- |
| Human approvers of normative memory | `CODEOWNERS` | `.github/CODEOWNERS` |
| Server-side gate | Branch ruleset on the default branch | repository settings (below) |
| Synchronous checks | Required status check `memory-check` | `.github/workflows/memory-check.yml` |
| Proposal | Pull request (label `memory-proposal` for agent proposals) | – |
| Expiry of proposals (fail-closed) | Scheduled workflow closes labelled pull requests older than the expiry period | `.github/workflows/memory-maintenance.yml` |
| Reconfirmation | Scheduled workflow opens one batched invalidation pull request | same |
| "When did we know" | Commit history | – |

## Turning the gate on

The files alone do not enforce anything. A repository admin has to set:

1. **Settings → Rules → Rulesets → New branch ruleset**, target the default branch:
   - *Require a pull request before merging*, with *Require review from Code Owners*
     and at least one approval;
   - *Require status checks to pass*: add `memory-check`;
   - *Block force pushes* and *Restrict deletions* (immutable history);
   - keep the bypass list empty, or limited to people who accept that bypassing
     is visible in the audit log.
2. Replace the owners in `.github/CODEOWNERS` (this repository's maintainer)
   with your own users or teams. `python -m grm validate --binding github`
   warns while the `@your-handle` placeholder remains.
3. For the scheduled workflow, create a GitHub App (or fine-grained token) with
   contents, pull requests and issues write access, and store its token as the
   `MEMORY_BOT_TOKEN` secret. Pull requests opened with the default
   `GITHUB_TOKEN` do not trigger other workflows, so `memory-check` would never
   run on them. Make sure the bot's commit identity matches `agent_identities`
   in `memory.config.yaml`.

## What each layer guarantees

- **Required code-owner review** is the gate. It is the only layer an agent
  cannot pass on its own, provided agents do not hold approver rights.
- **`memory-check`** blocks what review tends to miss: proposed normative
  entries (`status: proposed`), deleted or moved-out normative entries, stale
  indexes, missing provenance. It also rejects commits by configured agent
  identities that set `status: approved` or remove `invalid_from`. Commit
  identities can be forged, so this is defence in depth, not the gate.
- **The `grm/` folder and the workflows are code-owned too**, so a pull
  request cannot weaken the checks it is judged by without a code owner seeing it.

## Known limits

- **Solo maintainers:** GitHub does not count an author's own approval. Either
  add a second approver, or allow yourself as a ruleset bypass actor and accept
  that the gate becomes a deliberate pause, not independent control.
- **Agents acting under a human account** (for example a local coding agent
  pushing as the developer) are indistinguishable from that human in commit
  metadata. Prefer a separate bot identity for agents that open pull requests.
- **Expiry counts from creation**, not from last activity: a long discussion
  without approval still expires. Reopen to continue.
- **SHA-256 repositories:** `actions/checkout` initialises a SHA-1 repository and
  fails on them, so the workflows check out with a plain `git clone`, which
  detects the object format. It works for SHA-1 repositories as well.
- Actions are referenced by major version for readability; pin them to full
  commit SHAs in production repositories.

## Other platforms

Rewrite this table and the `.github/` files; keep `knowledge/`, the front
matter and `grm/` core. Where a platform lacks a pre-merge gate, principle 4
degrades to detect-and-revert; where it lacks server-side enforcement, the gate
can be bypassed and this has to be stated.
