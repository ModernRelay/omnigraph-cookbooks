# Lab notebook: trace a claim to its evidence

An electronic lab notebook that shows which claims need review when a result
changes. Each claim cites observations you can trace to an experiment and a
source. Agents propose entries on branches for a researcher to review.

A corrected spreadsheet cell can change the interpretation of several figures.
Searching a report for the old value misses conclusions that never quoted it.
This cookbook sets Omnigraph up as a shared index of the evidence behind them.

- **Check a claim.** Find the exact source rows a reviewer should inspect.
- **Scope a correction.** List every claim that cites the disputed observation.
- **Compare experiments.** Cite findings from different runs in one claim.

> If you are an agent, read [AGENTS.md](AGENTS.md) for commands, roles and
> workflows before running anything.

## The data model

```mermaid
graph LR
  Claim -- cites --> Observation
  Observation -- corrects --> Observation
  Observation -- recorded in --> Experiment
  Observation -- located in --> Artifact
  Experiment -- belongs to --> Project
  Experiment -- performed by --> Person
  Experiment -- used --> Instrument
  Experiment -- used --> Sample
  Sample -- instance of --> Material
  Sample -- held in --> Container
  Container -- stored at --> Location
  StockEvent -- changes --> Sample
  StockEvent -- handled by --> Person
  Document -- filed under --> Project
  Document -- written by --> Person
  Document -- references --> Artifact
  Document -- reports --> Claim
  Review -- assesses --> Claim
  Review -- made by --> Person
  Decision -- follows --> Review
  Decision -- made by --> Person
  SequenceRevision -- revision of --> BiologicalRecord
  SequenceRevision -- archived in --> Artifact
  RecordEdition -- edition of --> BiologicalRecord
  RecordEdition -- sourced from --> Artifact
  RecordEdition -- describes --> SequenceRevision
  RecordEdition -- identifies --> BiologicalEntity
  RecordMapping -- reported in --> RecordEdition
  RecordMapping -- targets --> BiologicalRecord
  RecordMapping -- for isoform --> BiologicalRecord
  Material -- represents --> SequenceRevision
  Claim -- annotates --> SequenceRevision
  Analysis -- analyzed --> SequenceRevision
  Analysis -- produced --> Artifact
```

| Area | Types | Holds |
|---|---|---|
| Archive | `BiologicalRecord`, `RecordEdition`, `SequenceRevision` | Accessions with independent metadata and sequence histories |
| Reconciliation | `BiologicalEntity`, `RecordMapping` | Lab identities and the links each source reports |
| Analysis | `Analysis` | Software release, time, input revisions and output files |
| Investigation | `Project`, `Experiment`, `Person`, `Instrument` | Questions, contributors and equipment |
| Notebook | `Document`, `Artifact` | Authored entries and external file revisions |
| Registry | `Material`, `Sample`, `Container`, `Location` | Material definitions, physical lots and storage |
| Stock | `StockEvent` | Signed changes in a lot’s unit, with handler, time and reason |
| Judgment | `Review`, `Decision` | Verdicts on claims and subsequent decisions |
| Evidence | `Observation` | A finding and its source locator |
| Interpretation | `Claim` | A statement citing one or more observations |

Each observation points to one experiment and one source revision. A row
locator distinguishes findings in the same file. A citation records what
the author relied on. A reviewer still judges whether it supports the claim.

Two archive editions can describe the same sequence revision. The lab decides
which editions refer to the same entity. An archive cross-reference alone
never merges two identities.

An annotation links a claim to an exact sequence revision. A newer revision
does not inherit it. File references can point to individual records in a
shared export. The lab keeps the files.

A correction preserves the original observation and its citations. The
[offline explorer](client/explore.py) shows the old and new findings alongside
reports, reviews and decisions from a single graph commit.

## Branching and merging

Give each agent a branch. A researcher checks the cited rows and reviews the
diff before a three-way merge brings the proposal into the shared notebook.
If the evidence on main changed meanwhile, recheck the interpretation even
when the merge reports no conflict.

Use main for actual stock changes. A writer checks the count and records a
change against the commit they read. A draft cannot reserve physical stock.
Check agent diffs for inventory edits before merging.

## Agents and workflows

| Kind | Workflow | What it does | Stored queries |
|---|---|---|---|
| Capture | Catalogue an accession | Resolve the archive ID and add a revision with its source locator. | `record_by_accession`, `register_biological_record`, `record_sequence_revision`, `sequence_revisions` |
| Capture | Index a completed analysis | Register the software release and all input revisions and output files. | `record_analysis`, `add_analysis_input`, `add_analysis_output` |
| Maintain | Recheck annotations | When a revision changes, compare its feature claims and propose each supported citation for review. | `sequence_features`, `evidence`, `record_annotation`, `reviews` |
| Maintain | Audit a report | Trace output files to their inputs and find claims citing observations from those files. | `sequence_provenance`, `sequence_analysis_history`, `source_impact` |
| Capture | Register a run | Link the run to its project, contributors, instrument and lot. | `link_in_project`, `link_performed_by`, `link_used_instrument`, `link_used_sample` |
| Capture | File a report | Register the source revision, file the text and link its claims and references. | `record_artifact`, `record_document`, `link_reports_claim`, `link_references_work` |
| Capture | Log a count | A writer reconciles physical changes against the lot history on main. | `inventory`, `stock_history`, `record_stock_event` |
| Capture | Document a judgment | Record a researcher's verdict and the resulting decision. | `reviews`, `record_review`, `record_decision` |
| Maintain | Check a run | Identify work to revisit after an equipment or lot discrepancy. | `instrument_runs`, `sample_runs`, `contributors`, `observations` |
| Capture | File a result | Match an export to a question and propose a finding with its locator. | `experiments`, `record_experiment`, `observations`, `record_observation` |
| Maintain | Correct a finding | File the replacement with a reason and check which citations still refer to the original. | `corrections`, `correct_observation`, `affected_claims` |
| Maintain | Review evidence | Compare a draft interpretation with its sources and propose missing citations. | `evidence`, `record_claim`, `cite_observation` |
| Act | Flag a correction | Draft a review list for the author when a source changes. | `source_impact`, `affected_claims`, `affected_documents`, `affected_decisions` |

1. The researcher supplies an export, draft or corrected source.
2. The agent checks existing entries and proposes changes on a branch.
3. The researcher verifies the evidence and decides what to merge.

The agent role cannot merge. External messages require separate approval.
The graph cannot block a send or track delivery. Check the sending tool for
prior messages. Bring your own agent with access to the Omnigraph CLI.

## Data sources

| Source | Examples | Feeds |
|---|---|---|
| Archive export | UniProtKB accession and sequence version | `BiologicalRecord`, `SequenceRevision`, `Artifact` |
| Notebook entry | Benchling Notebook | `Experiment`, `Claim` |
| Measurement export | Excel or instrument CSV | `Artifact`, `Observation` |
| Inventory export | Benchling Inventory | `Sample`, `Container`, `Location` |

The lab retains the original files. Use versioned locators so a reader can
recover the cited revision. No connectors or automatic sync are included.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which claims cite this observation? | `affected_claims` |
| What evidence supports this claim? | `evidence` |
| What did we observe in this experiment? | `observations` |
| Which decisions depend on this observation? | `affected_decisions` |
| Where are the lots with recorded stock changes and how much remains? | `inventory` |

## Sample data

The fictional camera comparison and archive audit share a notebook with
35 records and 49 links. The audit flags a missing label on the first of
two sequence revisions.

- Camera B's reading affects the caption and the scale comparison.
- The scale comparison cites rows 2 and 3 of the calibration export.
- The same line spans 100 pixels on camera A and 125 on camera B.
  A corrected export revises B to 120 pixels. Both claims cite the original.
- The second reading leads to one decision to hold the figure.
- Box BX-001 in the optics cabinet holds four slides.

[seed.md](seed.md) lists the expected results for every read.

## Run it

Paste this prompt into a coding agent such as Claude Code or Codex.

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Lab notebook cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/lab-notebook
```

For manual setup follow [local setup](../docs/local-setup.md) with folder
`lab-notebook` and Graph ID `lab`. [AGENTS.md](AGENTS.md) has the commands.
