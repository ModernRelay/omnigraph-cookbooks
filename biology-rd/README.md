# Biology R&D records for experiments, materials and decisions

Omnigraph gives biology teams a shared research record for comparing
experiments and reviewing conclusions with AI agents. An agent can
propose a report with each claim linked to the notebook entry or data
row behind it. Scientists can check the sources, record where they
disagree and see which decisions to revisit when a result changes.

A project report usually explains what the team concluded. To decide
whether that conclusion applies to a new study, someone still has to
match the samples, check file versions and find results the report left
out. This cookbook keeps those links with the lab record so the next
reviewer can pick up the work without asking the author to reconstruct it
from memory or chat history.

- **Experiment history.** Compare every recorded test of a hypothesis,
  including experiments with results that no report cites.
- **Materials and samples.** Trace a sequence version to the lots used
  in a study and distinguish their measurements from other readings.
- **Report revisions.** Find the reports that cite a corrected result.
  Check the proposed revision alongside the earlier evidence, reviews
  and decisions.

[Try a project review](#sample-data) ·
[Propose a revision](#propose-a-revision-for-review) ·
[Run the cookbook](#run-it)

> If you are an agent, read [AGENTS.md](AGENTS.md) before running anything.
> It covers permissions, commands and worked examples.

## The data model

An experiment starts with a question. A hypothesis proposes an answer.
A finding records what someone observed and where to check it. A claim
says what the author thinks those findings mean. Two scientists can
cite the same results and reach different conclusions.

```mermaid
graph LR
  Experiment -- tests --> Hypothesis
  Experiment -- belongs to --> Project
  Document -- describes --> Experiment
  Document -- amends --> Document
  Document -- text of --> Artifact
  Observation -- recorded in --> Experiment
  Observation -- located in --> Artifact
  Observation -- corrects --> Observation
  Reading -- quantifies --> Observation
  Document -- reports --> Claim
  Claim -- cites --> Observation
  Claim -- revises --> Claim
  Review -- assesses --> Claim
  Review -- interprets evidence for --> Hypothesis
  Decision -- follows --> Review
```

**Start with one experiment.** Give each finding a source version and
a location, such as a table row or notebook cell. A numeric reading
includes the quantity, value and unit. Link a physical lot only when
the source identifies it.

**Keep earlier reviews intact.** A correction adds a new
finding and explains what changed. The original report still cites the
earlier value. A revised claim needs its own citations and review.

<details>
<summary>Notebook, registry, study design and inventory records</summary>

| Area | Types | Holds |
|---|---|---|
| Registry | `BiologicalEntity`, `BiologicalRecord`, `RecordEdition`, `RecordMapping`, `SequenceRevision` | The lab's identities, archive accessions, cross-references and independent histories of metadata and sequences |
| Inventory | `Material`, `Sample`, `Container`, `Location`, `StockEvent` | Material definitions, lots, barcodes, storage locations and changes in quantity |
| Research | `Project`, `Experiment`, `Hypothesis`, `Person`, `Instrument` | Research questions, proposed explanations, participants and equipment |
| Study design | `StudyUnit`, `StudyGroup` | Subjects or objects followed across observations, group membership and comparisons |
| Analysis | `Artifact`, `Analysis`, `Execution` | File revisions, analyses of sequence records and individual runs with their inputs and outputs |
| Results and reports | `Observation`, `Reading`, `Claim`, `Document` | Findings, numeric readings, interpretations and the versions of notebook entries or reports that present them |
| Review | `Review`, `Decision` | A reviewer's verdict, checklist answers and interpretation of a hypothesis, plus any subsequent decision |

The [Research cookbook](../research/) covers experiments through decisions
without a lab registry. Biology R&D includes those same records and queries.
One finding can support a claim and identify the physical lot measured.
Use the Biology R&D bundle alone for that workflow.

The [field guide](AGENTS.md#how-the-records-fit-together) shows the links
between these records, including the separate histories of archive
entries and sequence versions.

</details>

## Branching and merging

A scientist can keep a disputed interpretation in the research record.
Merging a proposal records what the author said. A scientific review
records whether the reviewer accepts it and why.

- **Proposals.** Give each agent a branch. The supplied agent role can
  read every project and edit any unprotected branch. Only the writer
  and admin roles can merge into main.
- **Review.** A writer examines the changes and runs the
  [proposal check](AGENTS.md#researcher-review) before a three-way merge.
  It flags changes to reviewed wording, outcomes, citations and annotation
  targets. Keep both branches fixed until merge. Direct writes and manual
  merges can bypass the check.
- **Stock.** A writer checks the physical count and logs movements on main.
  An agent's proposal reserves no stock.

## Agents and workflows

Give an agent the study question, the experiments you expect it to cover,
the last report and access to the relevant sources.

> Which conclusions still hold across the studies? Cite the original
> results, explain any exclusions and flag anything you couldn't check.

1. **Check coverage.** Compare the study list with `hypothesis_tests`
   and `project_experiments`. Include uncited findings and name any
   missing experiments or files.
2. **Draft the report.** Compare the latest available readings with the
   results cited in the report. Propose claims and their citations on
   a branch. Identify the data that would change the answer.
3. **Check the draft.** A second reader can form a view from the same
   sources before reading the proposal. Ask where the draft overlooks a
   study or applies a finding beyond the samples it describes.
4. **Decide.** A scientist resolves disagreements and records the
   reasoning. A writer checks the proposed changes before merging.

| Kind | Workflow | What the agent can do | Stored queries |
|---|---|---|---|
| Capture | Start a study | Draft the question and proposed explanations from meeting notes. Confirm the scope with the scientist. | `record_hypothesis`, `record_experiment`, `test_hypothesis`, `link_in_project` |
| Capture | Keep a notebook | File a dated entry under the experiment. Preserve the previous version and explain an amendment. | `record_document`, `link_document_experiment`, `link_amendment`, `experiment_entries` |
| Capture | Reconcile incoming results | Match an export to its registered revision. Record readings and identify a lot when the source names one. | `record_artifact`, `record_observation`, `record_measurement`, `link_measured_sample` |
| Capture | Document a completed analysis | Match the run log to the input and output files. Link a finding to its location in the output. | `record_execution`, `add_execution_input`, `add_execution_output`, `record_observation` |
| Maintain | Check what was tested | Follow a sequence version to the lots used in each experiment. Identify the lot explicitly named in each measurement. | `sequence_experiments`, `sample_runs`, `measurements`, `sample_measurements` |
| Maintain | Compare studies | Identify repeated observations of a subject. Check which groups appear on each side of a comparison and flag missing sides. | `observed_units`, `group_observations`, `study_comparisons`, `incomplete_comparisons` |
| Maintain | Find overlooked results | Compare the findings with claims and earlier reviews. Show the scientist uncited observations and conflicting interpretations. | `uncited_findings`, `citations`, `experiment_results`, `hypothesis_evidence` |
| Capture | Draft a report | Propose claims with citations. Once the author confirms the wording, link the report to the claims it presents. | `record_claim`, `cite_observation`, `record_document`, `link_reports_claim` |
| Maintain | Check a draft | Read the text and the cited sources. Flag unsupported statements, reversed comparisons and values that have since been corrected. | `entries`, `reported_claims`, `evidence`, `citations_with_corrections` |
| Capture | Document a decision | Record the scientist's verdict, checklist answers, interpretation and decision from the review notes. | `record_review`, `record_review_check`, `interpret_evidence`, `record_decision` |
| Maintain | Reassess a conclusion | When a source changes, identify the claims that use it. Propose a correction or a revised interpretation with a reason. | `correct_observation`, `affected_claims`, `claim_revisions`, `revise_claim` |
| Act | Brief report authors | Draft a note for each author. Distinguish reports citing the old value from those that might be affected through a shared input file. | `reported_claims`, `affected_decisions`, `execution_impact`, `derived_impact` |

For missing results, give the agent a list of the files or samples you
expected. For messages, it must use its own tools, check for earlier
sends and get your approval. The graph has no record of delivery.

## Data sources

Start with one report your team expects to revise. Bring its source files
and the IDs of the experiments and samples it covers. An agent can help
map the fields to the [stored queries](queries/). A scientist checks the
matches before the team relies on them.

| Source | Examples | Feeds |
|---|---|---|
| Lab notes and reports | Benchling Notebook exports, study reports | `Document`, `Experiment`, `Claim` |
| Biological registry | Benchling Registry, UniProtKB accessions and sequence versions | `BiologicalEntity`, `BiologicalRecord`, `RecordEdition`, `SequenceRevision` |
| Physical inventory | Benchling Inventory exports, barcode lists | `Material`, `Sample`, `Container`, `Location` |
| Results | Instrument CSV files, Excel workbooks, comparison tables from R | `Observation`, `Reading`, `StudyUnit`, `StudyGroup` |
| Computational analysis | Jupyter notebooks, Nextflow run logs and outputs from Seqera Platform | `Execution`, `Artifact`, `Observation` |

**Evaluating a move from Benchling.** Pilot one report alongside your
current workflow. Give two readers the same study list, source files
and agent access. One uses the existing notebook and the other uses
the graph. After a correction, compare which cited versions, omitted
findings and earlier reviews each reader recovers. Count the time spent
mapping exports and keeping links current as well as the review itself.

Scientists and agents use the Omnigraph CLI to query the record and
review proposals. Your team supplies the agent and keeps the source
files available. The cookbook has no notebook editor, molecular design
tools, electronic signatures, live connectors or project-level access
controls.

**For teams using Nextflow and Seqera.** Keep running and monitoring
workflows there. Link the cited output to the
[completed run](AGENTS.md#record-a-completed-computation) in Omnigraph.
If several runs produced the same file, check the run logs before
attributing a finding to one of them.

## Questions you can ask

The answers follow recorded links across projects. The decision history
shows which claims a reviewer assessed. It cannot establish which files
that person opened.

| Question | Stored query |
|---|---|
| Which projects used this finding in a report? | `reported_claims` |
| Which claims cite this observation? | `affected_claims` |
| What did we observe in this experiment? | `observations` |
| Which decisions are linked to this observation through a review? | `affected_decisions` |
| Where are the lots with recorded stock changes and how much remains? | `inventory` |

## Sample data

The sample has 61 records and 99 links across two fictional projects,
Image calibration and Protein atlas. Both investigate whether two
cameras use the same image scale.

### Review a draft with an agent

[Open the local sample](AGENTS.md#open-the-local-sample) to check the
draft against the files and notebook. You can do this on your own machine.
Proposing and merging a revision with separate roles takes a served graph.

Give the agent this assignment.

> Our draft says the two cameras always produce images at different
> scales. Check every experiment that addressed this question. Show
> which evidence was available at the time of review, which results
> came later and what you would change in the draft. Cite each source.

<details>
<summary>Check the answer against the files and notebook</summary>

The [original export](archive/calibration/v1/calibration.csv) shows a
reference line spanning 100 and 125 pixels. Both reports cite the
original camera B reading. The [corrected export](archive/calibration/v2/calibration.csv)
excludes a five-pixel margin. It became available on October 6, after
the reviews. The difference falls from 25 to 20 pixels. The calibration
pair still has different scales.

Lee wrote both reports and accepted the comparison. Morgan agreed the
values differed and asked Lee to specify which pair the report meant.
The decision to use separate scale bars followed Lee's review.

On October 7 the atlas team recorded 80 pixels on both cameras in
the first version of its notebook entry. The `uncited_findings` query
returns both lengths, the image width and the corrected calibration.
Only the two lengths bear directly on the comparison in the atlas.
The word **always** goes beyond the evidence. A reviewer who reads only
the reports will miss this second comparison.

| Question | Answer on a fresh graph |
|---|---|
| Which projects used the original reading? | Image calibration used it in a figure legend and Protein atlas in its release notes. |
| Which claims cite it? | One flags a caption that gives 100 pixels for camera B. The other says the two calibration images have different scales. |
| What did the calibration experiment record? | Camera A measured 100 pixels. Camera B measured 125, corrected to 120. |
| Which decisions followed? | The team held the figure for correction and chose a separate scale bar for each image. |
| What stock remains? | Four slides in box BX-001 in the optics cabinet. |

</details>

### Propose a revision for review

On a served graph, [revise the report](AGENTS.md#propose-a-report-revision).
Give another reader the branch name and the original report ID. They can
recover the new wording and all four readings. The original reviews stay
with the earlier claim. A writer checks the proposal before merging.

### Trace a protein record

[Follow the registry links](AGENTS.md#reconcile-archive-records) for
protein A1. Archive editions 7 and 8 describe sequence version 1.
The lab linked that version to the slide lot in the atlas experiment.
The notebook gives the image width as 640 pixels. The 80-pixel readings
describe a reference line, so they answer a different question.

The audit found a blank feature label on version 1. The record leaves
the label on version 2 unknown. [seed.md](seed.md) lists all expected
query results and identifies the sources included in the sample.

### Protein design campaigns

These published campaigns are separate from the sample graph. Ask an
agent to check the authors' counts against the sources and identify
which questions they left open.

- **What was tested?** In [Anthropic's study with Adaptyv Bio and Twist
  Bioscience](https://www.anthropic.com/research/claude-scorpion-toxin-binder-design),
  17 of 211 designs met the authors' binding criteria. The authors say
  they did not test neutralization. Keep that question open.
- **Which results belong in the denominator?** The earlier campaign's
  [public release](https://huggingface.co/datasets/Anthropic/claude-protein-binder-design/blob/main/data/README.md)
  covers 1,440 designs. The [paper](https://assets.claude.com/30bf50e22a01388bb29bf077ee3f244531594b7a.pdf#page=9)
  excludes 120 inconclusive results. The reported rate is 354 of 1,320
  (26.8%). Using all 1,440 would count the inconclusive cases as failures.

For examples with source data and analysis notebooks, see
[Levy et al., Tabula Muris and the Human Protein Atlas](study-design.md#published-data-and-notebooks).
The checks there cover record identity and source locations.

## Run it

**From a checkout**, [open the sample](AGENTS.md#open-the-local-sample)
and check the draft with the Omnigraph CLI. For separate agent and
writer roles, follow [local setup](../docs/local-setup.md) using folder
`biology-rd` and graph ID `bio`.

**From the published collection**, paste this prompt into a coding agent
such as Claude Code or Codex.

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Biology R&D cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/biology-rd
```

[AGENTS.md](AGENTS.md) has the worked queries and proposal checks.
