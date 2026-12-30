# Biology R&D: a system of record for scientists working with AI agents

Omnigraph gives biology labs a system of record for research with AI
agents. Scientists use it to plan studies, maintain a biological registry,
manage sample inventory and keep lab notebooks. An agent can find the
samples and data behind an earlier experiment, run a new analysis in the
lab’s computing environment and propose an update with the code and
results. A scientist reviews the changes before they enter the shared
record.

To repeat an experiment, you may need to match a protein accession in
the registry to a tube barcode in the freezer log and a sample ID in an
analysis notebook. This cookbook links those records so you can tell
which version the team tested, how much material remains and which
results came from that lot.

- **Maintain a biological registry.** Register genes, proteins and plasmids
  under lab IDs. Track which archive updates change a sequence and which
  only change its annotations.
- **Manage samples and inventory.** Locate a lot, check its recorded balance
  and reconcile receipts, transfers and use against a physical count.
- **Analyze experimental data.** Have an agent check the study groups, run
  a notebook and return a figure with the data, code and parameters a
  colleague needs to reproduce it.

[Workflows for scientists and agents](#agents-and-workflows) ·
[Sample assignments](#sample-data) · [Setup](#run-it)

> If you are an agent, read [AGENTS.md](AGENTS.md) before running anything.
> It covers permissions, identity rules, review checks and sample tasks.

## The data model

```mermaid
graph TD
  RecordEdition -- edition of --> BiologicalRecord
  RecordEdition -- identifies --> BiologicalEntity
  RecordEdition -- describes --> SequenceRevision
  Material -- represents --> SequenceRevision
  Sample -- lot of --> Material
  Sample -- held in --> Container
  StockEvent -- changes count of --> Sample
  Experiment -- uses --> Sample
  Document -- describes --> Experiment
  Observation -- recorded in --> Experiment
  Observation -- measured on --> Sample
  Observation -- located in --> Artifact
  Execution -- reads --> Artifact
  Execution -- produces --> Artifact
  Claim -- cites --> Observation
```

| Area | Types | What the lab records |
|---|---|---|
| Biological registry | `BiologicalEntity`, `BiologicalRecord`, `RecordEdition`, `RecordMapping`, `SequenceRevision` | Lab identities, archive accessions, cross-references, sequence versions and where to find them |
| Inventory | `Material`, `Sample`, `Container`, `Location`, `StockEvent` | Material definitions, physical lots, barcodes, storage locations and changes in quantity |
| Study planning | `Project`, `Hypothesis`, `Experiment`, `StudyGroup`, `StudyUnit` | Questions, predictions, comparison groups and the subjects or objects followed across observations |
| Lab notebook | `Person`, `Instrument`, `Document` | Who did the work, which equipment they used and the versions of entries and reports |
| Computation | `Artifact`, `Execution`, `Analysis` | File revisions, individual runs with their inputs and outputs, and reports about sequence revisions |
| Results | `Observation`, `Reading` | Findings with source locations and, where applicable, values, units, limits and uncertainty |
| Interpretation | `Claim`, `Review`, `Decision` | What the authors concluded, how reviewers interpreted the evidence and what the team decided |

- **A measurement needs a quantity, value and unit.** The schema rejects
  a partial reading and negative standard uncertainty. A qualitative
  finding can stand on its own.
- **A registry update can leave the sequence unchanged.** Keep the archive
  edition and sequence version separate so a label correction preserves
  the link from a lot to the sequence the lab used.
- **A lot can play different roles.** Record which lots an experiment
  used. Attribute a measurement to a lot only when its source identifies it.
- **One subject can have many measurements.** Keep the same subject ID
  across visits. Keep IDs from independent numbering systems separate.
- **A rerun has its own history.** Even when two runs produce the same
  file, each keeps its own inputs, software release and start time.

The [Research cookbook](../research/) covers experiments, findings and
decisions across disciplines. Biology R&D includes those records and adds
the registry, inventory, notebook and run history. A lab can deploy
Biology R&D on its own.

## Branching and merging

One agent can reconcile a registry export while another analyzes results.
Give each a branch. A writer checks the proposals and merges accepted
changes into main. A scientific review records a separate judgment about
what the evidence supports.

- **Permissions.** The agent role can read every project and write on
  any unprotected branch. Only writers and admins can merge into main.
- **History.** Each commit records its parents, branch, time and actor
  when known. Use the commit ID to check which results and citations
  were in the graph when the team made a decision.
- **Review.** A writer [compares the proposal](AGENTS.md#researcher-review)
  with the earlier wording, evidence and reviews before a three-way merge.
  A clean merge can still change what a reviewed claim cites.
- **Inventory.** A writer verifies the physical count, units and balances
  before [posting a transfer](AGENTS.md#transfer-counted-stock-between-lots)
  on main. A proposal reserves no stock. The graph can record a negative
  balance.

## Agents and workflows

Give the agent the study question, the expected samples and files, and
access to the lab’s tools and the Omnigraph CLI. The list tells the agent
what to flag as missing. A scientist approves outside work and judges
the result.

| Kind | Workflow | What to ask the agent | Stored queries |
|---|---|---|---|
| Maintain | Review prior work | Before we start, summarize earlier tests and the papers our notes cite. Flag uncited findings and disagreements between reviewers. | `hypothesis_tests`, `bibliography`, `uncited_findings`, `hypothesis_evidence` |
| Capture | Plan a study | From our agreed plan, record the question, hypothesis, comparison groups and what we’ll count as one subject. | `record_experiment`, `record_hypothesis`, `test_hypothesis`, `record_group` |
| Capture | Register a biological entity | Check this accession against the issuing database. Link the source edition to the lab identity I confirm. | `record_by_accession`, `register_biological_record`, `record_edition`, `identify_entity` |
| Maintain | Reconcile a database release | Which accessions now point to a new sequence version? Which labels changed? List experiments that used the previous versions. | `record_editions`, `edition_sequences`, `record_sequence_revision`, `sequence_experiments` |
| Capture | Receive a sample | Match the shipment to a material and, where documented, a sequence version. Register the lot and barcode at the storage location. | `record_material`, `link_material_revision`, `record_container`, `record_sample` |
| Maintain | Reconcile stock | Compare today’s count with receipts, transfers and use. Flag discrepancies for the writer who posts the changes. | `inventory`, `stock_history`, `record_stock_event`, `record_transfer` |
| Capture | Keep the lab notebook | File today’s entry, including deviations from the plan. Link the experiment, samples and instruments we used. | `record_document`, `link_document_experiment`, `link_used_sample`, `link_used_instrument` |
| Capture | Import results | Match this export to the experiment. Retain each value, unit, source row and measured lot where known. | `record_artifact`, `record_observation`, `record_measurement`, `link_measured_sample` |
| Maintain | Check data quality | Before analysis, flag repeated observations, groups from another experiment and comparisons with only one side recorded. | `observed_units`, `group_observations`, `misplaced_observations`, `incomplete_comparisons` |
| Act | Run an analysis | After approval, run the notebook or workflow. Return the figure, its data table and the files needed to reproduce it. | `record_execution`, `add_execution_input`, `add_execution_output`, `execution_inputs` |
| Capture | Report findings and decisions | Draft a conclusion with citations. After review, record each scientist’s verdict, interpretation and decision. | `record_claim`, `record_review`, `interpret_evidence`, `record_decision` |
| Act | Respond to a correction | Find reports citing the old value and downstream analyses that warrant review. Draft a note to the authors identifying decisions to revisit. | `correct_observation`, `reported_claims`, `execution_impact`, `affected_decisions` |

### Maintain the registry and inventory

When a shipment arrives, ask the agent to match the supplier’s IDs to
the [registry](AGENTS.md#reconcile-archive-records). Matching names or
sequences alone cannot establish identity. A scientist checks the source
and decides whether to reuse an identity or create one with `register_entity`.
The agent links the new lot to the material. When the source names a
sequence version, the agent links it to that edition with `describe_revision`.

Choose a counting unit for each lot, such as slides or vials. Record
changes as whole numbers. Check the barcode and physical count against
the [stock history](AGENTS.md#record-physical-changes-as-a-writer).
A lot with no recorded movements has an unknown balance. A writer resolves
differences, records receipts and use, and checks both lots before
[transferring stock](AGENTS.md#transfer-counted-stock-between-lots).

### Run an analysis with an agent

> Compare the two study groups. Show me which samples have repeat
> measurements, which you would exclude and why. Once I approve the
> inputs and method, summarize the readings per subject and plot both
> groups. Return the table behind the figure and the files a colleague
> needs to reproduce it.

1. **Agree on inputs.** Compare the expected samples and study groups with
   `sample_measurements`, `measurements` and `study_groups`. The scientist
   resolves ambiguous IDs, units and exclusions.
2. **Run the calculation.** With permission and access, the agent can
   run Python or R in a notebook, launch a Nextflow workflow through
   Seqera Platform or run a workflow in Latch. The agent checks the logs
   and flags missing outputs.
3. **Return the result.** The agent links each reported finding to an
   output row or notebook cell. The
   [run record](AGENTS.md#record-a-completed-computation) points to the
   data, code, parameters and environment used.
4. **Review and decide.** A colleague checks `execution_outputs` and
   `evidence` against the files. A scientist decides whether the comparison
   supports the hypothesis or needs a rerun. Link the accepted text to
   its claims with `link_reports_claim`.

Branch permissions cover graph writes. They cannot stop a compute job
or a message. Get approval before launching a job or sending a draft.
Check the external run or delivery history before repeating either action.
The cookbook records completed runs with outputs. The compute platform
tracks queued jobs and attempts that produced no output. Delivery history
stays in the messaging tool.

## Data sources

| Source | Examples | Feeds |
|---|---|---|
| Registry and archives | Benchling Registry, UniProtKB, Ensembl | `BiologicalRecord`, `RecordEdition`, `SequenceRevision` |
| Inventory and sample sheets | Benchling Inventory, barcode and storage exports | `Material`, `Sample`, `Container`, `Location`, `StockEvent` |
| Study plans and lab notes | Benchling Notebook, protocol files, project reports | `Experiment`, `Document`, `Artifact`, `Claim` |
| Instrument and analysis results | Instrument CSVs, Excel workbooks, tables from R | `Observation`, `Reading`, `StudyUnit`, `StudyGroup` |
| Computational work | Jupyter notebooks, Nextflow logs, Seqera Platform and Latch outputs | `Execution`, `Artifact`, `Observation` |

Your team supplies the agent, keeps source files available and maps
exports to the [stored queries](queries/). The cookbook includes no live
connectors. Ordering supplies, booking instruments and operating equipment
stay in the lab’s existing systems.

**Evaluating a move from Benchling.** Use Omnigraph as the primary record
for one study. Ask a second scientist to locate the lot, reconcile its
balance, reproduce a figure and identify decisions to revisit after a
correction. Compare the time and missing information in each system,
including the work of mapping exports. Teams that need a notebook editor,
molecular design tools, electronic signatures or per-project access
controls will need to provide those separately.

## Questions you can ask

- **Which experiments used this sequence version?** Follow
  `record_by_accession` through `record_editions` and `edition_sequences`
  to `sequence_experiments`.
- **Which inputs produced this figure?** Check `artifact_executions` and
  `execution_inputs`. When several runs produced the same file, check the
  logs before attributing the figure to one of them.

| Question | Stored query |
|---|---|
| Which projects used this finding in a report? | `reported_claims` |
| Which claims cite this observation? | `affected_claims` |
| What did we observe in this experiment? | `observations` |
| Which decisions are linked to this observation through a review? | `affected_decisions` |
| Where are the lots with recorded stock changes and how much remains? | `inventory` |

## Sample data

[Open the local sample](AGENTS.md#open-the-local-sample) to try these
assignments with an agent. The graph contains 61 records and 99 links
across two fictional projects, Image calibration and Protein atlas.

### Check a protein and its stock

> Which version of protein A1 did the atlas team use? Do we have four
> slides left from that lot?

[Check the registry and inventory](AGENTS.md#check-the-registry-and-inventory).
Editions 7 and 8 of Demo A1 describe sequence version 1. The atlas team
used material linked to that version, from lot `atlas-lot` in box AT-001.
Its balance is unknown. The four slides in box BX-001 belong to another
lot, `slides`. Only the image width of 640 pixels explicitly names the
atlas lot as the measured sample.

### Reproduce a calculation

> Use both versions of the calibration export to calculate the difference
> between cameras B and A. Show how the correction changed the answer and
> leave the code and results for a colleague to check.

The [original export](archive/calibration/v1/calibration.csv) gives
125 − 100 = 25 pixels. The
[corrected export](archive/calibration/v2/calibration.csv) excludes a
five-pixel margin, giving 120 − 100 = 20 pixels. These are two versions
of the same observation. Ask an agent to
[reproduce the calculation](AGENTS.md#reproduce-a-calculation) and
report which files and values it used.

### Review a draft with an agent

> Our draft says the cameras always produce images at different scales.
> Compare every experiment that tested this. Which evidence was available
> at review time, what came later and how would you revise the draft?

Both reports cite the original camera B reading. The correction arrived
on October 6, after review. The calibration images still have different
scales. On October 7 the atlas team recorded 80 pixels on both cameras.
The word **always** goes beyond the evidence. On a served graph an agent
can [propose a revision](AGENTS.md#propose-a-report-revision) with all
four readings. The original reviews stay with the earlier claim.

| Question | Answer on a fresh graph |
|---|---|
| Which projects used the original reading? | Image calibration used it in a figure legend and Protein atlas in its release notes. |
| Which claims cite it? | One flags a caption that gives 100 pixels for camera B. The other says the two calibration images have different scales. |
| What did the calibration experiment record? | Camera A measured 100 pixels. Camera B measured 125, corrected to 120. |
| Which decisions followed? | The team held the figure for correction and chose a separate scale bar for each image. |
| What stock remains? | Four slides in box BX-001 in the optics cabinet. |

[seed.md](seed.md) describes the sources and expected query results.

### Analyze published data

> Before comparing cohorts, count animals and recording sessions in each
> file. Show me where the IDs overlap and return one row per animal.

In [Levy et al.’s mouse behavior data](https://zenodo.org/records/7622958),
`mean_df_female.csv` and `mean_df_male.csv` reuse the same 16 values in
the `mouse` column. Counting each ID within its cohort gives 32 animals.
The `uuid` column identifies 392 sessions, 200 in the female cohort and
192 in the male cohort. The authors’ [Figure 3A notebook][figure-3a]
reads only the female table. Use the
[study unit guide](AGENTS.md#read-groups-units-and-comparisons) to keep
both sets of IDs distinct.

See [published data and notebooks](study-design.md#published-data-and-notebooks)
for the checks on this study, Tabula Muris and the Human Protein Atlas.
These datasets and the campaigns below are separate from the sample graph.

[figure-3a]: https://github.com/dattalab/spontaneous-behavior-reflects-individuality-not-estrous/blob/3579dcbb267f871b7d2dc50f112d4e129eb389cd/Fig3_A.ipynb

### Protein design campaigns

Ask an agent to check the authors’ counts against the sources and
identify which questions they left open.

- **What was tested?** In [Anthropic's study with Adaptyv Bio and Twist
  Bioscience](https://www.anthropic.com/research/claude-scorpion-toxin-binder-design),
  17 of 211 designs met the authors' binding criteria. The authors say
  they did not test neutralization. Keep that question open.
- **Which results belong in the denominator?** The earlier campaign's
  [public release](https://huggingface.co/datasets/Anthropic/claude-protein-binder-design/blob/main/data/README.md)
  covers 1,440 designs. The [paper](https://assets.claude.com/30bf50e22a01388bb29bf077ee3f244531594b7a.pdf#page=9)
  excludes 120 inconclusive results. The reported rate is 354 of 1,320
  (26.8%). Using all 1,440 would count the inconclusive cases as failures.

## Run it

**From a checkout**, [open the sample](AGENTS.md#open-the-local-sample)
and choose a registry, inventory or analysis task. For separate agent
and writer roles, follow [local setup](../docs/local-setup.md) using folder
`biology-rd` and graph ID `bio`.

**From the published collection**, paste this prompt into a coding agent
such as Claude Code or Codex.

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Biology R&D cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/biology-rd
```

[AGENTS.md](AGENTS.md) explains how to check the sample and review proposals.
