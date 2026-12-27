# Lab notebook: trace a claim to its evidence

An electronic lab notebook that shows which claims need review when a result
changes. Each claim cites observations you can trace to an experiment and a
source. Agents propose entries on branches for a researcher to review.

A corrected spreadsheet cell can change the interpretation of several figures.
Searching a report for the old value misses conclusions that never quoted it.
This cookbook sets Omnigraph up as a shared index of the evidence behind them.

- **Check a claim.** Find the exact source rows a reviewer should inspect.
- **Scope a correction.** List every claim that cites the disputed observation.
- **Count subjects.** See when readings in different groups concern the same
  subject and which rows lack an ID.

> If you are an agent, read [AGENTS.md](AGENTS.md) for commands, roles and
> workflows before running anything.

## The data model

```mermaid
graph LR
  Claim -- cites --> Observation
  Claim -- revises --> Claim
  Observation -- corrects --> Observation
  Observation -- recorded in --> Experiment
  Observation -- located in --> Artifact
  Observation -- concerns --> StudyUnit
  Observation -- belongs to --> StudyGroup
  Observation -- compares --> StudyGroup
  StudyGroup -- defined in --> Experiment
  Observation -- measures --> Sample
  Artifact -- derived from --> Artifact
  Execution -- consumed --> Artifact
  Execution -- emitted --> Artifact
  Experiment -- tests --> Hypothesis
  Experiment -- belongs to --> Project
  Experiment -- performed by --> Person
  Experiment -- used --> Instrument
  Experiment -- used --> Sample
  Sample -- instance of --> Material
  Sample -- held in --> Container
  Container -- stored at --> Location
  StockEvent -- changes --> Sample
  StockEvent -- transferred from --> StockEvent
  StockEvent -- handled by --> Person
  Document -- filed under --> Project
  Document -- written by --> Person
  Document -- references --> Artifact
  Document -- reports --> Claim
  Review -- assesses --> Claim
  Review -- interprets evidence for --> Hypothesis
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
  Publication -- collected in --> Project
  Reference -- listed in --> Publication
```

| Area | Types | Holds |
|---|---|---|
| Archive | `BiologicalRecord`, `RecordEdition`, `SequenceRevision` | Accessions with independent metadata and sequence histories |
| Reconciliation | `BiologicalEntity`, `RecordMapping` | Lab identities and the links each source reports |
| Analysis | `Analysis`, `Execution` | Analyses of sequence revisions and runs with recorded input and output files |
| Investigation | `Project`, `Experiment`, `Hypothesis`, `Person`, `Instrument` | Questions, proposed answers, contributors and equipment |
| Study design | `StudyUnit`, `StudyGroup` | Subject IDs within their source, group definitions, membership and comparison sides |
| Literature | `Publication`, `Reference` | Dated snapshots and the references they list |
| Notebook | `Document`, `Artifact` | Authored entries and external file revisions |
| Registry | `Material`, `Sample`, `Container`, `Location` | Material definitions, physical lots and storage |
| Stock | `StockEvent` | Count changes in a lot’s unit, including paired transfers |
| Judgment | `Review`, `Decision` | Verdicts on claims and subsequent decisions |
| Evidence | `Observation` | A finding and its source locator |
| Interpretation | `Claim` | A statement citing one or more observations |

Each observation points to one experiment and one source revision. A row
locator distinguishes findings in the same file. A citation records what
the author relied on. A reviewer still judges whether it supports the claim.

A group is one value of a variable in a study, such as a particular visit.
The same subject can appear at several visits. One reading can belong to
several groups. A comparison has its own source row and names the groups on
each side. [See the worked example](AGENTS.md#read-groups-units-and-comparisons).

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
The [proposal client](client/proposal.py) checks both branches for changes to
reviewed evidence and cycles in the combined history. Researchers still
verify what the source says. Keep both branches still during the final check
and merge.

Use main for actual stock changes. A writer checks the count and records a
change against the commit they read. A draft cannot reserve physical stock.
Check agent diffs for inventory edits before merging.

## Agents and workflows

Agents propose evidence links. A researcher checks the sources and decides
which interpretations to accept.

| Kind | Workflow | What it does | Stored queries |
|---|---|---|---|
| Capture | Catalogue an accession | Resolve the archive ID and add a revision with its source locator. | `record_by_accession`, `register_biological_record`, `record_sequence_revision`, `sequence_revisions` |
| Capture | Index a completed analysis | Register the software release, input revisions and output files. Check the result against the run log. | `record_analysis`, `add_analysis_input`, `add_analysis_output`, `sequence_provenance` |
| Maintain | Recheck annotations | When a revision changes, compare its feature claims and propose each supported citation for review. | `sequence_features`, `evidence`, `record_annotation`, `reviews` |
| Maintain | Audit a report | When an input changes, find runs that used it and claims that cite their outputs. | `artifact_inputs`, `execution_impact`, `derived_impact`, `source_impact` |
| Capture | File a report | Register the source revision, file the text and link its claims and references. | `record_artifact`, `record_document`, `link_reports_claim`, `link_references_work` |
| Capture | Log a count | A writer reconciles physical changes against the lot history on main. | `inventory`, `stock_history`, `record_stock_event` |
| Capture | Document a judgment | Record a researcher's verdict and the resulting decision. | `reviews`, `record_review`, `record_decision` |
| Capture | File a result | Match an export to a question and propose a finding with its locator. | `experiments`, `record_experiment`, `observations`, `record_observation` |
| Capture | Match a subject | When an export identifies a subject, look up its local ID and link each reading to that unit. | `study_units`, `register_unit`, `identify_unit`, `unit_observations` |
| Maintain | Check a comparison | Before merging a report, verify which groups it compares and check for missing sides or links to a different experiment. | `study_comparisons`, `group_observations`, `incomplete_comparisons`, `misplaced_observations` |
| Maintain | Correct a finding | File the replacement with a reason and check which citations still refer to the original. | `corrections`, `correct_observation`, `affected_claims` |
| Act | Flag a correction | Draft a review list for the author when a source changes. | `source_impact`, `affected_claims`, `affected_documents`, `affected_decisions` |

1. The researcher supplies an export, draft or corrected source.
2. The agent checks existing entries and proposes changes on a branch.
3. The researcher verifies the evidence and decides what to merge.

The agent role cannot merge. External messages require separate approval.
The graph cannot block a send or track delivery. Check the sending tool for
prior messages. Bring your own agent with access to the Omnigraph CLI.

## Data sources

The files stay in the lab's archives. The notebook records the revision
and locator a reviewer needs to recover a finding.

| Source | Examples | Feeds |
|---|---|---|
| Archive export | UniProtKB accession and sequence version | `BiologicalRecord`, `SequenceRevision`, `Artifact` |
| Notebook entry | Benchling Notebook | `Experiment`, `Claim` |
| Measurement export | Excel or instrument CSV | `Artifact`, `Observation` |
| Study records | CSV subject lists and comparison tables from R | `StudyUnit`, `StudyGroup`, `Observation` |
| Inventory export | Benchling Inventory | `Sample`, `Container`, `Location` |

Use the stored writes to propose imports on a branch. There are no live
connectors or automatic sync.

## Questions you can ask

Follow a citation to its source or a lot to its latest balance without
maintaining a separate index.

| Question | Stored query |
|---|---|
| Which claims cite this observation? | `affected_claims` |
| What evidence supports this claim? | `evidence` |
| What did we observe in this experiment? | `observations` |
| Which decisions should we revisit if this observation changes? | `affected_decisions` |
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
