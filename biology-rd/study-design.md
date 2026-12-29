# What does one study observation mean?

A measurement can be the seventh reading of one plant, belong to three
groups and contribute to several comparisons. A single row count answers
none of those questions. Preserve the finding and its source once.

| Question | Record | Count |
|---|---|---|
| What did the source report? | Observation, experiment, artifact and locator | Distinct observations |
| Which subject or object does it identify? | Optional ObservedUnit link to a StudyUnit keyed by namespace and local ID | Distinct linked units, with missing IDs reported separately |
| How was the finding classified? | One GroupedIn link per reported level | Memberships, or distinct observations after filtering |
| What groups were declared? | StudyGroup with a GroupOf link unique by experiment, factor and level | Groups, including empty ones |
| Which groups did a result compare? | A separate sourced observation with focal and reference ContrastTerm links | Results, or terms per side |

A technical repeat label describes one observation. The role of a control
describes a group in the design. A reference side describes a group's use
in one comparison. Each can change without changing the other two.
See the [group and unit guidance](AGENTS.md#read-groups-units-and-comparisons).

## Evidence used to choose the model

Each finding below is an archived row or session. For each, recover the
source and locator, the exact set of factor and level pairs, the scoped ID
when available and any comparison sides. Include every finding, even when
one of these sets is empty. Never parse a slug to recover a fact.

| Source | Findings | Memberships | Scoped IDs | Distinction tested |
|---|---:|---:|---:|---|
| [Levy et al.](https://zenodo.org/records/7622958) · [notebooks](https://github.com/dattalab/spontaneous-behavior-reflects-individuality-not-estrous/tree/3579dcbb267f871b7d2dc50f112d4e129eb389cd) | 392 | 1,184 | 32 | The two cohorts reuse all 16 local IDs. ID 02_01 has 15 sessions in one and 14 in the other. |
| [R CO2](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/zCO2.html) | 84 | 252 | 12 | Each plant has seven rows. Keep Type, Treatment and conc independently. |
| [R sleep](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/sleep.html) | 20 | 20 | 10 | One participant ID appears in both groups. |
| [R PlantGrowth](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/PlantGrowth.html) and [ETH comparison table](https://people.math.ethz.ch/~meierluk/teaching/anova/contrasts-and-multiple-testing.html) | 33 | 30 | 0 | Thirty weights lack subject IDs. Three reported contrasts have six terms. The group trt1 changes sides. |
| [Brandt](https://rdrr.io/cran/agridat/man/brandt.switchback.html) | 30 | 90 | 10 | Group, treatment and period classify the same row. |
| [Patterson and Lucas](https://rdrr.io/cran/agridat/man/patterson.switchback.html) | 36 | 72 | 12 | Twelve different three-period sequences reuse four treatment labels. |
| **Total** | **595** | **1,648** | **76** | **55 groups, 562 findings with an ID and 33 without** |

For Levy, collapse the 49 rows per session UUID in each main mean table
only after checking agreement on mouse ID, rep and available group and cage
fields. Keep cohort and rep as factors. This tests session metadata.
It does not reproduce the paper's analyses. For CO2, check the Plant column
and dimensions against [R's data file](https://github.com/wch/r-source/blob/trunk/src/library/datasets/data/CO2.rda)
before importing. A similarly named atmospheric series has no plant IDs.

Six additional fictional findings test a declared empty control, a subject
without a group, explicit technical repeats and a repeat without an ID.
The public totals exclude these controls.

## What changed when we removed a concept?

The same data and counterexamples ran on disposable Omnigraph 0.18.1 graphs
on macOS and Linux. Size counts nodes and edges including the controls.
We did not measure bytes or latency.

| Representation | Records | Decisive observation |
|---|---:|---|
| One group per observation | 2,536 after projection | The full batch failed atomically. Keeping the first membership retained 592 of 1,648 and lost all comparison sides. |
| Factor and level on direct links to the experiment | 3,481 | All populated groups survived. The declared empty control vanished. |
| Unit ID and repeat copied onto every membership | 3,601 | A unit without a membership vanished. Changing one copy left two IDs for one finding. |
| Unit ID on the observation | 3,601 | Static answers matched. A guarded write could refuse reassignment, but a keyed bulk merge replaced the ID. |
| Separate unit with a free slug and a unique source pair | 4,245 | A second unit link failed. Reusing a slug with a different source ID relabelled three readings at once. |
| **Unit keyed by the source pair** | **4,245** | The pair itself identifies the unit. A second distinct unit link fails. No independent slug can be reassigned. |

The extra 644 records over a scalar ID are 78 units and 566 links. The
extra work for a writer is resolving a unit key. This buys enforcement
across both mutation and bulk import. A read-only export could use the
scalar design. An empty group and a comparison both need an addressable
group independent of any particular reading. No case required a separate
factor registry, membership node or comparison object beyond a result row.

## What the checks establish

- **Fidelity and composition.** Compare exact tuples, including the source
  locator. Read units and memberships separately. Joining them as required
  paths would hide unidentified and ungrouped readings.
- **Integrity.** The graph refuses duplicate levels within a factor, a
  second unit and opposing sides for the same result and group. Cross-study
  links, empty factor or level strings and one-sided results require the
  [review queries](queries/study.gq). They do not block a merge by themselves.
- **Consistency.** Split the annotations, then replay the 2,228 keyed links
  in reverse. Replaying all 4,245 records also preserves the answers. In
  both merge orders, identical links converge, independent groups accumulate
  and conflicting units or sides fail without changing the first merge.
- **Evolvability.** A source that combines two grouping variables into one
  label may lose the information needed to recover each variable. Keeping
  factors separate lets a study add a new one without relabelling the old.
- **Economy.** Revisit the design if the workload needs planned assignments
  without observations, nested units, weighted contrasts or independent
  sources for each membership. The current evidence does not establish
  independence, assigned treatment, chronology or a global biological ID.

## Did independent writers agree?

Two agents using the same model separately encoded a packet of 11 findings
from sleep, Levy, PlantGrowth and a fictional slide example. Both received
the guide and the same source facts, without expected answers. They agreed
on all 84 graph records after normalizing JSON and row order. Both matched
the source checks for 11 findings, 13 groups, 12 memberships, four subject
links and six comparison terms. Both merge orders preserved the answers.

The comparison caught a mistake in the original import. Both agents left
the two cohort roles absent. The importer had assigned observational roles
based on the cohort names alone. The revised mapping omits both. This
small, explicit packet tests the convention.

For a second test, we froze a new packet and its expected records before
giving the packet to Sonnet and Opus in separate dev boxes. It held excerpts
from [Orange](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/Orange.html),
[Loblolly](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/Loblolly.html)
and [trees](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/trees.html).
The packet named the fields to capture and gave the key conventions. Tree
numbers identified individual orange trees. A pine seed source described a
group. Two measurements on one cherry row needed separate locators.

Each writer matched all 66 expected records for 12 findings, with no extras.
Both withheld an unlocatable note and a contradictory one. We loaded the
submissions on sibling branches. Both merge orders and subsequent replays
retained exactly those records plus six existing experiments and artifacts.
This tests one guided packet per model. It cannot establish how either
model would choose the fields or resolve a poorly specified source.

We then tested [UCI Iris](https://archive.ics.uci.edu/dataset/53/iris).
Rows 10, 35 and 38 of iris.data have identical values. The archive flags
one field in row 35 and two in row 38. The packet gave both files' rows
and the archive notice, and asked for the original measurements and the
specified replacements. Each model independently matched the 48 expected
records. Both retained 12 originals, three replacements and the three
correction links in both merge orders. Neither inferred that identical
values established a shared flower or that the files had a known release
order. These are guided examples with public data. The models may have
encountered the source tables before.

Agreement on identical inputs can miss data loss on a partial replay.
The [proposal tool](client/proposal.py) preserves a known group role,
unit kind, repeat label, outcome and target version when a later import
omits them. The served tests run both orders through stored writes
and JSONL, then check the fields and the resolved mapping.

In the larger archive replay, we reversed the rows within each batch and
omitted 2,988 previously populated values. A raw merge kept the same row
count while clearing 2,978 target versions, nine labels and one length.
The proposal check refused that branch. With the additive import, the
export matched the baseline down to every field and ID.

## Why key the finding and correction links?

Replaying only the study annotations missed a failure. A stored write and
a bulk import created the same finding on separate branches. Without
endpoint keys, each writer created a distinct link to the same experiment
and source. Merging violated the one-experiment and one-source constraints.
Keying RecordedIn and FromArtifact fixed the finding. The same test with a
correction failed until Corrects was keyed too. With all three keys, equal
submissions converged in either order and differing text caused a conflict.
On a single branch, keyed writes can still replace non-key fields.

The archive adds a related constraint. A local ID can own only one
version or source slot. A key on the endpoints alone still lets a replay
replace that value. Including the version on EditionOf and RevisionOf and
the slot on ReportedIn makes reassignment a second link, rejected by the
single-link constraint. A missing target version on TargetsRecord remains
eligible for enrichment.

The [cookbook checker](../scripts/check-cookbooks.py) exercises the smaller
fictional regressions. The public studies are evaluation data only. The
[seed](seed.md) stays fictional.

## What must agree across proposals?

Give two writers the same new file URI, the location of a corrected
reading and a shared claim revision ID. Neither writer has a local file
or observation ID. In both merge orders, the checker requires **two
successful merges** and one corrected observation, reading, lot link
and claim revision. Counting final rows alone would also pass if the
second merge failed. It checks the preview and the actual receipt.

The [proposal client](client/proposal.py) reuses an assigned artifact
ID or defaults to the immutable URI. A new finding uses the experiment,
artifact and source slot. Two equal values at different locations still
represent two findings. A revision link uses the two claim IDs. Putting
the reason into the key would expose free text in identifiers. The
client instead refuses a changed reason on replay. Different reasons on
sibling branches under one ID conflict. Distinct proposals can revise
the same claim and both survive.

The same two-order check applies to a new review racing with a change
to citations or sequence annotations. The proposal check refuses the
second change when it would extend the scope of an assessment. Exact
replays remain valid. These are deterministic software tests with fixed
inputs. They do not measure how often a model will choose the right
source slot, identify a correction or agree on its interpretation.

## Why a reading is optional

The original design stored the number on the link from an observation
to a physical lot. The image scale example has readings without that
link. Putting optional value, quantity and unit fields on the observation
admitted a value with no unit. A Reading instead requires all three. One
extra join preserves the distinction between an unquantified finding
and an incomplete scalar. The lot link remains independent. The checker
rejects a partial reading and two readings for one observation.

## Published data and notebooks

We used public data from these studies to check how Omnigraph preserves
identities and source locations across files. We used archived notebook
outputs and metadata in separate graphs. The authors' scientific
conclusions remain outside the scope of those checks.

| Study | Data and analysis | What we checked |
|---|---|---|
| [Levy et al. on individual variation in mouse behavior](https://doi.org/10.1016/j.cub.2023.02.035) | [Data](https://zenodo.org/records/7622958) · [Figure 3A](https://github.com/dattalab/spontaneous-behavior-reflects-individuality-not-estrous/blob/3579dcbb267f871b7d2dc50f112d4e129eb389cd/Fig3_A.ipynb) · [All notebooks](https://github.com/dattalab/spontaneous-behavior-reflects-individuality-not-estrous/tree/3579dcbb267f871b7d2dc50f112d4e129eb389cd) | The two cohorts reuse 16 animal IDs. Keeping them separate gave 32 animals across 392 sessions. We also traced four example claims to output cells using records of seven notebook runs. |
| [Tabula Muris mouse cell atlas](https://doi.org/10.1038/s41586-018-0590-4) | [Study data](https://biohub.org/tabula-muris/) · [Run metadata (TSV)](https://www.ebi.ac.uk/ena/portal/api/filereport?accession=PRJNA432002&result=read_run&fields=study_accession,sample_accession,experiment_accession,run_accession,tax_id&format=tsv&limit=0) · [Figure 1b notebook](https://github.com/czbiohub-sf/tabula-muris/blob/dedd8352d4348150e199162f966f7442976acdd3/01_figure1/figure1b.ipynb) | The archive linked 99,868 run IDs to 46 sample IDs. A run count would overstate the number of distinct sample records. |
| [Fagerberg et al. on human tissue expression](https://pubmed.ncbi.nlm.nih.gov/24309898/) | [Human Protein Atlas study](https://www.ncbi.nlm.nih.gov/bioproject/PRJEB4337) · [Run metadata (TSV)](https://www.ebi.ac.uk/ena/portal/api/filereport?accession=PRJEB4337&result=read_run&fields=study_accession,sample_accession,experiment_accession,run_accession,tax_id&format=tsv&limit=0) | Reimporting 171 runs in reverse order preserved their links to 95 sample IDs. |

**Check a figure with an agent.** Ask which columns the two tests in
Levy's Figure 3A notebook use. Both print the label `kld p value`.
Counting all cells from zero in the linked revision, cell 13 uses `KLD`
and cell 19 uses `cv`. Both read data from `mean_df_female.csv`. A reviewer
can distinguish the results by checking the calculation in each cell.
