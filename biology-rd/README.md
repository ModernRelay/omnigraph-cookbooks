# Biology R&D: from hypothesis to decision

A shared research graph for biology teams. Connect hypotheses and experiments
to registered molecules, sample lots, findings and decisions. Researchers and
agents can see where a result was used across projects and propose changes for
review.

An imaging team corrects a calibration file. The lab notebook shows the old
reading, but a second team has already used it in a report. This cookbook
sets Omnigraph up as the record both teams share, so a researcher can find
the reports and decisions that need another look.

- **Follow a hypothesis.** See which experiments tested it, where reviewers
  disagreed and what the team decided.
- **Identify what was studied.** Distinguish the archive entry, the exact
  sequence revision and the physical sample.
- **Reuse a result across projects.** Each report can cite the same finding.
  A correction leaves the original citations and reviews intact.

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
  Review -- checks an item in --> Artifact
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
| Judgment | `Review`, `Decision` | Verdicts, checklist answers and subsequent decisions |
| Evidence | `Observation` | A finding and its source locator |
| Interpretation | `Claim` | A statement citing one or more observations |

A research campaign is a project. A protein design team can file its
reports and register the versions they cite in the same graph as the
teams that maintain the catalogue and inventory. Each report belongs to
one project. Several reports can cite the same claim.

Each observation points to one experiment and one source revision. A row
locator distinguishes findings in the same file. A citation records what
the author relied on. A reviewer still judges whether it supports the claim.

A reviewer can record each checklist answer against the source revision.
Missing evidence, a skipped check and a failed check mean different things.
An item with no recorded answer stays unknown.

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
diff before a three-way merge brings the proposal into the shared record.
The [proposal client](client/proposal.py) checks reviewed evidence on both
branches and looks for cycles in their combined history. Its check and
the merge are separate operations. Keep both branches still until the merge
finishes. A direct write or manual merge can bypass the check.

Use main for actual stock changes. A writer checks the count and records a
change against the commit they read. A draft cannot reserve physical stock.
Check agent diffs for inventory edits before merging.

## Agents and workflows

Agents can bring in records from different teams on separate branches.
A researcher checks the sources and decides which changes to accept.

| Kind | Workflow | What it does | Stored queries |
|---|---|---|---|
| Capture | Open an investigation | Record a proposed explanation and the questions that test it. | `record_hypothesis`, `test_hypothesis`, `hypothesis_tests` |
| Capture | Catalogue an accession | Resolve the archive ID and add a revision with its source locator. | `record_by_accession`, `register_biological_record`, `record_sequence_revision`, `sequence_revisions` |
| Capture | Index a completed analysis | Register the software release, input revisions and output files. Check the result against the run log. | `record_analysis`, `add_analysis_input`, `add_analysis_output`, `sequence_provenance` |
| Maintain | Recheck annotations | When a revision changes, compare its feature claims and propose each supported citation for review. | `sequence_features`, `evidence`, `record_annotation`, `reviews` |
| Maintain | Audit a report | When an input changes, find runs that used it and claims that cite their outputs. | `artifact_inputs`, `execution_impact`, `derived_impact`, `source_impact` |
| Capture | File a report | Register the source revision, file the text and link its claims and references. | `record_artifact`, `record_document`, `link_reports_claim`, `link_references_work` |
| Capture | Log a count | A writer reconciles physical changes against the lot history on main. | `inventory`, `stock_history`, `record_stock_event` |
| Capture | Document a judgment | Keep a reviewer's verdict, individual checklist answers and subsequent decision together. | `record_review`, `record_review_check`, `review_checks`, `record_decision` |
| Maintain | Revisit a hypothesis | Compare reviewers’ interpretations and find the decisions attached to each one. | `interpret_evidence`, `hypothesis_evidence`, `hypothesis_decisions` |
| Capture | File a result | Match an export to a question and propose a finding with its locator. | `experiments`, `record_experiment`, `observations`, `record_observation` |
| Maintain | Correct a finding | File the replacement with a reason and check which citations still refer to the original. | `corrections`, `correct_observation`, `affected_claims` |
| Act | Flag a correction | Draft a review list for the authors of affected reports across projects. | `source_impact`, `affected_claims`, `reported_claims`, `affected_decisions` |

1. The researcher supplies an export, draft or corrected source.
2. The agent checks existing entries and proposes changes on a branch.
3. The researcher verifies the evidence and decides what to merge.

The agent role cannot merge. External messages require separate approval.
The graph cannot block a send or track delivery. Check the sending tool for
prior messages. Bring your own agent with access to the Omnigraph CLI.

## Data sources

The lab keeps its files. Each finding points to the source revision and the
row, cell or section a reviewer needs.

| Source | Examples | Feeds |
|---|---|---|
| Archive export | UniProtKB accession and sequence version | `BiologicalRecord`, `SequenceRevision`, `Artifact` |
| Notebook entry | Benchling Notebook | `Experiment`, `Claim` |
| Measurement export | Excel or instrument CSV | `Artifact`, `Observation` |
| Study records | CSV subject lists and comparison tables from R | `StudyUnit`, `StudyGroup`, `Observation` |
| Inventory export | Benchling Inventory | `Sample`, `Container`, `Location` |

Use the stored writes to propose imports on a branch. The cookbook records
work done in other tools. It includes no live connectors, instrument
control, molecular design tools or automatic sync.

## Questions you can ask

A shared finding can lead to different decisions. Reports and judgments
are separate, so a report alone never implies approval.

| Question | Stored query |
|---|---|
| Which projects used this finding in a report? | `reported_claims` |
| Which claims cite this observation? | `affected_claims` |
| What did we observe in this experiment? | `observations` |
| Which decisions should we revisit if this observation changes? | `affected_decisions` |
| Where are the lots with recorded stock changes and how much remains? | `inventory` |

## Sample data

The fictional Image calibration and Protein atlas projects share 40 records
and 63 links. The atlas also tracks two revisions of a protein record. Its
catalogue audit flags a missing label on revision 1.

- The figure legend in Image calibration and the release notes in Protein
  atlas both rely on the original reading from camera B.
- The caption and the scale comparison cite that reading.
- The same line spans 100 pixels on camera A and 125 on camera B. A corrected
  export revises B to 120 pixels. Both claims still cite the original.
- One reviewer asked for a caption revision and the team held the figure.
  Another review led to separate scale bars for the images. Both decisions
  warrant a second look.
- Box BX-001 in the optics cabinet holds four slides.

[seed.md](seed.md) lists the expected results for every read.

## Run it

Paste this prompt into a coding agent such as Claude Code or Codex.

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Biology R&D cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/biology-rd
```

For manual setup follow [local setup](../docs/local-setup.md) with folder
`biology-rd` and Graph ID `bio`. [AGENTS.md](AGENTS.md) has the commands.
