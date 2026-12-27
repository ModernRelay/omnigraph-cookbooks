# Working in the lab notebook

Follow [local setup](../docs/local-setup.md) for graph `lab`. Run
`omnigraph skill show` and inspect the live schema before writing.
The example reader can read the entire graph. Writers and admins can write
main and merge. Only admins deploy. The agent can change any unprotected
branch, so coordinate branch names and check the authors before merging.

## Start with the smallest useful record

An Experiment asks the question. An Artifact identifies a source revision.
An Observation locates a finding in that source and experiment. A Claim
interprets one or more observations. Corrects and Revises link successors.
Add Person, Review and Decision when someone has judged a claim or acted
on a judgment. A reviewed version owns its wording, outcome and citations.
Changing even one citation calls for a fresh revision and a new review.

Use study units and groups for reported breakdowns, hypotheses for proposed
answers, file dependencies and executions for provenance, the registry for
archive identities, and stock for physical lots. Projects and the publication
catalogue are optional. The [module checks](../scripts/check-cookbooks.py)
derive smaller schemas and lint their queries from this single bundle. Setup
installs the whole graph.

## Inspect the evidence

```sh
omnigraph schema show --target local-reader --graph lab
omnigraph query experiments --target local-reader --graph lab
omnigraph query observations --target local-reader --graph lab --params '{"experiment":"scale"}'
omnigraph query affected_claims --target local-reader --graph lab --params '{"observation":"cam-b"}'
omnigraph query evidence --target local-reader --graph lab --params '{"claim":"different-scales"}'
```

When a source changes, run affected_claims and inspect evidence for each
returned ID. Draft a review list. Check the external tool for duplicates and
get approval before sending. The notebook has no delivery log.

## Propose a repeat observation and a claim

Use fresh slugs for new entries. Keyed inserts can overwrite existing records
on the pinned release. Check the branch diff for unexpected replacements.
The source is a locator in an external archive. Include the revision and row
when available. A new interpretation gets its own claim.

Before importing, read observations for the experiment. Reuse existing
IDs. For new imports without assigned IDs, encode the compact UTF-8 JSON
array `["Observation",experiment,artifact,locator]` as the slug. The
artifact must identify one immutable revision. Include a field or result
slot in the locator when a row contains multiple findings. Stop for review
if the source cannot distinguish them. Keep spelling and punctuation.

Use [proposal.py](client/proposal.py) from this directory. Its write command
reads the branch head and passes that commit as a precondition to the
stored mutation. For findings, claims, files, archive identities, versions,
mappings and study groups, an omitted property keeps the known value.
Explicit null or a conflicting value cannot clear it. A conflict needs a
source check and usually a fresh ID. Inspect any uncertain receipt before
retrying. Other stored writes still rely on the branch check below.

```sh
omnigraph branch create review-scale --target local-agent --graph lab
lab_propose() { python3 client/proposal.py --target local-agent --graph lab --branch review-scale write "$1" --params "$2"; }
lab_propose record_experiment '{"slug":"repeat-scale","question":"Does the reading repeat?"}'
lab_propose record_artifact '{"slug":"repeat-file","uri":"archive/repeat/v1/repeat.csv"}'
lab_propose record_observation '{"slug":"repeat-b","experiment":"repeat-scale","finding":"125 pixels","artifact":"repeat-file","locator":"row=2"}'
lab_propose record_claim '{"slug":"repeat","statement":"Camera B agrees across runs.","observation":"cam-b"}'
lab_propose cite_observation '{"claim":"repeat","observation":"repeat-b"}'
omnigraph query evidence --target local-agent --graph lab --branch review-scale --params '{"claim":"repeat"}'
```

Expect cam-b and repeat-b. Keep the receipts. Inspect the branch before
retrying any write with an unknown outcome. Stop for human review.

## Enrich an existing graph from JSONL

For a bounded set of keyed records, give the import a new branch name.
The command forks the main commit it inspected and prints a load receipt.

```sh
python3 client/proposal.py --target local-agent --graph lab --branch archive-update import incoming.jsonl
python3 client/proposal.py --target local-writer --graph lab --branch archive-update check
```

Keep one row per key. Include required links on new records. For existing
slugged nodes and the GroupOf and TargetsRecord links, omitted fields keep
their current values. Supply a new ID for a correction. A replay of the seed,
a review event or another unkeyed link can fail. Skip exact matches and
never use overwrite to resolve an identity conflict. This is an additive
import. Review intentional replacements separately.

Keep the new branch exclusive while loading. Load has no commit precondition.
The client checks the receipt's parent after the load. A failed import may
leave a branch. Inspect its history before doing anything further. The client
reads the affected types into memory. Split large imports at dependency
boundaries and review each batch before starting the next from main.

## Connect questions, hypotheses and evidence

Keep the question on Experiment. A Hypothesis is a proposed answer that can
exist before a study starts. Use test_hypothesis once for each experiment
and hypothesis pair. A question can test several explanations, and the same
explanation can be tested again. Use a new slug for different wording.
A test link records intent. It does not establish that the study finished.

Here is a proposal using the seed's scale question and different-scales
claim. Run from the cookbook folder on review-scale before merging.

```sh
lab_proposal() { omnigraph query "$1" --target local-agent --graph lab --branch review-scale --params "$2"; }
lab_propose record_hypothesis '{"slug":"equal","statement":"Both cameras use the same image scale."}'
lab_propose test_hypothesis '{"experiment":"scale","hypothesis":"equal"}'
lab_proposal hypothesis_tests '{"hypothesis":"equal"}'
lab_proposal experiment_results '{"experiment":"scale"}'
lab_proposal evidence '{"claim":"different-scales"}'
```

For a new claim, record_claim takes an optional outcome of positive, negative
or inconclusive. Define the effect in the statement and use the classification
reported by the source. If unreported, omit outcome. A negative result can
support an explanation. It does not by itself prove absence of an effect.
A revised claim takes its own outcome and citations. experiment_results
returns each claim once per queried experiment even with multiple citations.

Record only judgments and decisions that actually occurred. The following
fictional review accepts the reported claim but challenges the hypothesis.
The earlier export has a correction, so the reviewer asks to check it.

```sh
lab_propose record_review '{"slug":"scale-reading","claim":"different-scales","person":"lee","verdict":"accept","reason":"The original rows differ, contrary to the equal-scale prediction.","occurred":"2026-10-06T10:00:00Z"}'
lab_propose interpret_evidence '{"review":"scale-reading","hypothesis":"equal","stance":"contradicts"}'
lab_propose record_decision '{"slug":"recheck","review":"scale-reading","person":"lee","rationale":"Recheck the comparison against the corrected export.","occurred":"2026-10-07T10:00:00Z"}'
lab_proposal hypothesis_evidence '{"hypothesis":"equal"}'
lab_proposal hypothesis_decisions '{"hypothesis":"equal"}'
```

The verdict concerns the claim. The stance concerns its bearing on one
hypothesis and takes supports, contradicts or inconclusive. Use a fresh
review per interpretation and reviewer. Different judgments can coexist.
Evidence from another study can inform a hypothesis without making it a
planned test. Follow each returned claim through evidence and corrections.
Missing reviews mean no interpretation is recorded. Never derive a consensus
or rejection from the number of rows. Decisions retain the original review
and rationale even when a claim is revised.

## Read groups, units and comparisons

A StudyGroup names one value (level) of a grouping variable (factor) in one
experiment. A reading can belong to both camera A and visit 1. A declared
group can also be empty. Give the optional role (control, comparison or
observational) and unit_kind only when the design reports them.

Start with study_groups and reuse an existing group for the same factor and
level. Use stable source slugs when supplied. For imports without slugs, use
the compact JSON array of strings `["StudyGroup",experiment,factor,level]`
as the slug. Preserve spelling, case and leading zeros. Reject blank fields
including whitespace-only labels before writing.

In the fictional scale example, assume the design identifies camera A as
the control and records both cameras at visit 1. On review-scale use the
helpers above and the design's short IDs.

```sh
lab_proposal study_groups '{"experiment":"scale"}'
lab_propose record_group '{"slug":"scale-a","experiment":"scale","factor":"camera","level":"A","role":"control","unit_kind":"slide"}'
lab_propose record_group '{"slug":"scale-b","experiment":"scale","factor":"camera","level":"B","role":"comparison","unit_kind":"slide"}'
lab_propose record_group '{"slug":"visit-1","experiment":"scale","factor":"visit","level":"1"}'
lab_propose group_observation '{"observation":"cam-a","group":"scale-a"}'
lab_propose group_observation '{"observation":"cam-b","group":"scale-b"}'
lab_propose group_observation '{"observation":"cam-a","group":"visit-1"}'
lab_propose group_observation '{"observation":"cam-b","group":"visit-1"}'
lab_proposal group_observations '{"group":"visit-1"}'
```

A StudyUnit is the subject or object identified by a source. Use the
namespace that issued the ID. Reuse it across visits or groups when the
source tracks the same unit. Separate independent numbering systems even
when both contain subject 01. A unit ID alone establishes neither a physical
stock lot nor a reconciled biological identity. Leave the link absent for
unknown IDs and aggregate findings. Never create a shared unknown unit.

Suppose the export identifies the same slide in both rows. Look up its
namespace first and register the slide only if missing. Pass the returned
key unchanged. This example uses jq to quote it.

```sh
lab_proposal study_units '{"namespace":"optics/slides"}'
lab_propose register_unit '{"namespace":"optics/slides","source_id":"slide-1"}'
UNIT=$(omnigraph query study_units --target local-agent --graph lab --branch review-scale --params '{"namespace":"optics/slides"}' --json | jq -er '.rows[] | select(.source_id == "slide-1") | .unit')
lab_propose identify_unit "$(jq -nc --arg unit "$UNIT" '{observation:"cam-a",unit:$unit}')"
lab_propose identify_unit "$(jq -nc --arg unit "$UNIT" '{observation:"cam-b",unit:$unit}')"
lab_proposal unit_observations "$(jq -nc --arg unit "$UNIT" '{unit:$unit}')"
lab_proposal observed_units '{"experiment":"scale"}'
```

That gives four memberships, two identified readings and one known unit.
Count findings with observations. Join observed_units by observation ID
when needed, retaining unmatched readings. No count establishes independent
replication. On record_observation or correct_observation, supply
technical_repeat only for a reported technical repeat. A later session
alone does not qualify. Verify a replacement's groups and unit separately.

A comparison is a reported result with its own source and locator. Its
focal and reference sides belong to that result. A group can switch sides
in another comparison. Suppose a separate table reports B minus A for the
original export. Record its row once and link each side.

```sh
lab_propose record_artifact '{"slug":"comparison-table","uri":"archive/scale/v1/contrasts.csv"}'
lab_propose record_observation '{"slug":"b-vs-a","experiment":"scale","finding":"B minus A, 25 pixels","artifact":"comparison-table","locator":"row=2"}'
lab_propose record_contrast_term '{"observation":"b-vs-a","group":"scale-b","side":"focal"}'
lab_propose record_contrast_term '{"observation":"b-vs-a","group":"scale-a","side":"reference"}'
lab_proposal study_comparisons '{"experiment":"scale"}'
lab_proposal invalid_groups '{}'
lab_proposal incomplete_comparisons '{}'
lab_proposal misplaced_observations '{}'
```

Expect two terms and no rows from the last three checks. These are review
queries. Run them before merging and resolve every reported error. Inspect
the source for conflicts, including overlapping levels of an exclusive
factor and comparisons omitted entirely. The graph allows multiple groups
per side. Keep weights and calculations in the source. It does not infer
assignments without findings, unit hierarchies or visit order. See the
[design comparison](study-design.md) for the evidence and limits.

## Researcher review

After all edits, compare the sources, proposals and the current main records.
Use one linear proposal from main. Coordinate a pause on **both** branches
through the check and merge. If either can move, defer publication.

```sh
omnigraph branch diff review-scale --target local-writer --graph lab
python3 client/proposal.py --target local-writer --graph lab --branch review-scale check
```

The check reads the proposal commits in reverse to catch late edits even
within one branch. It rejects stock events, deletions, endpoint changes,
replacement of known values and changes to a reviewed claim's cited set or
outcome on either side. It checks file dependencies, corrections and revisions
for cycles, separately for each relation. It runs the four study and
registry checks on the proposal and a native merge dry run. It returns both
head IDs. Compare them with the commits you reviewed.

Only after a successful check and a human decision, with both heads still
fixed, run

```sh
omnigraph branch merge review-scale --into main --target local-writer --graph lab
```

The check is read-only. The sample roles and raw merge command do not make
check and publication atomic. Direct writes can bypass the client. Resolve
stale heads by reviewing again. The client checks additions to a trusted
baseline. It cannot establish whether a historical reviewer saw every cited
row. Use explicit attestations from the source when available.

## Trace a correction

Read on main before opening a proposal. These examples use the seed IDs.

```sh
lab_read() { omnigraph query "$1" --target local-reader --graph lab --params "$2"; }
lab_read source_impact '{"artifact":"export"}'
lab_read affected_documents '{"claim":"caption"}'
lab_read affected_decisions '{"observation":"cam-b"}'
lab_read reviews '{"claim":"caption"}'
lab_read entries '{"project":"optics"}'
lab_read bibliography '{"document":"figure"}'
lab_read project_experiments '{"project":"optics"}'
lab_read instrument_runs '{"instrument":"scope"}'
lab_read sample_runs '{"sample":"slides"}'
lab_read contributors '{"experiment":"scale"}'
```

Follow each citation separately. A claim can cite two rows of one export.
A report or decision appears only if explicitly linked. Use affected_decisions
to identify decisions to revisit through current citations. File a corrected
revision under a fresh artifact ID and URI. Keep the old findings and
citations available. Ask the author to judge which conclusions still hold.

## Trace files used by a notebook

Register each input and output revision with record_artifact. For an executed
notebook, link it to the source notebook and each data file actually used.
Keep the executed file as the observation source and put the cell and output
in its locator. A bibliography entry alone belongs in link_references_work.

For example, on review-scale after recording repeat-b, suppose repeat-file
was generated from a raw instrument export. Record only the immediate step.

```sh
lab_propose record_artifact '{"slug":"raw","uri":"archive/repeat/v1/raw.csv"}'
lab_propose record_derivation '{"output":"repeat-file","input":"raw"}'
omnigraph query artifact_inputs --target local-agent --graph lab --branch review-scale --params '{"artifact":"repeat-file"}'
omnigraph query derived_impact --target local-agent --graph lab --branch review-scale --params '{"artifact":"raw"}'
```

Expect repeat-b at row=2 and the claim repeat. Use source_impact separately
for findings on the input itself. derived_impact follows up to eight steps
and returns each output, finding and claim once even if paths converge.
These are candidates for review. A file dependency alone cannot establish
that a particular result changed.

For longer chains, follow artifact_outputs from each input and run
source_impact on each newly visited file. Track visited IDs to avoid repeated
work. Before merging, check that no output reaches itself. The edge key
prevents duplicate links but does not enforce acyclicity. Keep corrections
separate from derivations unless the old file actually contributed data.

## Record a completed computation

Use an Execution for one observed run, with its actual software and release.
Use Analysis for a report about sequence revisions. A file may appear in both,
but sharing a file does not prove which run a report describes. Do not invent
a sequence revision for a notebook. If you know only a file dependency, use
record_derivation without making up a run.

Resolve the run ID before writing. For imports, use the compact JSON tuple
["Execution", source namespace, source run ID] as the slug. A rerun gets a
new ID, even if the output bytes match. Neither time nor a file hash
identifies the run. Use the recorded start time in UTC at millisecond
precision and retain finer timestamps in the archived log or notebook.
A keyed insert can replace run metadata. Inspect artifact_executions and
consuming_executions before replay. Stop on conflicting metadata or missing
run identity. Additional links accumulate, so never reuse an ID for a rerun.

On review-scale, suppose the run log confirms the raw input and repeat-file
output from the previous example. Register exact file revisions first.

```sh
lab_propose record_execution '{"slug":"run-a","software":"Notebook runner","release":"1","occurred":"2026-10-05T11:00:00Z","input":"raw","role":"data","output":"repeat-file"}'
omnigraph query artifact_executions --target local-agent --graph lab --branch review-scale --params '{"artifact":"repeat-file"}'
omnigraph query execution_impact --target local-agent --graph lab --branch review-scale --params '{"artifact":"raw"}'
```

Use add_execution_input with execution, artifact and role for each additional
revision. The roles are code, data, environment and parameters. One file can
serve several roles. Use add_execution_output with execution and artifact for
each additional output. Before merging, compare execution_inputs and
execution_outputs to the run record. A missing input may mean incomplete
documentation. Failed attempts with no output are outside this model.

Use consuming_executions to find all runs using a file. execution_impact
returns one row per run, matching input role, cited finding and claim on an
output. It identifies candidates for review, including the repeat claim here.
Do not generate DerivedFrom links for every input and output pair. Record
only independently established file dependencies. An output shared by runs
does not establish which run the author cited.

## Register records on a proposal

Inspect parameter names with `omnigraph queries list --target local-agent
--graph lab`. Use the branch flags from the repeat example. The mutation
definitions in [mutations.gq](queries/mutations.gq) specify each input.

- Create the project, people and equipment with record_project,
  record_person and record_instrument. Attach a registered experiment with
  link_in_project, link_performed_by, link_used_instrument and link_used_sample.
- Register a file revision once with record_artifact. Use record_document,
  link_reports_claim and link_references_work for reports and references.
- After a person gives a verdict, record_review takes accept, revise or
  reject. Use record_decision for the subsequent rationale. Person IDs
  describe the reported participants. They confer no access or signature.
- Register a material and location with record_material and record_location.
  Use record_container for a unique barcode and record_sample for a lot
  in that container. Each lot has one counting unit.

## Record physical changes as a writer

Check the actual count first. Read the branch head and inspect the lot events.
Use the commit returned by inventory for the conditional write. The example
records a fictional loss on a fresh demo graph.

```sh
lab_read stock_history '{"sample":"slides"}'
omnigraph query inventory --target local-writer --graph lab --json
omnigraph mutate record_stock_event --target local-writer --graph lab --if-commit "$REVIEWED_COMMIT" --params '{"slug":"broken","sample":"slides","person":"lee","delta":-1,"reason":"Cracked slide","occurred":"2026-10-05T10:00:00Z"}'
lab_read inventory '{}'
```

Set REVIEWED_COMMIT to the inspected graph_commit_id before the mutation.
Expect three slides. Use a fresh event ID and integer changes in the lot unit.
For an uncertain result, look up the event in stock_history before retrying.
A stale commit requires a fresh review. Correct mistakes with a compensating
event. Never edit an old event or merge competing stock proposals.

Inventory omits lots without events. Its floating-point total can round large
counts. Sum integer deltas from stock_history for an exact count at one
commit. Negative balances are visible for reconciliation. The schema allows
negative totals and edits to existing events. Agents can change every type
on their branches. A reviewer must enforce these conventions.

## Transfer counted stock between lots

For a split, register the destination container and lot first. Confirm the
physical records, inspect both stock histories and check the writer's
inventory on main. For example, suppose the new lot is reserve and the
source is slides. Run from the cookbook directory.

```sh
lab_read transfer_destinations '{"sample":"slides"}'
lab_read stock_history '{"sample":"slides"}'
lab_read stock_history '{"sample":"reserve"}'
omnigraph query inventory --target local-writer --graph lab --json
```

Set REVIEWED_COMMIT to the graph_commit_id you inspected. Assign a stable
transfer ID for this movement. Use one ID per destination in a split.

```sh
python3 client/transfer.py --target local-writer --graph lab --if-commit "$REVIEWED_COMMIT" \
  --id move-1 --source slides --destination reserve --amount 2 --unit slides \
  --person lee --occurred 2026-10-06T10:00:00Z --reason "Set aside for review"
```

The writer checks a positive whole count, sufficient recorded stock,
distinct lots of the same material, exact unit strings and unused event
IDs. It sums both lots' integer event histories at the reviewed commit and
checks that the destination will fit in I64. It derives the signed changes
from one amount. The stored mutation record_transfer commits both movements
and their link together, conditional
on the reviewed commit. Keep its JSON receipt. Each destination is a
separate transaction and requires a fresh review.

After a timeout or other uncertain outcome, reconcile before any retry.

```sh
lab_read stock_events '{"ids":["move-1/debit","move-1/credit"]}'
lab_read stock_transfers '{}'
```

Expect a debit of two on slides and a credit of two on reserve. Check both
stock histories for the time and handler. Do not substitute a fresh ID to
bypass a duplicate warning. If the head has moved, review inventory again.

For existing, separately recorded events only, use link_transfer with
credit and debit IDs after checking the lot IDs, material, units, opposite
amounts and physical record. Pairing leaves balances unchanged. The graph
limits each credit to one debit and each debit to one credit. Direct
mutations can bypass the writer's compatibility and quantity checks.
The writer checks the current total, not historical balances at every
point in time. It performs no unit conversion.

## Attach a measurement to a lot

On a proposal, record the observation and its source first. Use one observation
ID per scalar reading, even for equal replicates. For example, after recording
repeat-b on review-scale, if the source identifies the slides lot, run

```sh
lab_propose record_measurement '{"observation":"repeat-b","sample":"slides","quantity":"image width","value":125,"unit":"px"}'
omnigraph query sample_measurements --target local-agent --graph lab --branch review-scale --params '{"sample":"slides"}'
```

Copy the printed reading, including trailing zeros, into the finding.
The numeric field is a floating-point projection. Preserve the reported unit
independently of the stock unit. Use the same quantity name for comparable
readings and separate names for different quantities, even in the same unit.

- For a bound such as <5 mm, store 5 with comparator lt. The other options
  are le, gt and ge. Omit comparator for a point reading. Keep unquantified
  results as findings without a numeric measurement.
- Supply standard_uncertainty only for a reported standard uncertainty
  in the same unit. Omission means unknown. A recorded zero is distinct.
  Keep other error descriptions and confidence intervals in the finding.

An experiment may use multiple lots. Never infer the measured lot just from
participation. For a correction, attach the revised value to the replacement
observation and inspect corrections before interpreting historical readings.

## Compare readings in a common unit

For example, if a lot called reserve has width readings, run from this folder

```sh
omnigraph query sample_measurements --target local-reader --graph lab --params '{"sample":"reserve"}' --json |
  python3 client/measurement_view.py --quantity width --unit mm
```

The view selects the exact quantity name and keeps the graph commit, source
fields and one row per observation, including older readings. It adds a
converted value and, if known, converted standard uncertainty as decimal
strings. Comparators still apply. For example, <1500 um becomes <1.5 mm.
Use the finding for significant digits. Conversion cannot recover precision
lost in the numeric projection.

See SCALES in [measurement_view.py](client/measurement_view.py) for the
supported case-sensitive units. The view accepts both micro symbols and
ASCII u. It refuses the whole selected set on an unknown or incompatible
unit or negative uncertainty. Pixels require a separate calibration to
relate them to length. The graph enforces the comparator vocabulary.
The view checks unit compatibility and uncertainty sign at read time.
Neither verifies that a free-text quantity name matches a physical dimension.

## Reconcile archive records

Use the lab_read helper above. The seed contains fictional records and
locators only. Preserve the archive's namespace, accession spelling and
sequence version. An entry metadata update may leave its sequence unchanged.

```sh
lab_read record_by_accession '{"provider":"Demo","accession":"A1"}'
lab_read record_editions '{"record":"atlas"}'
lab_read edition_entities '{"edition":"atlas-e8"}'
lab_read entity_records '{"entity":"atlas-protein"}'
lab_read record_mappings '{"edition":"atlas-e8"}'
lab_read referring_editions '{"record":"transcript"}'
lab_read resolved_mappings '{"edition":"atlas-e8"}'
lab_read mapping_isoforms '{"mapping":"tx-link"}'
lab_read edition_sequences '{"edition":"atlas-e8"}'
lab_read sequence_revisions '{"record":"atlas"}'
lab_read invalid_sequence_versions '{}'
lab_read sequence_references '{"revision":"atlas-1"}'
lab_read sequence_features '{"revision":"atlas-1"}'
lab_read evidence '{"claim":"missing-label"}'
lab_read sequence_experiments '{"revision":"atlas-1"}'
lab_read sequence_analysis_history '{"revision":"atlas-1"}'
lab_read sequence_provenance '{"artifact":"audit-file"}'
lab_read source_impact '{"artifact":"audit-file"}'
```

On an agent branch use the [registry mutations](queries/registry.gq).

1. Resolve the provider and accession with record_by_accession. Reuse its
   slug or call register_biological_record once. A cited accession can be a
   stub. Never equate records on the strength of a shared name or number.
2. Register the immutable export with record_artifact. Use record_edition
   for its metadata version and source locator. Supply the issuer's version
   as text. For an unversioned feed use an explicit capture identifier.
   Use add_edition_source for a second copy. Check labels and links agree
   before treating copies as the same edition.
3. Use record_sequence_revision for the archive's positive integer sequence
   version. Omit symbols if the source gives no length. Use add_revision_source
   for another location. Both history reads return one row per location.
   Connect each edition to the revisions it names with describe_revision.
   No ordering of metadata labels implies the latest sequence.
4. Use record_mapping for a link the edition actually reports. The source
   points to the target. A primary entry lists an `alternate`, a successor
   `replaces` a predecessor, a child names its `parent`, and a `reference`
   cites a record. Preserve multiple successors and conflicting parent
   assignments in their respective editions. Only supply a target version
   if reported. Compare record_mappings to resolved_mappings to find links
   with no matching local edition. Use link_isoform only for explicit IDs.
5. A researcher reconciles editions with register_entity and identify_entity.
   Several editions may describe one entity and several entities may share
   a sequence. A mapping never implies identity. Verify entity kinds,
   historical changes and any disputed assignments before merging.
6. Use link_material_revision only when the source establishes the link.
   A revision can have no physical counterpart.
7. For an existing report use record_analysis with the first input and
   output, then add_analysis_input and add_analysis_output on that branch.
   Verify the entire set before merging. A report lists dependencies at
   analysis level. It does not imply each input affected each observation.
8. Use record_annotation with a cited claim and the archive's feature
   locator. Check its evidence and use record_review for the judgment.
   For an output correction, follow source_impact to claims and use
   affected_decisions on each returned observation. Check affected_documents
   per claim. Check direct annotations separately via sequence_features.
9. Run invalid_sequence_versions before merging. Reject edits that
   rewrite an old version. Version uniqueness is enforced within an accession.
   A second version or slot on the same local ID violates the single-link
   constraint. A provider or accession change under one record slug must
   also pass through the proposal client, which refuses reassignment.
   No sequence computation or archive sync runs here.

### Identity and replay

Resolve keys before creating nodes. Reuse the seed's short slugs when they
exist. For new imports, derive slugs from the following tuples using compact
UTF-8 JSON arrays with a type tag first. Preserve case and punctuation.

| Type tag | Remaining tuple elements |
|---|---|
| BiologicalRecord | provider, accession |
| RecordEdition | record slug, source version string |
| SequenceRevision | record slug, sequence version integer |
| RecordMapping | edition slug, source slot |

Prefer an immutable link ID for the slot. Otherwise use the source's stable
coordinate, such as a chain within a structure, or the relationship and
target accession when unique in that edition. A row number in a reordered
export and an optional isoform are unstable keys. If the source supplies no
way to distinguish two links, stop for review. Never synthesize an isoform
to fill a gap. Adding a qualifier is a separate write.

Use the [JSONL proposal](#enrich-an-existing-graph-from-jsonl) for bounded
batches. Load records, entities and files first, then revisions, editions
and mappings. Write each node with its
required outgoing edges. Keep each source locator. Compare full key sets,
both version histories and links against the export. Inspect the diff for
lost qualifiers, rewritten labels, incorrect roles and circular replacements.
Each batch publishes separately. Inspect the receipt after a refusal.

### Earlier draft graphs

Keep the old graph. From the PR schema at `821468a`, six changed edge
keys require a fresh graph. Export a consistent snapshot. In a copy of its
JSONL omit the top-level edge `id` only on RecordedIn, FromArtifact,
Corrects, EditionOf, RevisionOf and ReportedIn. Preserve endpoints,
properties, every other ID and the original export. Check any external
references to regenerated IDs. Load the copy into an empty graph in bounded
batches with required outgoing links in the same batch as their nodes. Compare
the full sets of records and links, ignoring only those regenerated edge
IDs. Check findings, citations and corrections before switching readers.
An export is one snapshot. It does not transfer branch or commit history.

An older draft used Sequence plus a separate BiologicalRecord URI. It also
needs a fresh graph. Reconcile provider/accession pairs with the source
archive. Move alphabet and topology to each known sequence revision.
Recover the metadata editions and their locators before attaching the old
record links. Leave ambiguous identities unresolved. Verify both histories,
citations and analysis provenance on the new graph before switching readers.
Never point a live cluster apply at the draft as an in-place upgrade.

The single-membership study prototype also needs a fresh graph. Recover
the grouping variables and ID scopes from the original sources. Replay
confirmed links and repeat labels, preserving observations with missing
IDs. A combined group label is insufficient to infer the original factors.

## Explore a snapshot

From the cookbook directory, export a new file and open it in a browser.

```sh
python3 client/explore.py --target local-reader --graph lab /tmp/evidence.html
```

Add `--branch review-scale` for a draft. For an unserved local graph omit
`--graph` and pass its directory as the target. The first read pins the
commit. The HTML embeds every finding, citation, report link, judgment,
decision and correction visible in that snapshot. Names appear with person
IDs so contributors with identical names remain distinct. It includes source
unit IDs, repeat labels, memberships and comparison sides. Search by ID,
factor or level. Filter for reported comparisons or findings without a unit
ID. The latter includes aggregates. Keep the file private. It contains no
live connection. Export a new file to see later changes.

When an archive corrects a source, register its new revision using
record_artifact. On a branch, use correct_observation with a fresh slug,
the previous observation ID, experiment, new finding, artifact, locator
and reason. Read corrections, then affected_claims for the original. Follow
each predecessor separately. Never transfer a citation automatically.
Verify that the replacement concerns the same measurement and experiment.
Check for reused IDs and cycles in the diff before merging. Each observation
may replace one observation and have one direct successor. The schema does
not enforce acyclicity or matching experiment IDs.

## Revisit an interpretation

Use revise_claim on a branch with a fresh slug, the previous claim ID,
statement, observation ID and reason. Even when only the cited set changes,
copy the original statement to a fresh ID and supply the complete intended
evidence with cite_observation before review. Check the outcome explicitly.
Run claim_revisions on the previous ID and compare evidence and reviews
for both IDs. Each proposal has one predecessor. Several proposals
can coexist. Check the diff for reused IDs and cycles. A reviewer records a
fresh judgment on the wording they accept. Reports and decisions remain
attached to their original records. The explorer links both directions.

## Inspect a publication archive

For a saved [Genome Gazing](https://conjectures.claude.com/genome-gazing)
capture, put the catalogue in index.html and each linked page in pages/ID.html
under one directory. Set CAPTURED to the capture time with its UTC offset.
From this cookbook directory, write to a fresh file and check the exit status
before loading. The converter makes no network requests.

```sh
python3 sources/conjectures.py "$ARCHIVE" --captured "$CAPTURED" > batch.jsonl
head -1 batch.jsonl
```

The first row gives the Project slug. Load the batch once on an empty scratch
graph or append a fresh capture on a review branch. Keep source files and the
batch outside version control. Use publications with project, then
publication_references with publication. Use title_counts with project and
citing_publications with project and title to inspect repeated citations.
The count uses distinct publication URLs. The lookup returns every position.

Each capture has its own project. Compare by URL across captures. The first
outcome paragraph is a publisher label. Absence means unknown. Evidence and
limitation counts describe page structure. Only curly-quoted reference titles
are extracted. Check the numbered original for missing or ambiguous titles.
Shared text does not establish work identity. This import creates no lab
observations, claims or reviews and cannot recover unpublished drafts.
