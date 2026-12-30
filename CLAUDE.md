# Cookbook agent guide

A cookbook should help a team adopt Omnigraph for work they already do.
Give them a working example they can change to fit their own data,
people and agents. Read this guide and the cookbook’s own `AGENTS.md`
before editing. Both link to `CLAUDE.md`. Edit the target once.

Judge the result from four perspectives.

| Purpose | What someone should be able to do |
|---|---|
| Product | Recognize their work, decide whether the cookbook fits and identify what they could replace or keep. |
| Reference architecture | Explain who owns each fact, why the model makes its distinctions and which parts to adapt or remove. |
| Runnable starting point | Load the sample, complete a consequential task and repeat it with a small slice of their own data. |
| Demonstration | Have one person or agent propose a change and another verify the evidence, make a decision and continue from the shared record. |

## Start with the work

### Positioning

Before choosing types, writing queries or drafting copy, work backwards
from the jobs people need to do. Answer five questions in the field’s
own language. Give the same care to positioning as you would for a
standalone product.

1. **Who does the work?** Name the person, the decision they own and
   the people they rely on. Avoid defining a profession by data entry.
2. **What do they call the product?** Find the category they would look
   for and the tools they use today.
3. **What are they trying to accomplish?** Follow a real project across
   planning, execution, review, handoff and later changes. Identify where
   people repeat work, lose evidence or make decisions with partial data.
4. **What would they replace or keep?** Compare the incumbent product,
   spreadsheets and manual processes. Identify who still performs the
   work and which system owns each fact.
5. **What changes with shared context?** Give one concrete assignment.
   What can an agent now find or do, what does it hand back and what
   does a person still decide? Explain how to verify the result.

Read the product and integration pages of a credible alternative. Use its
vocabulary to discover jobs and dependencies. Check a real source or
project when a modeling decision depends on how the work happens.
Substantiate claims about the cookbook from its own schema, operations,
policies and sample. Report which sources you checked and any gaps.

Cover the recurring work before choosing a demonstration. In
[Biology R&D](biology-rd/) a scientist plans studies, registers materials,
manages stock, documents experiments, analyzes results and decides what
to investigate next. Following one correction to a report is a useful
exercise within that larger job.

### Decide what belongs together

Start with one owner for each fact. Two cookbooks can use the same
identity while answering different questions. [Project and issue tracking](project-tracking/)
owns the accepted plan. The [Engineering Context Graph](engineering-context-graph/)
connects that work to software and operating evidence. They can run
independently. When combined, they exchange permanent issue and project
IDs. The tracker can move an issue between teams without changing who
operates a service.

- Keep variations with the existing cookbook when they use the same
  identities, decisions and rules. A campaign or source format often
  needs only a worked example and a mapping.
- Split when each side serves a complete job independently and a clear
  handoff leaves fewer competing definitions. Describe the IDs, source
  revisions and meaning that cross the boundary. Check access separately
  on each side. Test the parts alone and together.
- Extract shared definitions when several real consumers need the same
  meaning and rules. Name one owner. Test that any copies still agree.
  A shared noun alone is weak evidence for a common abstraction.

## Choose the default model

Read the installed Omnigraph skill and its schema design guidance first.
Compare the concrete case, a more general representation and leaving
the distinction out. Choose the more general form when it serves real
cases today and reduces the total number of concepts to maintain.

| Test | What earns a place in the default |
|---|---|
| Utility | Name the recurring job, decision owner and answer or action that changes. |
| Necessity | Give two plausible cases that require different answers and would otherwise collapse together. |
| Generality | Show which meaning survives another team, vendor or process. Keep source-specific conventions in mappings where possible. |
| Operability | Show how someone identifies, records, finds, checks, corrects and replays the fact. Name any external evidence they need. |
| Economy | Compare the cost of storing it with deriving it or consulting its source over five more changes of this kind. Count the work shifted to imports, prompts, reviewers and migrations. |

Give each type and relationship a job. Decide what makes two records
the same and what can change without changing identity. Keep independent
facts separate. Store observations, decisions and their basis. Derive
cheap views on read. If a result must persist, name what keeps it current.
Use keys, types and constraints to rule out invalid states. Identify the
checks left to stored operations, importers or people.

Audit in both directions. Follow each important job through the supplied
reads, writes and evidence. Then ask which job needs each part of the
schema. A link no operation uses can indicate a missing read or a
needless concept. Test removal against the decision before choosing.
Prefer an example or a documented extension for specialist histories
that the main workflows never consult. See the
[engineering audit](docs/engineering-ontology.md#audit-by-decision).

## Test the design

Use the five tests above for individual concepts. Evaluate complete
designs on the [same workload](docs/ontology-evals.md). Write down the
expected answers and acceptable unknowns before comparing models.
Correctness comes first, then simplicity, then performance. The evaluation
brief proposes a method. The checker runs the examples implemented here.

| Dimension | What to check |
|---|---|
| Fidelity | Can a reader recover the distinctions and source evidence that change the answer? |
| Integrity | Are invalid changes refused or surfaced at the stated boundary? Are valid edge cases accepted? |
| Consistency | Can independent people, agents or models record equivalent facts compatibly? Try replay and both merge orders. |
| Composability | Do the parts still work alone and answer a joint question without duplicating ownership or weakening a rule? |
| Evolvability | After a correction, a rename or a new source, can a reader still explain the earlier decision? |
| Economy | Can anything be removed without losing an answer or moving more work elsewhere? |

For consequential choices, test representative source records, a case
that could disprove the design and a second example outside the original
sample. Give independent writers the same source and instructions without
sharing their outputs. Compare IDs, values, relationships and missing
facts with the source. If they need a field mapping to agree, include it
in the adoption cost. A clean merge can preserve a shared mistake.
Inspect the combined result for conflicts each proposal alone would miss.

Give a fresh reader the assignment, access and record IDs without the
first worker’s conversation. Can they find the right revision, verify
the evidence, identify gaps and continue or stop for the right reason?
Save the smallest failure in the existing checker. Distinguish an actual
independent agent trial from a scripted replay of the same operations.

## Where things belong

| Source | Responsibility |
|---|---|
| [Collection README](README.md) | Help someone choose and try a cookbook. Keep the directory in site order and the onboarding prompt as its only fenced block. |
| Cookbook `README.md` | Explain the work, product scope, supported workflows, limits and sample outcomes. |
| Cookbook `AGENTS.md` | Give operating instructions, decision rules, pitfalls, assignments and ways to check the result. |
| `schema.pg` and `queries/*.gq` | Define the model, constraints, stored reads and writes. Keep query signatures and descriptions here. |
| `cluster.yaml`, its policy files and `omnigraph-config.example.yaml` | Define the graph ID, registered queries, actual grants and example aliases. The graph ID can differ from the folder name. |
| `seed.jsonl` and `seed.md` | Supply the sample and explain its sources, expected answers, units, dates and intentionally missing information. |
| `site.json` | Own the directory entry, featured questions and market mapping. |
| [Local setup](docs/local-setup.md) | Own installation, serving, configuration, updates and upgrades. |
| [Cookbook checker](scripts/check-cookbooks.py) | Exercise the workflows against disposable graphs and check expected results and permission boundaries. |

Keep application code, generated clients, UI, wrappers and new dependencies
out of ordinary cookbook work. Extend the shared checker for new journeys.
When removing a tool, test its failure cases through the stored operations
and document any safeguards the team now provides. Keep the checker
independent of prose and shell examples.

## Writing a cookbook README

Open with the product category and what someone can accomplish with it.
Describe the problem in their terms and give a few specific benefits.
Include an early link to `AGENTS.md`. A reader should understand the scope
without opening the sample, recognizing a fictional identifier or learning
the query language.

Use these headings in order. The checker owns the exact structure.
[Hardware program](hardware-program/README.md) and
[Biology R&D](biology-rd/README.md) show how it applies in different fields.

| Heading | What the reader needs |
|---|---|
| The data model | A small Mermaid diagram with real types and directed, labelled links. Group the types by job. Explain choices that affect interpretation. |
| Branching and merging | A change someone would propose, who can write and merge, what review checks and what a merge means. Separate enforced policy from team practice. |
| Agents and workflows | Practical assignments covering the life of the work. Show the main stored reads and writes for each. Walk through one consequential handoff. |
| Data sources | Name real tools and files, the records they supply, where work runs and who maintains any integration. State missing connectors and important replacement gaps. |
| Questions you can ask | Use a table headed `Question` and `Stored query` with the featured questions and queries in site order. |
| Sample data | Distinguish fiction from public data. Give the sample size, expected answer to each featured question, and a link to `seed.md`. Link real data and notebooks where useful. Say what was actually checked. |
| Run it | Give the onboarding prompt in its own `text` block using the actual name and folder. Link shared setup and `AGENTS.md` and name the graph ID. |

Use plain, short sentences. Put the work before the mechanism. Avoid
slogans, fictional opening scenes, broad claims of parity and headings
that just announce a table. Use the same standard in the PR description.
Keep sample-specific details in Sample data. Wrap prose at 80 columns
where practical. Tables, links and the onboarding prompt can run longer.

### Describe work an agent can do

Start with the event or decision. Ask what the agent reads, what it
changes or returns, who checks it and what proves the job was completed.
Cover all three kinds of work where supported.

- **Capture.** Something happened elsewhere. Identify the source, match
  existing records, propose changes and show how to recognize a replay.
- **Maintain.** Something needs checking, reconciling or interpreting.
  Explain how to distinguish a real conflict from incomplete evidence.
- **Act.** A result calls for action in another tool. Name that tool,
  required access, the approval point and how to check for previous
  attempts. If delivery or execution history lives elsewhere, say where.
  Keep outside actions to drafts until authorized.

In the workflow table, give the kind, job, assignment and a short list of
stored queries, normally four or fewer. Use backticks in the query column
only for existing stored operations. Choose workflows for coverage. Skip
unsupported jobs or call out the gap. Never imply that a graph permission
authorizes a compute job, a purchase or a message.

## Writing a cookbook agent guide

Write for an agent facing a decision with incomplete information. Give
the agent a useful starting point and a clear reason to stop or escalate.

- Identify the graph, role, allowed scope and source of truth. Link setup
  and the live query catalog. Keep any essential command examples short.
  Show how to propose a real change safely and verify it as a reader.
  Explain the first source to bring in, its ID mapping and one result
  to compare with the source owner before scaling up.
- Give the minimum inputs for each job, how to resolve IDs, what to do
  when sources disagree and how to verify the output. Include negative
  cases such as an unknown balance or an unreviewed correction.
- Explain how two writers avoid duplicate records, what a retry must
  preserve, when a new revision is required and who can publish it.
  Say how to distinguish a repeated event from a new attempt, and how
  to tell an unknown ID from a known record with no matching evidence.
- Offer a few assignments to try, with the expected evidence or handoff.
  Link detailed answers to `seed.md`. Mark optional ideas as such.
- Leave out embedded programs, command transcripts, repeated installation
  steps, inventories of flags, obsolete names and migration history.
  Link the relevant authority once. Remove stale instructions and their
  incoming links when a tool or example changes.

## The website

Before revising a cookbook README or site entry, read the current
`UseCase`, `Need`, `Capability` and `Keyword` relationships
in ModernRelay’s mr-ops graph. Check the target and live schema first.
Follow the links from the use case when no stored read lists them all.
Use the most specific supported use case. A child points to its broader
case through `UseCaseNarrows`. A parent’s links alone do not establish
the child’s coverage. Leave the mapping out if no case fits. Only change
mr-ops when the user authorizes that work.

- Match `about` to the README’s first paragraph. Copy `name`, `blurb` and
  the first question to the collection table in `order`. See `check_site`
  for required fields, allowed categories and length limits.
- Feature three to five real questions that return rows on a fresh load.
  Include the parameters in `site.json`. Keep existing valid questions
  during editorial work unless asked to change them. The stored read’s
  description serves as a caption. Put empty-on-success checks in workflows.
- For a linked `use_case`, include only needs and capabilities both linked
  in mr-ops and demonstrated by the README. Point each `shown_in` at the
  relevant heading. Preserve search keywords unless the source vocabulary
  changes. Report missing links rather than guessing.
- [Site refresh](.github/workflows/refresh-site.yml) lists which paths
  trigger a rebuild on main. Do not promise that every edit republishes.

## Operational rules

Read `omnigraph skill show` and its linked references from the installed
CLI. Use `omnigraph target list`, `omnigraph schema show`,
`omnigraph queries list` and `omnigraph access` to inspect the target.
Query live data for real questions. Seed files describe the sample.
Check the graph and branch explicitly before a write.

- Check the graph policy named in `cluster.yaml`. Where present, the
  sample `act-agent` can write only on unprotected branches and cannot
  merge or delete them. Verify the actual grants before making a claim.
  Other roles can differ, including the executor in agent operations.
  Without enforcement, describe review as a team practice. A person ID in
  data does not establish the caller’s permissions.
- Keep real writes within authorization. Review the diff and merge preview
  before publishing. Save the receipt and verify the resulting state.
  Inspect uncertain outcomes before retrying. Never blindly repeat a load
  or external action. Use append once for a fresh seed. A merge-mode load
  can replace keyed values and leaves omitted records in place.
- Never commit graph state, ledger state or credentials. Use disposable
  roots for tests. Do not apply configuration directly to a served root,
  clear locks automatically, edit the ledger or expand grants to pass a
  check. Only clear an exact lock after its owner and accepted I/O have
  stopped. Plan and review live changes against the intended target.
  Omitting a managed graph can purge its storage and history. Follow
  [local setup](docs/local-setup.md) for fresh roots and live updates.
- For search, verify indexing, embedding coverage and whether the search
  was exhaustive before treating no results as evidence of absence.
  Follow the installed skill and the engine’s [maintenance guide](https://github.com/ModernRelay/omnigraph/blob/v0.18.1/docs/user/operations/maintenance.md)
  for index changes and lock handling.

## Changes and validation

1. Read the affected bundle, including policies, schema, queries and seed.
   Keep roles, schema, stored operations, seed and market vocabulary
   unchanged during editorial work. Update instructions alongside
   authorized behavior changes.
2. For new bundles, register the graph, representative read and local
   journey in the checker. Supply the bundle files listed above. Lint
   edited queries against the actual schema with `omnigraph lint`. Keep
   required fields and links intact. Avoid duplicate keys in one batch.
3. Run `python3 scripts/check-cookbooks.py --site` from the repository
   root. Check prose, links, diagram edges and source claims separately.
   The offline checker validates names and structure.
4. Run `python3 scripts/check-cookbooks.py` with the affected folder names.
   Exercise the documented operations against an isolated graph. Check
   each featured answer, review boundaries, replay and a useful failure
   case. Verify the sample numbers yourself. When shared definitions
   change, qualify every consumer.
5. With no folder arguments the checker runs every cookbook. Run them all
   for shared checker or release changes. The version comes from
   [.omnigraph-version](.omnigraph-version). Keep the collection README,
   setup and tagged engine links aligned. Use `OMNIGRAPH_BIN` and
   `OMNIGRAPH_SERVER_BIN` to select binaries. Failed journeys keep logs.
6. Report what changed and how you checked it. For product or README
   changes, give the five positioning answers briefly, link the sources
   and state material limits. Include missing market links, stored writes
   and role restrictions where relevant.
