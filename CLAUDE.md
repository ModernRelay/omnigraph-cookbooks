# Cookbook agent guide

A cookbook sets up a shared record for one kind of work. A person in that
field should recognize their work in the README. An agent should be able
to pick up a task, use the record and hand the result to someone who has
never seen the conversation.

Read this guide and the cookbook’s own `AGENTS.md` before editing. In both
places `AGENTS.md` links to `CLAUDE.md`. Edit the target once.

## Start with the work

Before choosing types, writing queries or drafting copy, answer five
questions in the language of the field.

1. **Who does the work?** Name the person, the decision they own and the
   other people they rely on. Avoid defining a profession by data entry.
2. **What do they call the product?** Identify the category they would
   look for and the tools they already use.
3. **What are they trying to accomplish?** Follow a real project from
   planning through execution, review, handoff and later changes.
4. **What would they replace or keep?** Compare the incumbent product,
   spreadsheets and manual processes. Identify which tools still perform
   the work and which system owns each fact.
5. **What becomes possible with an agent?** Give one assignment, the
   evidence it needs, the result it returns and the decision a person
   still has to make. Show how another reader can verify it.

Read the incumbent’s product and integration pages. Use its
vocabulary to discover jobs and dependencies. Substantiate every claim
about this cookbook from its own schema, queries, policies and sample.
If a source is unavailable, say what you could verify.

Cover the recurring work before choosing a demonstration. In Biology R&D
a scientist plans studies, registers materials, manages stock, documents
experiments, analyzes data and decides what to investigate next. Following
a correction to a report is one useful exercise within that work.

## Choose the scope

- Start with the smallest record that answers the important questions.
  For each distinction, give two plausible cases that require different
  answers. Keep unknowns, disagreements and missing sources visible.
- Give each fact one owner. Store source facts, decisions and their basis.
  Derive totals, status and impact on read when possible. If a derived
  result must persist, say how it stays current.
- Add a variation to the existing cookbook when it uses the same identities,
  decisions and rules. Give a shared concept its own cookbook only when
  it serves a complete job independently and simplifies its consumers.
  A campaign, vendor integration or individual query rarely needs one.
- [Research](research/) owns experiments, evidence and reviews.
  [Biology R&D](biology-rd/) includes them and adds lab records. Each can
  be deployed independently. Keep the shared definitions in Research,
  copy its query files into Biology R&D, and put its schema plus a blank
  line before `// Biology R&D extensions`. Keep domain additions below
  that marker and in separate query files. The checker verifies both copies.

Use the [ontology evaluations](docs/ontology-evals.md) when choosing
between models. Compare alternatives on the same inputs and questions.
Decide what a correct answer looks like before running the comparison.

| Dimension | What to check |
|---|---|
| Fidelity | Can another reader recover the distinctions that change an answer? |
| Integrity | Are invalid changes refused and valid boundary cases accepted? Which layer enforces each rule? |
| Consistency | Can independent writers, including different agents or models, record the same fact compatibly? Try replay and both merge orders. |
| Composability | Can the records answer a joint question without duplicating identity or weakening either set of rules? |
| Evolvability | After a correction, new source or changed requirement, can the team still explain its earlier decision? |
| Economy | What could be removed without transferring the work to adapters, prompts or people? |

For example, [two published cohorts](biology-rd/study-design.md) reuse
the same local subject IDs. Ask two writers to import the records
independently. A reader should recover each subject’s sessions from the
merged record. Inspect the source links as well as the totals. Writers
can agree with each other and still join the wrong records.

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
| [Cookbook checker](scripts/check-cookbooks.py) | Own executable examples, test inputs, expected results, permissions and regression checks. |

Prefer a schema, stored queries, policies, sample data and clear instructions.
Use the installed Omnigraph skill for language and command details. Keep
application code, generated clients, UI, wrappers and new dependencies out
of ordinary cookbook work. For each rule, say what enforces it. If the
writer must check a condition, name the records to inspect and when to stop.
When removing a tool, test its failure cases through the stored operations
and document any safeguards the team now provides. Never make tests depend
on extracting commands from prose.

## Writing a cookbook README

Open with the product category and what someone can accomplish with it.
Describe the problem in their terms and give a few specific benefits.
Include an early link to `AGENTS.md`. A reader should understand the scope
without opening the sample, recognizing a fictional identifier or learning
the query language.

Use these headings in order. The checker owns the exact structure and
[hardware program](hardware-program/README.md) and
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
Look for all three kinds of work where supported.

- **Capture.** Something happened elsewhere. Identify the source, match
  existing records, propose changes and show how to recognize a replay.
- **Maintain.** Something needs checking, reconciling or interpreting.
  Explain how to distinguish a real conflict from incomplete evidence.
- **Act.** A result calls for action in another tool. Name that tool,
  required access, the approval point and how to check for previous
  attempts. If delivery or execution history lives elsewhere, say where.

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
  Show how to make at least one real proposed change safely.
- Give the minimum inputs for each job, how to resolve IDs, what to do
  when sources disagree and how to verify the output. Include negative
  cases such as an unknown balance or an unreviewed correction.
- Explain how two writers avoid duplicate records, what a retry must
  preserve, when a new revision is required and who can publish it.
- Offer a few assignments to try, with the expected evidence or handoff.
  Link detailed answers to `seed.md`. Mark optional ideas as such.
- Leave out embedded programs, command transcripts, repeated installation
  steps, inventories of flags, obsolete names and migration history.
  Link the relevant authority once. Remove stale instructions and their
  incoming links when a tool or example changes.

## The website

Read the current `UseCase`, `Need`, `Capability` and `Keyword` relationships
in ModernRelay’s mr-ops graph. Check the target and live schema first.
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

Read `omnigraph skill show` and the references it points to from the
installed CLI. Use the target’s live schema, stored queries and access
report. Query live data to answer questions. Seed files describe the
sample. Check the graph and branch explicitly before a write.

- Check the graph policy named in `cluster.yaml`. A dedicated agent role
  may write only on unprotected branches and cannot merge or delete them.
  Other roles can differ, including the executor in agent operations.
  Without enforcement, describe review as a team practice. A person ID in
  data does not establish the caller’s permissions.
- Keep real writes within authorization. Review the diff and merge preview
  before publishing. Save the receipt and verify the resulting state.
  Inspect uncertain outcomes before retrying. Never blindly repeat a load
  or external action. Use append only once on a fresh, empty graph.
- Never commit graph state, ledger state or credentials. Use disposable
  roots for tests. Do not apply configuration directly to a served root,
  clear locks automatically or expand grants to make a check pass. Review
  deletions before live changes. Omitting a managed graph can purge it.
- For search, verify indexing, embedding coverage and whether the search
  was exhaustive before treating no results as evidence of absence.
  Follow the CLI’s search and maintenance guidance for index changes.

## Changes and validation

1. Read the affected bundle, including policies, schema, queries and seed.
   A writing task should leave the contract unchanged. Report missing
   operations, grants and model gaps. Update instructions alongside any
   authorized behavior changes.
2. For new bundles, register the graph, representative read and local
   journey in the checker. Lint edited queries against the actual schema.
   Keep required fields and links intact. Avoid duplicate keys in a load.
3. Run `python3 scripts/check-cookbooks.py --site` from the repository
   root. Check prose, links, diagram edges and source claims separately.
   The offline checker validates names and structure.
4. Run `python3 scripts/check-cookbooks.py` with the affected folder names.
   Exercise the documented operations against an isolated graph. Check
   each featured answer, review boundaries, replay and a useful failure
   case. When shared definitions change, qualify both consumers.
5. With no folder arguments the checker runs every cookbook. Run them all
   for shared checker or release changes. The version comes from
   [.omnigraph-version](.omnigraph-version). Keep the collection README,
   setup and tagged engine links aligned. Use `OMNIGRAPH_BIN` and
   `OMNIGRAPH_SERVER_BIN` to select binaries. Failed journeys keep logs.
6. Report what changed, the positioning decisions, sources checked,
   verification performed and material gaps. Distinguish tests of a
   workflow from claims about how reliably an AI model performs it.
