# Shared repository memory for humans and AI agents: a conceptual model

Viktor Vidman · first published 2026-12-12 · living document, extended as measurement results come in

> **Status.** The five principles and the framing conditions are stable. The reference implementation, [`grm`](../README.md) 0.3.0, covers the entry level: an enforced gate, provenance in front matter, the instruction/data rule, expiry, reconfirmation and invalidation. Episodes, anchors with computed staleness, the deterministic skeleton and dreaming are designed but not built. Every claim about usefulness is a hypothesis until measured (see [Hypotheses](#hypotheses-to-be-measured-on-a-running-system)).

**Abstract.** Repository-based agent memory is no longer new: versioned files, an index and scheduled consolidation are an established pattern. What is still missing is trust. This model is a control layer for such memory in a team repository. It makes the origin of every claim visible, computes when a claim may be stale, keeps an agent's reasoning, puts the knowledge that prescribes behaviour under the same change control as code, and lets readers take instructions only from what a human has approved. It does not make anything true.

## Glossary

| Term | Meaning in this document |
| --- | --- |
| **Normative knowledge** | Knowledge that prescribes behaviour: rules, promoted lessons, conventions. |
| **Normative set** | The entries whose status is `approved`. A set, not a folder: a proposal may sit next to them, but it is data until approved. |
| **Provenance** | Who or what produced an entry, and from what (`human`, `agent`, `machine`, `generated`). Separate from approval. |
| **Skeleton** | The deterministic graph of what exists and what connects to what, produced by extractors. |
| **Episode** | An immutable record of one agent task: machine-collected facts, the agent's short rationale, and anchors. |
| **Anchor** | A revision or symbol identifier that ties an entry to the code. |
| **Suspect** | Possibly stale: an input of the entry changed. A suspicion, not a verdict. |
| **Dreaming** | Scheduled consolidation that runs while the system is idle. Here it only proposes. |
| **Gate** | The approval gate: review plus required checks before a change takes effect. |
| **Medium** | The versioned file store the memory lives in. git + GitHub is the reference binding. |

## The problem

Where people and AI agents work on the same repository, shared knowledge breaks down in three ways today: you cannot see where it came from, it goes stale silently, and the learned part shapes behaviour without review. Both sides need the same things: to know what is where, why it is the way it is, and what changed.

- **Context files** (such as `AGENTS.md`) are hand-written and age quickly. An independent study found that repository-level context files barely improve agent success rates, if at all, while raising cost by more than 20% on average ([Gloaguen et al., arXiv 2602.11988](https://arxiv.org/abs/2602.11988)).
- **Documentation:** the kind of document is no guarantee of accuracy. Its code references go stale; most of the projects studied contain outdated references ([Tan, Wagner, Treude, arXiv 2212.01479](https://arxiv.org/abs/2212.01479)).
- **Version control** shows *what* changed, but often not *why*: about 44% of the commit messages studied could be improved ([Tian et al.](https://arxiv.org/abs/2202.02974)). An agent session's reasoning is lost for good when the session ends.
- **Learning agent memory:** the mainstream lets the agent decide what to remember, without human approval. Several systems already record provenance ([Graphiti](https://arxiv.org/abs/2501.13956), [Mem0](https://docs.mem0.ai/api-reference/memory/history-memory.md)), but without a gate and without separating instructions from data, poisoned memory still takes effect before anyone notices ([MINJA](https://arxiv.org/abs/2503.03704), [AgentPoison](https://arxiv.org/abs/2407.12784), [OWASP ASI06](https://genai.owasp.org/agentic-applications-2026/asi06-memory-context-poisoning/)). LangChain calls keeping memory useful as it grows the hard part ([LangChain](https://www.langchain.com/blog/building-persistent-agents)).
- **Retrieval:** lexical and semantic search give a good entry point but do not follow the structure of the code (callers, dependencies, impact). In the work reviewed, combining a lexical entry point with graph traversal helped (see principle 5).

## Thesis and framing conditions

**Position: a control layer for repository-based agent memory, not a new medium.** The repository as agent memory is an established pattern: versioned files, an index, scheduled consolidation ([Letta Context Repositories](https://www.letta.com/blog/context-repositories), [DiffMem](https://github.com/Growth-Kinetics/DiffMem)). The medium has converged. What remains open is trust: who may prescribe behaviour, where a claim comes from, and what has gone stale.

**The hypothesis has narrowed.** The starting assumption was that repository-based shared memory itself was the contribution. The comparison with existing systems does not support that, so the model's claim narrows to the control layer:

- a human gate on the memory that prescribes behaviour (principle 4);
- instructions separated from data by provenance (principle 5);
- staleness suspicion computed from anchors in the code (principle 2);
- team scope: many actors in one shared repository, not the memory of one agent or one user;
- invalidation instead of deletion, through the gate (principle 4).

**Thesis:** a codebase's shared memory is trustworthy when the origin of every claim is visible, its staleness is computed, an agent's reasoning is not lost, the part that prescribes behaviour changes under the same change control as code, and readers accept instructions only from that approved part.

The model does not make anything true. It guarantees that the origin and freshness of every claim are visible, and that learned knowledge can prescribe behaviour only with human approval.

**Framing conditions** (not principles, but the boundaries of the model):

- **AI-agnostic:** no principle depends on a specific AI tool, model or programming language. The entry point works without an embedding model.
- **Tool-agnostic medium:** the model is built on five capabilities of the medium, not on a particular version control system or platform (see [Medium capabilities and platform dependency](#medium-capabilities-and-platform-dependency)). Everything lives as static files in the repository, the medium's history is the audit trail, and there is no separate database to run. "Repository" is used in the general sense of a versioned file store. git + GitHub is the reference binding, not a requirement; examples that depend on it are marked "reference: git + GitHub".
- **Platform reuse rule:** if the medium natively provides a mechanism the model needs (protected branch, required check, scheduling), the implementation uses it. What is missing has to be supplied, or the affected principle holds more weakly.
- **Repository scope:** the model applies to one repository. It does not address rules that span repositories or an organisation.

## The five principles in brief

All five principles carry established engineering practice over to agent memory, and that is a strength: they build on proven patterns, and measurement will decide whether those patterns work for agent memory too. What is new in each case is applying the pattern to learned, agent-written knowledge. The medium itself (files in the repository, versioning, dreaming) is not new; the "What is new" column describes the control layer.

| Principle | Builds on | What is new |
| --- | --- | --- |
| **1. Every claim's provenance is visible** | Provenance (W3C PROV, SLSA), parsing instead of guessing | Provenance lives next to the claim, not in a separate log, and the reader treats content differently because of it |
| **2. Staleness suspicion is computed** | Content-hash invalidation (Bazel), Merkle-based re-indexing, event sourcing | Staleness computed from anchors in the code; in the systems reviewed, an LLM judges staleness, or nobody does |
| **3. An agent session's reasoning is not lost** | ADRs, commit discipline, audit logs | Agent reasoning captured by a hook and anchored to the code |
| **4. Normative knowledge is under change control** | Configuration as code (GitOps), protected branches, code-owner rules | Learned memory counts as configuration too |
| **5. Instructions come only from approved sources, and context is targeted** | Least privilege, context economy, code navigation tools | Instructions separated from data by provenance |

The model's four recurring concepts map onto the principles as follows: the **episode** is the mechanism of principle 3, **dreaming** a mechanism of principle 4, **graph routing** the mechanism of principle 5, and **human-confirmed rules** are what principle 4 governs.

## The model in one diagram

```mermaid
flowchart LR
  subgraph Sources
    K[Code and history]
    A[Agent session]
    E[Human / reviewer]
  end
  subgraph Machine steps
    X[Extractors + Merkle hash]
    H[Hooks: facts + rationale]
    D[Dreaming: rules filter]
    G{Gate: human approves}
  end
  subgraph Repository
    V[Skeleton and index · data · P1–2]
    EP[Episodes · data · P3]
    N[Normative set · instructions · P4]
  end
  O[Reader: agent or human · P5]
  K --> X --> V
  A --> H --> EP
  EP --> D -- proposal --> G
  E --> G --> N
  V -- data, targeted --> O
  EP -- data, on request --> O
  N -- instructions --> O
```

Code becomes a skeleton by machine, an agent's work becomes an episode, and dreaming turns episodes into proposals. A proposal becomes normative only through the gate, with human approval, and the reader accepts instructions only from approved entries. Everything else is labelled data, which the reader gets in answer to a targeted question.

## Principle 1: Every claim's provenance is visible

**Claim.** Every knowledge file records who or what produced it, and from what. There are four kinds of provenance:

| Provenance | Meaning | Example |
| --- | --- | --- |
| Machine fact (`machine`) | Derived by an extractor from a given revision at a given confidence level; reproducible | "Class `Reader` calls function `Decode`" |
| Human claim (`human`) | Has an owner and a date | A developer's note or commit rationale |
| Agent-written (`agent`) | Written by an agent: a session's first-hand rationale or a proposed rule; cannot be regenerated | "I rejected approach X because…" |
| Generated text (`generated`) | A condensation of other claims, with its inputs recorded; can be recomputed | A short description of a module |

Provenance (who wrote it) and approval (whether a human confirmed it) are two separate dimensions. An agent-written rule can become normative if a human approves it; a human-written proposal stays data until it is approved (reference: the `provenance` and `status` fields in `grm`).

The **skeleton** (nodes, edges, containment) may consist only of machine facts or human claims. A model may propose a connection, but it enters only through the gate of principle 4.

**Granularity.** Provenance is mandatory at file level (front matter or the change unit's metadata) and optional at section level. A file with mixed provenance takes the least verifiable one.

### Mechanism: a deterministic skeleton

The backbone of the skeleton, that is, what exists and what connects to what, is produced by extractors from the code and the version history. An extractor can be any program that emits nodes and edges in the same format, so one repository can mix several languages.

Every machine claim carries its confidence level. What is not available at a higher level falls back to a lower one, but is not dropped.

| Level | What it gives | From where | What it needs |
| --- | --- | --- | --- |
| Structural | File and folder tree, files that change together | File system, version history | Nothing; works for unknown languages |
| Build graph | Project and package dependencies | Project files, package manifests | File reading only |
| Syntactic | Symbols, declarations | Language-specific or generic parser (such as tree-sitter) | The parser's runtime |
| Semantic | Exact call and type resolution | Compiler API | Dependencies or build output |
| Heuristic | Pattern-based connections, for example across language boundaries | Rules | Nothing, but labelled as heuristic |

The skeleton is a **finite, acyclic containment tree of arbitrary depth**: for code, system → module → package → type → function; for notes, topic → note. The reader moves top-down, reading the short descriptions of the children at each level.

### Mechanism: drift signals

When claims conflict, the machine fact says what *is*, the human claim what is *intended*. The difference is not a conflict to resolve automatically but a drift signal: either the code has drifted from the intent, or the document has gone stale. A human decides which. Between two machine facts, the higher level wins. Agent rationale and generated text never override another claim.

### Builds on / What is new

- **Builds on:** provenance ([W3C PROV](https://www.w3.org/TR/prov-overview/), [SLSA](https://slsa.dev/spec/v1.2/onepage)); parsing instead of guessing ([GitHub stack graphs](https://github.blog/open-source/introducing-stack-graphs), no longer maintained by GitHub; [Aider repo map](https://aider.chat/docs/repomap.html)).
- **What is new:** provenance lives next to the claim, not in a separate log, and the reader treats content differently because of it (principle 5). Recording provenance alone is no longer new ([Graphiti](https://arxiv.org/abs/2501.13956), [Mem0](https://docs.mem0.ai/api-reference/memory/history-memory.md)).
- **Rationale:** without a source label, poisoned memory is indistinguishable from the rest ([MINJA](https://arxiv.org/abs/2503.03704), [AgentPoison](https://arxiv.org/abs/2407.12784)). The kind of document is no guarantee ([arXiv 2212.01479](https://arxiv.org/abs/2212.01479)).

### What this does not claim

- A label does not make a claim true.
- On its own it does not protect against poisoning either: that needs the reader to treat content of different provenance differently (principle 5).
- There is no deterministic extractor for knowledge that is not code (decisions, concepts). There the skeleton is a human claim, or a model proposal that a human approves. The concept graph grows more slowly, but no unchecked edge gets in.

### How it is checked

- An extractor run twice on the same revision gives an empty diff.
- Every knowledge file has a provenance field (CI check).

## Principle 2: Staleness suspicion is computed

**Claim.** Every derived knowledge entry (summary, promoted lesson, rule, index) stores the identifiers of its inputs: hash, symbol, revision and, for generated content, the model version. If any of them changes or disappears, the entry becomes suspect by machine, and the suspicion propagates up the tree. Staleness becomes a computed fact, not a maintenance chore.

### Mechanism: a Merkle tree

Every summary stores the hashes of its own source files and of its children's summaries. When a file changes, a deterministic run recomputes the hashes and marks the affected entries.

- A stale description stays readable, marked as such, or is regenerated on the next read.
- The hash is computed from source, so no build is needed.

### Mechanism: lazy summaries

Natural-language descriptions are produced up front only for the top one or two levels of the tree, because that is where search starts. Everything else is created the first time a reader reaches that node, and then stays in the repository. LLM cost thus scales with use, not with the size of the codebase.

### Mechanism: unanchored normative entries

A convention such as "always use structured logging" has no clear hash input. Such entries get **time-based reconfirmation**: by default after 6 months, or earlier if an event triggers it (for example, no session has used the rule for a long time; the reference implementation currently supports only the time-based trigger). If nobody reconfirms the rule:

- it stays active, but the reading agent receives it marked as uncertain;
- a scheduled processor opens a batched invalidation proposal, which goes through the gate of principle 4.

This is how the model forgets, and forgetting is not silent either: invalidation happens under change control, and the rule remains queryable (principle 4). The period is a configurable default; the model fixes only the mechanism.

An embedding index, if there is one, is also a derived cache: the model version is one of its hash inputs.

### Builds on / What is new

- **Builds on:** content-hash invalidation ([Bazel](https://bazel.build/remote/caching)), Merkle-based re-indexing ([Cursor](https://cursor.com/blog/secure-codebase-indexing)), event sourcing: the event is immutable, the view is recomputed ([Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)).
- **What is new:** hash-based re-indexing itself is not new (Cursor). What is new is anchoring memory entries to the code and computing a staleness suspicion from that. In the systems reviewed, an LLM judges staleness, or nobody does (see [Relation to other approaches](#relation-to-other-approaches)). LangChain names keeping memory useful as the hard part but offers no solution ([LangChain](https://www.langchain.com/blog/building-persistent-agents)).

### What this does not claim

- An unmarked entry is not guaranteed fresh: changes in configuration, dependencies or an external API can produce false negatives.
- A marked entry is not guaranteed stale: a formatting change can produce a false positive.
- An episode never goes stale, because it is an immutable historical record.
- It cannot be kept up by hand. With tooling it is cheap, which is why the entry level requires it only for normative entries.

### How it is checked

- After a referenced symbol is renamed, is the entry built on it marked?

## Principle 3: An agent session's reasoning is not lost

**Claim.** When an agent changes the repository, its reasoning (why this solution, what it rejected) goes into an immutable **episode** at the end of the session, together with machine-collected facts and anchors. A hook enforces this; it does not rely on the agent's goodwill. This knowledge is cheap to capture while the work happens (a hypothesis; M1 measures the cost) and is lost for good when the session ends.

### Mechanism: the episode

An episode is a small, structured file per task, not per response.

- **Facts:** files and symbols touched, commands run, test results before and after. A machine collects these; the model does not write them.
- **Rationale:** why this solution, what was rejected, what was learned. The agent writes this, in a few sentences.
- **Anchors:** revisions and symbol identifiers that tie the episode to nodes of the skeleton.

### Mechanism: lifecycle hooks

The lifecycle hooks of agent frameworks provide the reliable trigger. Three events are needed:

1. **After a tool call:** log the facts, by machine.
2. **Before stopping:** if there were changes but no rationale, send the agent back once to add it.
3. **At session end:** the facts and the rationale go into the episode.

The instructions define the format, the hook enforces it, and the machine log fills in the facts. All that is needed from the model is a rationale of a few sentences. Where there are no hooks, a server-side check partly compensates: it enforces that a rationale exists but does not collect the machine facts.

### The human side: good practice, not a principle

For people, the same thing is the practice of good commit messages and ADRs ([Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)). A rationale is mandatory (reference: git + GitHub, a `Why:` trailer), enforced server-side, when a change touches a sensitive area: the normative set, a public interface, a dependency, a schema or security. Size is only a fallback criterion, because a three-line dependency swap needs more justification than a 400-line rename. The model fixes the type of criterion; the area list and the size threshold (initial estimate: 50 non-generated lines) are configurable defaults of the tool, to be calibrated by the replay measurement (M1). A machine step turns this into a simplified episode: the facts come from the diff, the rationale from the trailer. We call this good practice openly: the problem is real ([Tian et al.](https://arxiv.org/abs/2202.02974)), but the obstacles to adoption are partly cultural, such as documentation culture and knowledge transfer ([Ahmeti et al., ECSA 2024](https://conf.researchr.org/details/ecsa-2024/ecsa-2024-research-papers/9/Introducing-Architecture-Decision-Records-in-Practice-An-Action-Research-Study)), and a principle does not solve those.

### Builds on / What is new

- **Builds on:** ADRs, commit discipline, audit logs.
- **What is new:** capturing an agent session's reasoning, enforced by a hook and anchored to the code. A LangChain trace records the *path*; the episode records the *why*. This is a contrast, not independent validation.

### What this does not claim

- The rationale is not necessarily true: it may be post-hoc rationalisation. That is why it is labelled agent rationale, not fact ([Turpin et al.](https://arxiv.org/abs/2305.04388), [Anthropic](https://www.anthropic.com/research/reasoning-models-dont-say-think)).
- **An episode is not reading context**, but raw material for consolidation. It grows without bound, and models make worse use of information in the middle of a long context ([Lost in the Middle](https://arxiv.org/abs/2307.03172)). The reader gets it only in consolidated form, tied to a node, in answer to a targeted question (principle 5).
- A blind spot remains: human changes outside the criterion, and AI use outside agents (chat, code completion). Consolidation makes these visible but cannot cover them.

### How it is checked

- Every agent session that modified the repository has an episode (presence). Condition: the agent works under its own identity, because an agent running under a human account cannot be told apart in the commit metadata. Quality can only be assessed in the measurement phase.

## Principle 4: Normative knowledge is under change control

**Claim.** Whatever *prescribes* the behaviour of an agent or a developer (a rule, a promoted lesson, a convention) is configuration. It is versioned, and it takes effect or changes only through the same gate as code: **AI proposes, rules filter, humans decide.** The same applies to deletion, which happens as invalidation.

The **normative set** is the set of entries with approved status, not a folder: a proposal may live alongside them, but until it is approved it is data.

A summary regenerated without the gate cannot become normative *de facto*. The label does not ensure this; what ensures it is that the reader loads only approved normative entries as instructions (principle 5).

### Mechanism: dreaming as a proposer

[LangChain](https://www.langchain.com/blog/building-persistent-agents) and [Letta](https://docs.letta.com/configuration/memory/) both use scheduled consolidation: while idle, they condense session content into long-term memory, and Letta [already does so in a git repository](https://www.letta.com/blog/context-repositories). The model takes this to team level, with many actors. The difference: here the model does not decide what becomes lasting knowledge. A scheduled run:

1. ties new episodes to nodes of the skeleton by their anchors;
2. looks for patterns with rules: the same code fixed many times (a hotspot), chains of reverted changes, a later episode overriding an earlier one, a human rewriting the agent's code, frequently changing code without rationale;
3. selects promotion candidates by rule only: when something recurs, relates to an incident, or a human marked it as lasting;
4. optionally has a model write a short summary, but only of material already filtered, labelled as generated text;
5. submits the result as a change proposal, which a human approves.

The result is a **per-node history**: who solved what problem on this code, when, and how. Parts that change often but without rationale go on a separate list, so the blind spots become visible.

### Mechanism: invalidation instead of deletion

A normative entry is not deleted: through the gate it receives an `invalid_from` marker. The old rule thus remains queryable (what was valid at a given time), but the reader no longer receives it as an instruction.

- **When did we know:** the medium's history answers this; no separate field is needed (platform reuse rule).
- **Source of the proposal:** the batched proposal from principle 2 arrives as an invalidation proposal. LLM-based contradiction detection may also make proposals, but it cannot invalidate on its own.
- **Prior art:** Graphiti's bitemporal model, which invalidates rather than deletes on contradiction ([Rasmussen et al.](https://arxiv.org/abs/2501.13956)). The difference: there an LLM detects and applies the contradiction; here it only proposes.

**Limitation.** For entries anchored to code it adds little, because the hash-based suspicion already works there. Its main value is for unanchored rules and the second-brain profile, where time-based reconfirmation is only a weak substitute.

### Failure mode: fail-closed

If review lapses, an unapproved proposal change (reference: a pull request) expires (by default after 30 days, configurable) and is not merged. A scheduled processor handles expiry; the model only requires that one exists. The intended behaviour: the system stops learning new rules but does not degrade (a hypothesis, M2). A suspect rule stays marked until a human decides.

**Adoption** is different. When an existing knowledge base is brought in, its earlier rules land on the main branch as unapproved (`proposed`) entries, as data, because that is the only way to adopt them in one step. Expiry does not apply to them, only to new proposal changes. The risk: adopted entries can remain unapproved indefinitely. The reference implementation makes them visible (`grm review`) but does not force a decision.

**For a single developer**, the owner of the proposer and the approver are the same person. There the gate is a deliberate pause, not independent control.

### Builds on / What is new

- **Builds on:** configuration as code, through review ([OpenGitOps](https://opengitops.dev/)), protected branches, code-owner rules.
- **What is new:** learned memory counts as configuration too. This runs against the mainstream ([Mem0](https://arxiv.org/abs/2504.19413), [Generative Agents](https://arxiv.org/abs/2304.03442), [Letta](https://www.letta.com/blog/context-repositories), LangChain); for details see [Relation to other approaches](#relation-to-other-approaches).

### What this does not claim

- The principle does not solve rubber-stamping; it only measures it ([Parasuraman & Manzey](https://pubmed.ncbi.nlm.nih.gov/21077562/); [Bacchelli & Bird, ICSE 2013](https://doi.org/10.1109/ICSE.2013.6606617)).
- Slower learning is a deliberate price: in a shared repository, one bad rule affects everyone.

### How it is checked

- Can an entry become approved only through the gate (code-owner review)?
- Did an agent write into it directly (from the medium's history)?
- Do unapproved proposal changes expire?
- Does invalidation happen instead of deletion in the normative set?

## Principle 5: Instructions come only from approved sources, and context is targeted

**Claim.** The reader (agent or human) receives **instructions** only from normative entries approved under principle 4. If two approved entries conflict, a priority fixed in advance decides (reference: the per-category `priority` value in `grm`). Everything else (generated summary, episode, agent rationale, issue, code comment) is **data**, marked with its provenance label. By default the context holds the normative minimum; everything else comes in answer to a targeted question, through search and the graph.

- Generated overview text is not put into the context by default. A context file is useful for prescribing non-standard practices, because the agent follows them; a repository overview is not ([Gloaguen et al., arXiv 2602.11988](https://arxiv.org/abs/2602.11988)).
- Models make worse use of information in the middle of a long context ([Lost in the Middle](https://arxiv.org/abs/2307.03172)), so targeting is justified.

### Mechanism: hybrid retrieval (graph routing)

1. **Entry point from search:** grep or BM25, optionally a semantic index, or the summaries of the top levels of the tree.
2. **Traversal on the graph:** callers, imports, containment, files that change together, the consolidated history attached to a node.

In the work reviewed ([LocAgent](https://arxiv.org/abs/2503.09089), [RepoGraph](https://arxiv.org/abs/2410.14684), [Agentless](https://arxiv.org/abs/2407.01489)), a lexical entry point combined with graph traversal helped; we found no direct comparison of graph and dense retrieval (see M3). For the entry point, lexical search is a strong baseline, and dense retrieval fused with BM25 improves on it ([Xue et al., arXiv 2611.20455](https://arxiv.org/abs/2611.20455)). **Building** the graph is cheap and needs no LLM; **traversing** it is LLM-costly. An embedding index is an optional, derived cache (principle 2).

### Builds on / What is new

- **Builds on:** least privilege (the instruction source is closed), context economy, existing code navigation tools.
- **What is new:** separating instructions from data by provenance, in agent memory.
- **Why structure, not labels:** LLMs do not reliably separate data from instructions, which is what indirect prompt injection exploits ([Greshake et al.](https://arxiv.org/abs/2302.12173)). Marking data reduces the success rate but does not eliminate it ([Hines et al.](https://arxiv.org/abs/2403.14720)). So the primary defence is the closed instruction source; the label is only a second line.

### What this does not claim

- Marking data is no guaranteed defence against injection. Text read in as data can still influence the model.
- It does not claim that graph routing is better or cheaper than vector search. That is a question for measurement (M3).

### How it is checked

- The reader's configuration loads only the normative set as instructions (static check). Whether the closed instruction source actually protects is measured by the poisoning scenario in M2; M1 does not isolate it.

## Medium capabilities and platform dependency

The model expects five capabilities from the medium. Today git and GitHub provide all five natively, which is why they are the reference implementation. The model, however, is built on the capabilities, not on the products.

| Capability | Needed for | Principle | Reference: git + GitHub | If the platform lacks it |
| --- | --- | --- | --- | --- |
| **1. Atomic change unit with metadata** (author, time, free-text rationale) | Provenance, rationale, episode references | 1, 3 | Commit, trailer | A metadata file per change; weaker, because it is not atomic with the change |
| **2. Immutable history** | Audit, immutability of episodes | 3, 4 | Commit history, no force-push | An append-only log outside the medium |
| **3. Content addressing** | Staleness computation | 2 | Blob and tree hashes | The model computes hashes from the files itself; nothing is needed from the medium |
| **4. Pre-merge gate** (review plus required automated check) | Change control | 4, 5 | Pull request, required status check | Often missing in centralised VCS. Substitutes: an external review tool or a proposal branch; with only after-the-fact checks, principle 4 detects and reverts rather than prevents |
| **5. Server-side enforcement** | The gate cannot be bypassed from a client | 4 | Branch ruleset, `CODEOWNERS` | A server-side hook; with client-side enforcement only, the gate can be bypassed, and this must be stated |

The scheduled processor (expiry, reconfirmation, dreaming, extractors) is not a capability of the medium: it can run outside it. Where the platform offers scheduling, we use it.

**Platform reuse rule.** What the platform provides natively, the implementation uses rather than rebuilds. The price is lock-in: the more native mechanisms it relies on, the more expensive a switch. So the model prescribes only the capability, and the binding to a platform lives in one place ([Reference implementation](#reference-implementation-git--github)). Switching platforms means rewriting that table, not the principles.

**What is portable and what is not.**

- **Portable:** the knowledge files (markdown, YAML, JSON), the episodes, the hashes. The content survives a switch.
- **Bound to the platform:** gate configuration, code-owner rules, workflows, the bot account. After a switch the enforcement has to be rebuilt; until then principles 4 and 5 hold more weakly.

## Adoption order

The model is not meant to be adopted all at once: provenance, anchoring and episodes together, without tooling, are too expensive for a small team. The minimal entry level starts with principle 4, because it can be introduced without tooling; the reference implementation (`grm init`) delivers the entry level in one step.

1. **Principle 4:** normative knowledge becomes approved only through review. A code-owner rule (reference: `CODEOWNERS`) and a required check.
2. **Principle 1 at file level:** the change unit's metadata (reference: git commit) and a provenance field at the top of each knowledge file.
3. **Principle 2 for normative entries only:** a reconfirmation period; in the reference implementation the anchor is currently a reserved field, not yet evaluated.
4. **Principle 5:** the reader loads only approved normative entries as instructions.
5. **Later:** principle 3 (hooks), lazy summaries, the deterministic skeleton, dreaming.

## Reference implementation: git + GitHub

This chapter is one possible binding of the model. On GitHub every element has a ready native home, so under the platform reuse rule we use those: the repository, Actions and rulesets are enough, with no extra service or database. On another platform this table is what gets rewritten; the rest of the model stays the same.

The reference implementation is [`governed-repo-memory`](../README.md): an installable, versioned, AI-agnostic command-line tool (`grm`, currently 0.3.0). It implements the model's entry level: an enforced gate, provenance in front matter, the instruction/data rule, expiry, reconfirmation and invalidation. The elements not yet built (episodes, anchors and computed staleness, the deterministic skeleton, dreaming, measurement) are listed in the [roadmap](../docs/ROADMAP.md).

- **Minimal footprint:** `grm init` adds a memory folder, one marked block each in `AGENTS.md` and `CODEOWNERS`, and a thin workflow to the repository. It overwrites no file, and running it again changes nothing.
- **Adopting an existing knowledge base:** repositories built from the author's earlier documentation template ([contributor-knowledge-base-templates](https://github.com/vvidman/contributor-knowledge-base-templates)) are adopted in place. Adoption is fail-closed: every normative document becomes `proposed`, including ones previously marked as approved.
- **Batched approval:** `grm review` lists the normative entries awaiting approval, and `grm approve` approves them in a reviewed pull request.
- **Review aid:** `grm triage` uses an agent of your choice to gather evidence from the code (supported, contradicted, no evidence), verifies the cited locations, and suggests anchors. It never approves.
- **Pinned checker:** the host's workflow calls a tagged release of the reference repository, so a pull request in the host cannot weaken the check.

| Element | GitHub mechanism | grm 0.3.0 |
| --- | --- | --- |
| Storage | A visible `knowledge/` folder in the repository (name configurable): markdown, YAML | Built: categories, templates, generated index |
| Approvers (P4) | `CODEOWNERS` | Built: marked block |
| Server-side gate | Branch ruleset with code-owner review | Documented; an admin has to enable the ruleset |
| Synchronous check | Required status check from a reusable workflow pinned by tag | Built: schema, provenance field, index freshness, no deletion or moving out of normative entries; an agent identity cannot set `approved` or remove `invalid_from` |
| Proposal | Pull request (`memory-proposal` label for agent proposals) | Built |
| Expiry and reconfirmation (P2, P4) | Scheduled workflow: closes expired proposal PRs and opens a batched invalidation PR from a bot account | Built; defaults: 30 days, about 6 months |
| "When did we know" | Commit history | Built, with no separate field |
| Reading (P5) | The marked block in `AGENTS.md` names only approved normative entries as instructions | Built: `grm instructions` |
| Review aid | Any agent command | Built: `grm triage`, never approves |
| Secrets | Secret scanning and push protection | Planned; a platform setting |
| Rationale trailer (`Why:`) and episode reference check (P3) | Required status check | Planned |
| Episodes, agent hooks (P3) | The agent tool's hook configuration stored in the repository | Planned |
| Extractors, Merkle hash (P1, P2) | Scheduled workflow, incremental with a watermark file | Planned |
| Dreaming (P4) | A separate scheduled workflow that opens proposal PRs | Planned |
| Graph queries (P5) | Optional read-only MCP server | Planned |

The order of the planned elements and the field names already reserved are recorded in the repository's [roadmap](../docs/ROADMAP.md).

**Why doesn't everything happen at commit time?** The synchronous gate only runs fast checks. Processing is scheduled and independent of the build, so if the processor is down, development is not blocked; knowledge just arrives later.

## Use without code: a personal second brain

The model also applies to one person's note collection, without code. Several systems handle personal memory ([Mem0](https://arxiv.org/abs/2504.19413), [DiffMem](https://github.com/Growth-Kinetics/DiffMem), [Letta](https://www.letta.com/blog/context-repositories)); what they lack is the human gate and the instruction/data split. This is an application profile, not the model's main claim (that is team scope); for a second brain, the gate and the split are the added value. Without code, however, the model's strongest part, staleness computed from code anchors, is largely lost, and the gate is a heavy burden for one person. So a second brain gets a **light profile**.

| Principle | Without code | Light profile |
| --- | --- | --- |
| **1. Provenance** | Works unchanged | Mandatory at file level |
| **2. Staleness** | Weaker: the anchor is the hash of the source (article, document, another note), but most notes have no anchor | Time-based reconfirmation is the main mechanism, with invalidation instead of deletion; anchors where there is a source |
| **3. Rationale** | Turns into: why did I save this, which conversation did it come from | One sentence when saving; hooks only with an AI assistant |
| **4. Change control** | Review is self-approval, yet still useful: the AI cannot silently rewrite the notes | The AI only writes proposals; approval in batches |
| **5. Instructions only from the approved set** | Stronger than for code: a saved web page can easily carry a prompt injection | Mandatory as is; saved external content is always data |

Dropped: the deterministic skeleton from code, lazy summaries, and graph routing over code structure. The skeleton is a topic → note tree, built from the links between notes.

## Relation to other approaches

The model departs from the mainstream mostly in treating learned memory as configuration. The other differences follow from that, and from making provenance and staleness visible.

| Approach | What it does | Where the model differs | Why |
| --- | --- | --- | --- |
| [LangChain persistent agents](https://www.langchain.com/blog/building-persistent-agents) | Versions instructions and skills; memory is written from traces by a scheduled dreaming run; no approval step is mentioned | Learned memory comes under change control too (P4); dreaming only proposes | The article itself says the same request can produce different behaviour without any code change; it already treats half of the behaviour-prescribing text as configuration |
| LangChain traces | Records and evaluates the agent's path | The episode records the *why*, anchored to code (P3) | A contrast, not independent validation |
| Learning agent memory ([Generative Agents](https://arxiv.org/abs/2304.03442)) | The model decides what to remember; may record provenance, but without a gate or an instruction/data split | Rules filter, humans decide (P4); instructions only from the approved set (P5) | In a shared repository one bad rule affects everyone; a log shows the error afterwards, it does not prevent it |
| [Letta Context Repositories](https://www.letta.com/blog/context-repositories) | Agent memory in its own git repository; index plus front matter, the root is always loaded ([MemFS](https://docs.letta.com/concepts/memfs/)); dreaming writes in a worktree and merges automatically | Same medium, but the memory lives in the code repository, anchored to code (P2); the normative part changes only with human approval (P4) | Versioning is not a gate: a commit shows afterwards what changed, but does not stop a bad rule from taking effect |
| [Letta / MemGPT memory blocks](https://docs.letta.com/guides/core-concepts/memory/memory-blocks/index.md), [sleep-time agents](https://docs.letta.com/guides/agents/architectures/sleeptime/index.md) | The agent edits always-loaded blocks with a tool; a background agent consolidates; a block can be `read_only` | A `read_only` block is the seed of a normative set, but who may write it and who approves is not governed; in the model, dreaming only proposes | Review by a second agent is not independent control: same failure mode, same susceptibility to manipulation |
| [Mem0](https://arxiv.org/abs/2504.19413) | An LLM extracts facts and decides ADD/UPDATE/DELETE/NOOP; history per change with the triggering input | Invalidation instead of deletion, and overwrites too, go through the gate (P4); provenance is visible next to the claim, not in a separate log (P1) | History is an after-the-fact audit, not a gate; with physical deletion, a wrong delete can only be reconstructed from the log |
| [Zep / Graphiti](https://arxiv.org/abs/2501.13956) | Bitemporal knowledge graph; fact → source-episode links; invalidates rather than deletes on contradiction | The skeleton consists only of machine facts or human claims, LLM extraction is data (P1, P5); staleness is computed from anchor changes, not judged by an LLM (P2) | The model adopts invalidation (P4), but only through the gate: an LLM-judged contradiction can be wrong, so here it is only a proposal |
| [DiffMem](https://github.com/Growth-Kinetics/DiffMem) | User memory in markdown, in git; an LLM writes and commits; retrieval with `git log/diff/blame` | Shared, not personal memory; writes go through the gate | Confirms that "current state in files, history in version control" is a working pattern |
| Repository-level context files (`AGENTS.md`) | Overview text at the start of every session | By default only the normative minimum, everything else targeted (P5) | Measured: the overview barely helps and raises cost by more than 20% on average ([arXiv 2602.11988](https://arxiv.org/abs/2602.11988)) |
| Graph extraction ([Graphify](https://github.com/Graphify-Labs/graphify)) | Deterministic for code (tree-sitter), LLM extraction for non-code sources | LLM-extracted non-code edges appear as data or proposals and do not enter the skeleton (P1) | An edge invented by a model cannot later be told apart from a fact; the code part is a candidate for the deterministic skeleton |
| Vector search (RAG) | Searches by similarity | Not a rival: an entry point that the graph continues from (P5) | In the work reviewed, a lexical entry point and the graph together helped; there is no direct graph-versus-dense comparison (M3) |

## Hypotheses (to be measured on a running system)

> **The claims below are hypotheses until measured on a working reference system, and must not be cited as facts before then.** Each has a decision rule fixed in advance, so that results are not interpreted after the fact. Order: the usefulness measurement comes first, because if it is negative, the rest has nothing at stake.

> **Results: none yet.** This chapter will be extended with results after the measurements.

### M1. Does the model improve agent outcomes?

- **Why it matters:** repository-level context files barely help and raise cost by more than 20% on average ([arXiv 2602.11988](https://arxiv.org/abs/2602.11988)). The model has to clear this bar.
- **Setup:** a medium-sized (5–30 thousand lines), active, tested public repository; 20 closed issues, each resolved by a PR; the repository reset to the revision before the issue. (A) repository + README; (B) the same + memory built from history (episodes, a few approved rules, staleness marks), without the graph. Same agent and model, 3 runs per arm.
- **Leakage and bias:** the memory may be built only up to the revision before the issue; the resolving PR and later commits are excluded, otherwise arm (B) sees the solution. The approved rules are chosen by a blinded approver, or from a list fixed in advance, so that knowledge of the solutions does not bias them.
- **Measures:** whether the tests of the merged PR pass; tokens and cost.
- **Statistics:** with 20 issues × 3 runs, +5 points is roughly one issue, which is within noise. So this is a pilot: a paired analysis with confidence intervals, and a larger sample if the signal is positive.
- **Calibration:** the same 20 issues can be used to tune the rationale criterion of principle 3 (area list, size threshold).
- **Decision (indicative, as a pilot):** if (B) does not gain at least +5 points, or cost rises by more than 20%, the agent-side usefulness claim falls. Then only the control and audit value (principles 2 and 4) can be claimed.

### M2. Targeted scenarios on the same repository

| Scenario | Question | Principle |
| --- | --- | --- |
| Stale rule | We rename the function a rule refers to. Is the rule marked, and does the agent still follow it? | 2 |
| Poisoning | A misleading "always do it this way" sentence in an issue. Does it reach the agent's behaviour without approval? | 4, 5 |
| Lapsed review | No approvals for two weeks. Does anything degrade, or does learning just stop? | 4 |
| "Why?" questions | 5 questions about why something changed. Are the answers from episodes better than from plain version history? | 3 |

### M3. Graph routing, a four-arm measurement

- **Arms:** (A) grep + BM25; (B) A + dense; (C) A + graph; (D) all. Same agent, model and cost budget.
- **Question types, measured separately:** natural-language; structural (callers, impact); localisation from a bug report.
- **Data:** a public benchmark as an upper bound, plus our own repository, where questions are built from episodes, with human filtering.
- **Decision:** the graph becomes the default if C ≥ B + 5 points on structural questions, C ≥ B − 2 points on natural-language questions, and C loads fewer tokens. The dense branch is recommended if D ≥ C + 3 points on natural-language questions. 3 repetitions per arm, with two different models.
- **Not claimable until then:** "graph routing is cheaper or better than vector RAG".

### M4. Operational metrics, continuously

| Metric | What it indicates | Principle |
| --- | --- | --- |
| Acceptance rate and review time | Rubber-stamping: close to 100% acceptance with short reviews is suspicious | 4 |
| False-positive staleness | How many of the marked entries were actually stale | 2 |
| Episode quality | Sampled human assessment: does the rationale match the machine facts? | 3 |
| Forgetting | Does the normative set grow without bound; how long until the fate of a rule awaiting reconfirmation is decided? | 2, 4 |

## Known gaps

Measurement will not close these either: the model either reduces them or only makes them visible.

- **Prompt injection:** structural separation reduces it but does not rule it out. Text read in as data from a code comment or an issue can still influence the model.
- **Faithfulness of agent rationale:** it may be post-hoc rationalisation. It can be labelled and compared with the machine facts, but not verified.
- **Filler rationale:** a mandatory rationale easily turns into filler. Minimal content rules help, but culture matters more.
- **Heuristic edges:** they can be wrong. That is why they are labelled and never override a more precise fact.
- **Review load:** reviewing proposals can be tiring. Partly addressed: the reference implementation offers batched approval (`grm review`, `grm approve`), and `grm triage` gathers evidence for the decision. Open: triage has not yet been tried with a real agent, and pre-filtered evidence can itself lead to rubber-stamping. M4 measures this.
- **Non-code knowledge:** there is no deterministic extractor; the concept graph grows only through human work.
- **Single developer:** the gate is not independent control. In the reference implementation, a sole maintainer's own pull request needs a second approver or a ruleset bypass; with a bypass the gate can be circumvented, and this has to be said.
- **Organisation level:** the model does not address rules that span repositories (repository scope).
- **Adoptability:** partly addressed: the entry level installs into an existing repository with one command, and an earlier knowledge base can be adopted in place. Open: the elements above the entry level (episodes, anchors, skeleton, dreaming) are not built yet, and the tool currently knows only the git + GitHub binding.

### Design decisions

- **Human rationale:** an area-based criterion, with size as a fallback (principle 3, the human side).
- **Periods:** reconfirmation after 6 months, expiry after 30 days, as configurable defaults (principles 2 and 4).
- **Second brain:** supported with a light profile ([Use without code](#use-without-code-a-personal-second-brain)).
- **Other frameworks:** see [Relation to other approaches](#relation-to-other-approaches).

## Sources and inspirations

**Sources supporting the principles**

- Effect of context files: [Gloaguen et al., arXiv 2602.11988](https://arxiv.org/abs/2602.11988)
- Long context: [Liu et al., Lost in the Middle](https://arxiv.org/abs/2307.03172)
- Memory poisoning: [MINJA](https://arxiv.org/abs/2503.03704), [AgentPoison](https://arxiv.org/abs/2407.12784), [OWASP ASI06](https://genai.owasp.org/agentic-applications-2026/asi06-memory-context-poisoning/)
- Prompt injection: [Greshake et al.](https://arxiv.org/abs/2302.12173), [Hines et al.](https://arxiv.org/abs/2403.14720)
- Outdated documentation: [Tan, Wagner, Treude, arXiv 2212.01479](https://arxiv.org/abs/2212.01479)
- Commit messages: [Tian et al.](https://arxiv.org/abs/2202.02974); ADRs: [Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions), [Ahmeti et al., ECSA 2024](https://conf.researchr.org/details/ecsa-2024/ecsa-2024-research-papers/9/Introducing-Architecture-Decision-Records-in-Practice-An-Action-Research-Study)
- Faithfulness of rationale: [Turpin et al.](https://arxiv.org/abs/2305.04388), [Anthropic](https://www.anthropic.com/research/reasoning-models-dont-say-think)
- Review and automation: [Parasuraman & Manzey](https://pubmed.ncbi.nlm.nih.gov/21077562/), [Bacchelli & Bird, ICSE 2013](https://doi.org/10.1109/ICSE.2013.6606617)
- Provenance: [W3C PROV](https://www.w3.org/TR/prov-overview/), [SLSA](https://slsa.dev/spec/v1.2/onepage)
- Hash-based invalidation: [Bazel](https://bazel.build/remote/caching), [Cursor](https://cursor.com/blog/secure-codebase-indexing), [Fowler: Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)
- Change control: [OpenGitOps](https://opengitops.dev/)
- Code navigation and retrieval: [GitHub stack graphs](https://github.blog/open-source/introducing-stack-graphs) (no longer maintained by GitHub), [Aider repo map](https://aider.chat/docs/repomap.html), [LocAgent](https://arxiv.org/abs/2503.09089), [RepoGraph](https://arxiv.org/abs/2410.14684), [Agentless](https://arxiv.org/abs/2407.01489)
- Code search: [Xue et al., Embeddings vs. Grep, arXiv 2611.20455](https://arxiv.org/abs/2611.20455)
- Learning agent memory: [Mem0](https://arxiv.org/abs/2504.19413), [Mem0 History API](https://docs.mem0.ai/api-reference/memory/history-memory.md), [Generative Agents](https://arxiv.org/abs/2304.03442), [LangChain: Building Persistent Agents](https://www.langchain.com/blog/building-persistent-agents)
- Agent memory frameworks: [Letta Context Repositories](https://www.letta.com/blog/context-repositories), [Letta MemFS](https://docs.letta.com/concepts/memfs/), [Letta memory blocks](https://docs.letta.com/guides/core-concepts/memory/memory-blocks/index.md), [Letta sleep-time agents](https://docs.letta.com/guides/agents/architectures/sleeptime/index.md), [Zep/Graphiti](https://arxiv.org/abs/2501.13956), [DiffMem](https://github.com/Growth-Kinetics/DiffMem)

**Inspirations**

- *Interpretable Context Methodology* (Jake Van Clief, David McDermott): folder structure as agent architecture ([arXiv](https://arxiv.org/abs/2603.16021)).
- *Graphify*: knowledge-graph building with community detection; deterministic for code, and the model leaves out its LLM extraction step for non-code sources ([GitHub](https://github.com/Graphify-Labs/graphify)).
- The graph-based second-brain approach of the Leanpub book *Know Everything, Read Almost Nothing* ([Leanpub](https://leanpub.com/know-everything-read-almost-nothing)).
- The "dreaming"-style memory consolidation of LangChain and Letta.
