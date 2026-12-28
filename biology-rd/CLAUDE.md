# Working in Biology R&D

## Open the local sample

Start in `biology-rd` with the
[released CLI](../docs/local-setup.md#before-you-start). This exercise
creates a temporary graph and uses query files from this checkout.
It has no server roles.

Use the [draft from the README](README.md#review-a-draft-with-an-agent).
For each image pair, identify the source, the reported lengths and any
reviews. Check whether the same conclusion holds for both experiments.

```sh
sample=$(mktemp -d)
(
  set -e
  export OMNIGRAPH_HOME="$sample/operator"
  graph="$sample/bio.omni"
  omnigraph init --schema schema.pg "$graph"
  omnigraph load --target "$graph" --data seed.jsonl --mode append --json > "$sample/load.json" || {
    cat "$sample/load.json" >&2
    exit 1
  }
  printf 'Sample graph at %s\n' "$graph"
)
```

In the same terminal, follow a corrected finding to the reports, reviews
and decisions. Then compare the readings with the notebook text. These
commands leave the graph untouched.

```sh
(
  set -e
  export OMNIGRAPH_HOME="$sample/operator"
  graph="$sample/bio.omni"
  printf '\n%s\n' 'Which experiments tested the hypothesis?'
  omnigraph query hypothesis_tests --target "$graph" --query queries/hypotheses.gq --params '{"hypothesis":"equal"}' --json
  printf '\n%s\n' 'Which current results from these tests has no claim cited?'
  omnigraph query uncited_findings --target "$graph" --query queries/hypotheses.gq --params '{"hypothesis":"equal"}' --json
  printf '\n%s\n' 'What did calibration record and when?'
  omnigraph query measurements --target "$graph" --query queries/experiments.gq --params '{"experiment":"scale"}' --json
  printf '\n%s\n' 'Which claims cite an earlier value?'
  omnigraph query citations_with_corrections --target "$graph" --query queries/evidence.gq --params '{"experiment":"scale"}' --json
  printf '\n%s\n' 'Which projects reported the reading?'
  omnigraph query reported_claims --target "$graph" --query queries/notebook.gq --params '{"observation":"cam-b"}' --json
  printf '\n%s\n' 'What did the reviewers conclude?'
  omnigraph query reviews --target "$graph" --query queries/reviews.gq --params '{"claim":"different-scales"}' --json
  printf '\n%s\n' 'Which decisions followed?'
  omnigraph query affected_decisions --target "$graph" --query queries/reviews.gq --params '{"observation":"cam-b"}' --json
  printf '\n%s\n' 'What did the atlas team record?'
  omnigraph query measurements --target "$graph" --query queries/experiments.gq --params '{"experiment":"atlas-image"}' --json
  printf '\n%s\n' 'What did the notebook say?'
  omnigraph query experiment_entries --target "$graph" --query queries/notebook.gq --params '{"experiment":"atlas-image"}' --json
  printf '\n%s\n' 'Which version amended the entry?'
  omnigraph query document_revisions --target "$graph" --query queries/notebook.gq --params '{"document":"field-log-v1"}' --json
  printf '\n%s\n' 'Which claims cite the atlas findings?'
  omnigraph query experiment_results --target "$graph" --query queries/evidence.gq --params '{"experiment":"atlas-image"}' --json
)
```

Compare the atlas measurements with the last answer. An empty result
means the graph has no recorded citation from a claim to a finding in
that experiment. Check the reports themselves for missing links. The
uncited findings include the image width. It describes the image, while
the two reference lengths are the quantities the draft compares.

In the [CSV files](archive/calibration/) count the header as row 1.
Check your conclusions against the [expected answers](seed.md).

## Work with a team

For [a report revision](#propose-a-report-revision) or any of the remaining
examples, follow [local setup](../docs/local-setup.md) for graph `bio`.
Run `omnigraph skill show` and inspect the live schema before writing.
The reader can see the entire graph. Writers and admins can write main
and merge. Only admins deploy. The agent can change any unprotected
branch, so coordinate branch names and check authors before merging.

For your own project, start with one sentence in a report that someone
else will need to check. Get the experiment ID, an immutable file version
and a locator for each result. Confirm which sample IDs the source names.
After recording the findings and the claim, give another reader its ID.
Ask them to recover the sentence and each source without using your chat.

## Start with the smallest useful record

An Experiment asks the question. An Artifact identifies a source revision.
An Observation locates a finding in that source and experiment. A Claim
interprets one or more observations. Corrects and Revises link successors.
Add Person, Review and Decision when someone has judged a claim or acted
on a judgment. A reviewed version owns its wording, outcome, citations
and annotation targets. Changing even one target, category or locator
calls for a fresh claim revision with its own review.

The [Research cookbook](../research/) owns the shared types and stored
queries for experiments, findings, hypotheses and reviews. They are already
in this bundle. Use graph `bio` for both research and lab records.

Use study units and groups for reported breakdowns, hypotheses for proposed
answers, file dependencies and executions for provenance, the registry for
archive identities, and stock for physical lots. The
[module checks](../scripts/check-cookbooks.py) derive smaller schemas and
lint their queries from this bundle. The [publication catalogue](../examples/publication-catalogue/)
is a separate example. Its bibliographic records stay outside the default graph.

## Inspect the evidence

On a fresh graph, use the example reader for the
[study review](README.md#agents-and-workflows). Start from the question
and the findings before you read the reports.

If others are editing the graph, run the first query with `--json`.
Use its `graph_commit_id` with `--snapshot` on subsequent reads to check
the same version throughout. Use person IDs to distinguish reviewers
who share a name.

```sh
omnigraph schema show --target local-reader --graph bio
omnigraph query experiments --target local-reader --graph bio
omnigraph query hypotheses --target local-reader --graph bio
omnigraph query hypothesis_tests --target local-reader --graph bio --params '{"hypothesis":"equal"}'
omnigraph query project_experiments --target local-reader --graph bio --params '{"project":"optics"}'
omnigraph query artifact_by_uri --target local-reader --graph bio --params '{"uri":"archive/calibration/v2/calibration.csv"}'
omnigraph query observations --target local-reader --graph bio --params '{"experiment":"scale"}'
omnigraph query measurements --target local-reader --graph bio --params '{"experiment":"scale"}'
omnigraph query uncorrected_observations --target local-reader --graph bio --params '{"experiment":"scale"}'
omnigraph query citations_with_corrections --target local-reader --graph bio --params '{"experiment":"scale"}'
omnigraph query experiment_entries --target local-reader --graph bio --params '{"experiment":"atlas-image"}'
omnigraph query measurements --target local-reader --graph bio --params '{"experiment":"atlas-image"}'
omnigraph query document_revisions --target local-reader --graph bio --params '{"document":"field-log-v1"}'
omnigraph query corrections --target local-reader --graph bio
```

A result can be corrected more than once. citations_with_corrections
returns each cited finding and its direct successor. Follow corrections
to the end of a chain. uncorrected_observations selects findings with
no recorded successor. A missing successor tells you nothing about
scientific acceptance.

Keep the original and replacement IDs. The uncited list excludes findings
replaced by a correction or cited by any claim, including a claim in
another project. Compare the full set of observations with the citations
on each claim when checking a specific report.

```sh
omnigraph query uncited_findings --target local-reader --graph bio --params '{"hypothesis":"equal"}'
omnigraph query experiment_results --target local-reader --graph bio --params '{"experiment":"scale"}'
omnigraph query evidence --target local-reader --graph bio --params '{"claim":"different-scales"}'
omnigraph query evidence --target local-reader --graph bio --params '{"claim":"caption"}'
omnigraph query hypothesis_evidence --target local-reader --graph bio --params '{"hypothesis":"equal"}'
omnigraph query hypothesis_decisions --target local-reader --graph bio --params '{"hypothesis":"equal"}'
omnigraph query affected_claims --target local-reader --graph bio --params '{"observation":"cam-b"}'
omnigraph query reported_claims --target local-reader --graph bio --params '{"observation":"cam-b"}'
omnigraph query reported_claims --target local-reader --graph bio --params '{"observation":"cam-b-v2"}'
omnigraph query affected_decisions --target local-reader --graph bio --params '{"observation":"cam-b"}'
```

Compare the source and locator for cam-b and cam-b-v2. Both are at row 3,
in different revisions of the export. Neither report cites the corrected
reading. Only one review explicitly interprets the hypothesis, while two
decisions follow reviews of claims citing the original reading.
[Inspect the reports](#trace-a-correction) before recommending changes.
Check the external tool for prior messages and get approval before
sending. The graph has no delivery log.

For a real study, reconcile the questions with the study list the
scientist supplies. Report missing experiments and inaccessible sources
separately. An independent reader should form a view from the same source
versions before looking at another agent's proposal. Give each writer
its own branch. Refer to the [review procedure](#researcher-review)
before merging.

## Propose a report revision

On a fresh served sample, work from the cookbook directory. The corrected
CSV is already in the sample. Reconcile the incoming row against the
[corrected export](archive/calibration/v2/calibration.csv) and reuse the
ID returned by artifact_by_uri. This is a worked mapping for that CSV.
Use its camera, reference length and included margin to check the row
and the reason before replaying it.

```sh
omnigraph branch create report-update --target local-agent --graph bio
python3 client/proposal.py --target local-agent --graph bio --branch report-update write record_artifact --params '{"uri":"archive/calibration/v2/calibration.csv"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write correct_observation --params '{"experiment":"scale","previous":"cam-b","artifact":"revised","locator":"row=3","finding":"The corrected line spans 120 pixels on camera B.","reason":"The first export included a five-pixel margin."}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write record_measurement --params '{"observation":"cam-b-v2","quantity":"reference length","value":120,"unit":"px"}'
```

Those writes should leave the branch diff empty. File a version of the
atlas release notes that names the two image pairs separately. Retain the
existing label warning. Keep both verdicts on the claim those reviewers assessed.

```sh
python3 client/proposal.py --target local-agent --graph bio --branch report-update write revise_claim --params '{"slug":"scale-v2","previous":"different-scales","statement":"The reference lengths differ by 20 pixels in the calibration pair and match in the atlas pair.","observation":"cam-a","reason":"Use the corrected export and limit the conclusion to the images compared."}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write cite_observation --params '{"claim":"scale-v2","observation":"cam-b-v2"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write cite_observation --params '{"claim":"scale-v2","observation":"atlas-a"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write cite_observation --params '{"claim":"scale-v2","observation":"atlas-b"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write record_document --params '{"slug":"atlas-notes-v2","uri":"notebook/atlas/release/v2","project":"protein-atlas","author":"lee","title":"Atlas release notes","body":"Use separate scales for the calibration pair. The atlas pair has matching scales. Check the missing catalogue label.","authored_at":"2026-10-08T09:00:00Z"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write link_amendment --params '{"slug":"atlas-notes-v2","previous":"atlas-notes","reason":"Distinguish the calibration pair from the atlas pair."}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write link_document_experiment --params '{"document":"atlas-notes-v2","experiment":"scale"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write link_document_experiment --params '{"document":"atlas-notes-v2","experiment":"atlas-image"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write link_document_experiment --params '{"document":"atlas-notes-v2","experiment":"catalog-check"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write link_reports_claim --params '{"document":"atlas-notes-v2","claim":"scale-v2"}'
python3 client/proposal.py --target local-agent --graph bio --branch report-update write link_reports_claim --params '{"document":"atlas-notes-v2","claim":"missing-label"}'
```

Give a fresh reader the branch and the original report ID. They can
discover the revised report, then use its reported claims and evidence
to check the four findings. The new claim should have no review yet.

```sh
omnigraph query document_revisions --target local-reader --graph bio --branch report-update --params '{"document":"atlas-notes"}'
omnigraph query reported_claims --target local-reader --graph bio --branch report-update
omnigraph query experiment_results --target local-reader --graph bio --branch report-update --params '{"experiment":"atlas-image"}'
omnigraph query evidence --target local-reader --graph bio --branch report-update --params '{"claim":"scale-v2"}'
omnigraph query reviews --target local-reader --graph bio --branch report-update --params '{"claim":"scale-v2"}'
omnigraph query reviews --target local-reader --graph bio --branch report-update --params '{"claim":"different-scales"}'
omnigraph branch diff report-update --target local-writer --graph bio
python3 client/proposal.py --target local-writer --graph bio --branch report-update check
```

Stop for [researcher review](#researcher-review) on report-update.
The remaining examples use a separate branch called review-scale.

## Propose a repeat observation and a claim

Use fresh slugs for new entries. Keyed inserts can overwrite existing records
on the pinned release. Check the branch diff for unexpected replacements.
The source is a locator in an external archive. Include the revision and row
when available. A new interpretation gets its own claim.

For an immutable source revision, resolve its exact URI with artifact_by_uri.
When you omit the slug in the proposal client, record_artifact and
record_document reuse the existing ID or use the exact URI as the new ID.
A mutable URL cannot identify a version. Do not include access tokens.
Use a stable archive locator with a revision instead.

For record_observation and correct_observation, the same client can resolve
an omitted slug from the experiment, artifact ID and locator. It reuses a
single match. Otherwise a new finding uses the compact UTF-8 JSON array
`["Observation",experiment,artifact,locator]`. Stop on multiple matches.
Include a field or result slot when a row has multiple findings. Use these
same IDs explicitly in JSONL or raw mutations. A shared claim revision
needs an agreed ID. Assign different IDs to competing interpretations.

Use [proposal.py](client/proposal.py) from this directory. Its write command
reads the branch head and passes that commit as a precondition to the
stored mutation. For findings,
readings, claims, sources, entries, reviews, decisions, archive identities,
versions, mappings and study groups, omissions keep known values.
Explicit null or a conflicting value cannot clear it. A conflict needs a
source check and usually a fresh ID. Inspect any uncertain receipt before
retrying. Other stored writes still rely on the branch check below.

```sh
omnigraph branch create review-scale --target local-agent --graph bio
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_experiment --params '{"slug":"repeat-scale","question":"Does the reading repeat?"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_artifact --params '{"slug":"repeat-file","uri":"archive/repeat/v1/repeat.csv"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_observation --params '{"slug":"repeat-b","experiment":"repeat-scale","finding":"125 pixels","artifact":"repeat-file","locator":"row=2"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_claim --params '{"slug":"repeat","statement":"Camera B agrees across runs.","observation":"cam-b"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write cite_observation --params '{"claim":"repeat","observation":"repeat-b"}'
omnigraph query evidence --target local-agent --graph bio --branch review-scale --params '{"claim":"repeat"}'
```

Expect cam-b and repeat-b. Keep the receipts. Inspect the branch before
retrying any write with an unknown outcome. Stop for human review.

## Enrich an existing graph from JSONL

For a bounded set of keyed records, give the import a new branch name.
The command forks the main commit it inspected and prints a load receipt.

```sh
python3 client/proposal.py --target local-agent --graph bio --branch archive-update import incoming.jsonl
python3 client/proposal.py --target local-writer --graph bio --branch archive-update check
```

Keep one row per key. Include required links on new records. For existing
slugged nodes and the GroupOf, TargetsRecord, Corrects, Amends and Revises
links, omissions keep known values. Supply a new ID for a correction.
A replay of an unkeyed stock link can fail. Skip exact matches and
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

The seed links the scale question to equal. On review-scale, register a
separate hypothesis about the repeat reading. Inspect the original test
and the claim it informed alongside the proposal.

```sh
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_hypothesis --params '{"slug":"repeatable","statement":"The camera B reading repeats across exports."}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write test_hypothesis --params '{"experiment":"repeat-scale","hypothesis":"repeatable"}'
omnigraph query hypotheses --target local-agent --graph bio --branch review-scale
omnigraph query hypothesis_tests --target local-agent --graph bio --branch review-scale --params '{"hypothesis":"repeatable"}'
omnigraph query hypothesis_tests --target local-agent --graph bio --branch review-scale --params '{"hypothesis":"equal"}'
omnigraph query experiment_results --target local-agent --graph bio --branch review-scale --params '{"experiment":"scale"}'
omnigraph query evidence --target local-agent --graph bio --branch review-scale --params '{"claim":"different-scales"}'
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
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_review --params '{"slug":"scale-reading","claim":"different-scales","person":"lee","verdict":"accept","reason":"The original rows differ, contrary to the equal-scale prediction.","occurred":"2026-10-06T10:00:00Z"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_review_check --params '{"review":"scale-reading","artifact":"standard","item":"Reference length","result":"pass","reason":"Both rows refer to the same line."}'
omnigraph query review_checks --target local-agent --graph bio --branch review-scale --params '{"review":"scale-reading"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write interpret_evidence --params '{"review":"scale-reading","hypothesis":"equal","stance":"contradicts"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_decision --params '{"slug":"recheck","review":"scale-reading","person":"lee","rationale":"Recheck the comparison against the corrected export.","occurred":"2026-10-07T10:00:00Z"}'
omnigraph query hypothesis_evidence --target local-agent --graph bio --branch review-scale --params '{"hypothesis":"equal"}'
omnigraph query hypothesis_decisions --target local-agent --graph bio --branch review-scale --params '{"hypothesis":"equal"}'
```

The verdict concerns the claim. The stance concerns its bearing on one
hypothesis and takes supports, contradicts or inconclusive. Use a fresh
review per interpretation and reviewer. Different judgments can coexist.
Evidence from another study can inform a hypothesis without making it a
planned test. Follow each returned claim through evidence and corrections.
Missing reviews mean no interpretation is recorded. Never derive a consensus
or rejection from the number of rows. Decisions retain the original review
and rationale even when a claim is revised.

Record a checklist answer only when the reviewer supplied it. Identify the
item by its stable key in the referenced checklist revision. Use pass or
fail for an assessed item, unverifiable for missing evidence and skipped
for a check deliberately left out. Without a row the answer is unknown.
Each review can answer an item once per artifact. Copy the short source
reason exactly. It is part of the edge ID and can appear in error output.
Keep private notes in the source. Exact replays converge. A different
result or reason for the same item conflicts, even across branches.
After an uncertain write read review_checks before retrying. A changed
judgment gets a new review. The graph does not run the checks.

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
the control and records both cameras at visit 1. Use the design's short IDs
on the review-scale branch.

```sh
omnigraph query study_groups --target local-agent --graph bio --branch review-scale --params '{"experiment":"scale"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_group --params '{"slug":"scale-a","experiment":"scale","factor":"camera","level":"A","role":"control","unit_kind":"slide"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_group --params '{"slug":"scale-b","experiment":"scale","factor":"camera","level":"B","role":"comparison","unit_kind":"slide"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_group --params '{"slug":"visit-1","experiment":"scale","factor":"visit","level":"1"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write group_observation --params '{"observation":"cam-a","group":"scale-a"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write group_observation --params '{"observation":"cam-b","group":"scale-b"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write group_observation --params '{"observation":"cam-a","group":"visit-1"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write group_observation --params '{"observation":"cam-b","group":"visit-1"}'
omnigraph query group_observations --target local-agent --graph bio --branch review-scale --params '{"group":"visit-1"}'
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
omnigraph query study_units --target local-agent --graph bio --branch review-scale --params '{"namespace":"optics/slides"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write register_unit --params '{"namespace":"optics/slides","source_id":"slide-1"}'
UNIT=$(omnigraph query study_units --target local-agent --graph bio --branch review-scale --params '{"namespace":"optics/slides"}' --json | jq -er '.rows[] | select(.source_id == "slide-1") | .unit')
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write identify_unit --params "$(jq -nc --arg unit "$UNIT" '{observation:"cam-a",unit:$unit}')"
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write identify_unit --params "$(jq -nc --arg unit "$UNIT" '{observation:"cam-b",unit:$unit}')"
omnigraph query unit_observations --target local-agent --graph bio --branch review-scale --params "$(jq -nc --arg unit "$UNIT" '{unit:$unit}')"
omnigraph query observed_units --target local-agent --graph bio --branch review-scale --params '{"experiment":"scale"}'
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
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_artifact --params '{"slug":"comparison-table","uri":"archive/scale/v1/contrasts.csv"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_observation --params '{"slug":"b-vs-a","experiment":"scale","finding":"B minus A, 25 pixels","artifact":"comparison-table","locator":"row=2"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_contrast_term --params '{"observation":"b-vs-a","group":"scale-b","side":"focal"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_contrast_term --params '{"observation":"b-vs-a","group":"scale-a","side":"reference"}'
omnigraph query study_comparisons --target local-agent --graph bio --branch review-scale --params '{"experiment":"scale"}'
omnigraph query invalid_groups --target local-agent --graph bio --branch review-scale
omnigraph query incomplete_comparisons --target local-agent --graph bio --branch review-scale
omnigraph query misplaced_observations --target local-agent --graph bio --branch review-scale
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
omnigraph branch diff review-scale --target local-writer --graph bio
python3 client/proposal.py --target local-writer --graph bio --branch review-scale check
```

The check reads the proposal commits in reverse to catch late edits even
within one branch. It rejects stock events, deletions, endpoint changes,
replacement of known values and changes to a reviewed claim's wording,
outcome, citations or sequence annotations on either side. It checks
file dependencies, corrections, document amendments and claim revisions
for cycles, separately for each relation. It runs the four study and
registry checks on the proposal and a native merge dry run. It returns both
head IDs. Compare them with the commits you reviewed.

Only after a successful check and a human decision, with both heads still
fixed, run

```sh
omnigraph branch merge review-scale --into main --target local-writer --graph bio
```

The check is read-only. The sample roles and raw merge command do not make
check and publication atomic. Direct writes can bypass the client. Resolve
stale heads by reviewing again. The client checks additions to a trusted
baseline. It cannot establish whether a historical reviewer saw every cited
row. Save the commit receipt for a live review. The
[Research example](../research/AGENTS.md#record-the-review-and-brief-the-owner)
shows how to read the claim and citations at that commit. Use graph `bio`
and the proposal client for lab writes. For imported reviews, use explicit
attestations from the source when available.

## Notebook versions and dates

Use record_document to create an entry and its source in one write.
Choose a new slug and immutable URI for each version. A local entry can
use a notebook path without an external file. Use the registered source ID
with record_observation. Link each version to the experiments it describes,
even before any finding or claim exists. Use link_amendment from the new
version to the earlier one and explain the change. Restate the claims and
references that the new version actually contains. Earlier citations still
resolve to the old text. See the [report example](#propose-a-report-revision).

Supply timestamps with a UTC offset. The CLI reports them in UTC.
An entry's authored_at records when someone wrote it. A finding's
observed_at records when the observation occurred. The source revision's
available_at records when the team could access it. The graph commit
dates the import. Omit missing times. Compare availability to a review's
occurred time only when both are known. A source available before review
may still have gone unread.

## Trace a correction

Check which reports and decisions use the original reading on main before
opening a proposal. These examples use the seed IDs.

```sh
omnigraph query source_impact --target local-reader --graph bio --params '{"artifact":"export"}'
omnigraph query reported_claims --target local-reader --graph bio --params '{"observation":"cam-b"}'
omnigraph query reported_claims --target local-reader --graph bio --params '{"claim":"caption"}'
omnigraph query affected_decisions --target local-reader --graph bio --params '{"observation":"cam-b"}'
omnigraph query reviews --target local-reader --graph bio --params '{"claim":"caption"}'
omnigraph query review_checks --target local-reader --graph bio --params '{"artifact":"standard"}'
omnigraph query entries --target local-reader --graph bio --params '{"project":"optics"}'
omnigraph query entries --target local-reader --graph bio --params '{"project":"protein-atlas"}'
omnigraph query bibliography --target local-reader --graph bio --params '{"document":"figure"}'
omnigraph query project_experiments --target local-reader --graph bio --params '{"project":"optics"}'
omnigraph query instrument_runs --target local-reader --graph bio --params '{"instrument":"scope"}'
omnigraph query sample_runs --target local-reader --graph bio --params '{"sample":"slides"}'
omnigraph query contributors --target local-reader --graph bio --params '{"experiment":"scale"}'
```

The original camera B reading appears in Image calibration and Protein
atlas. The replacement has no citations. Use reported_claims to see each
project, report and claim once, even if the claim cites multiple findings.
A report or decision appears only if explicitly linked. Use
affected_decisions to identify decisions to revisit.

When a source changes, register the new revision with record_artifact.
On a branch, use correct_observation with a fresh slug, the previous
observation ID, experiment, new finding, artifact, locator and reason.
Verify that the replacement concerns the same measurement and experiment.
Each observation can have one predecessor and one direct successor.
Check for cycles and reused IDs before merging. Keep the old citations
intact and ask the author which conclusions still hold.

## Trace files used by a notebook

Register each input and output revision with record_artifact. For an executed
notebook, link it to the source notebook and each data file actually used.
Keep the executed file as the observation source and put the cell and output
in its locator. A bibliography entry alone belongs in link_references_work.

For example, on review-scale after recording repeat-b, suppose repeat-file
was generated from a raw instrument export. Record only the immediate step.

```sh
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_artifact --params '{"slug":"raw","uri":"archive/repeat/v1/raw.csv"}'
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_derivation --params '{"output":"repeat-file","input":"raw"}'
omnigraph query artifact_inputs --target local-agent --graph bio --branch review-scale --params '{"artifact":"repeat-file"}'
omnigraph query derived_impact --target local-agent --graph bio --branch review-scale --params '{"artifact":"raw"}'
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
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_execution --params '{"slug":"run-a","software":"Notebook runner","release":"1","occurred":"2026-10-05T11:00:00Z","input":"raw","role":"data","output":"repeat-file"}'
omnigraph query artifact_executions --target local-agent --graph bio --branch review-scale --params '{"artifact":"repeat-file"}'
omnigraph query execution_impact --target local-agent --graph bio --branch review-scale --params '{"artifact":"raw"}'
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
--graph bio`. Use the branch flags from the repeat example. The
[stored queries](queries/) specify each input.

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
omnigraph query stock_history --target local-reader --graph bio --params '{"sample":"slides"}'
omnigraph query inventory --target local-writer --graph bio --json
omnigraph mutate record_stock_event --target local-writer --graph bio --if-commit "$REVIEWED_COMMIT" --params '{"slug":"broken","sample":"slides","person":"lee","delta":-1,"reason":"Cracked slide","occurred":"2026-10-05T10:00:00Z"}'
omnigraph query inventory --target local-reader --graph bio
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
omnigraph query transfer_destinations --target local-reader --graph bio --params '{"sample":"slides"}'
omnigraph query stock_history --target local-reader --graph bio --params '{"sample":"slides"}'
omnigraph query stock_history --target local-reader --graph bio --params '{"sample":"reserve"}'
omnigraph query inventory --target local-writer --graph bio --json
```

Set REVIEWED_COMMIT to the graph_commit_id you inspected. Assign a stable
transfer ID for this movement. Use one ID per destination in a split.

```sh
python3 client/transfer.py --target local-writer --graph bio --if-commit "$REVIEWED_COMMIT" \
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
omnigraph query stock_events --target local-reader --graph bio --params '{"ids":["move-1/debit","move-1/credit"]}'
omnigraph query stock_transfers --target local-reader --graph bio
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

## Record a measurement

Register the source first, then record the observation. Use one observation ID for
each scalar reading, even for equal repeats. In JSONL use that same ID
for the Reading and connect it with ReadingOf. On review-scale, after
recording repeat-b, run

```sh
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write record_measurement --params '{"observation":"repeat-b","quantity":"reference length","value":125,"unit":"px"}'
omnigraph query measurements --target local-agent --graph bio --branch review-scale --params '{"experiment":"repeat-scale"}'
```

If the source explicitly identifies the slides lot, link it separately.

```sh
python3 client/proposal.py --target local-agent --graph bio --branch review-scale write link_measured_sample --params '{"observation":"repeat-b","sample":"slides"}'
omnigraph query sample_measurements --target local-agent --graph bio --branch review-scale --params '{"sample":"slides"}'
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

For the seed readings, run from this folder

```sh
omnigraph query measurements --target local-reader --graph bio --params '{"experiment":"scale"}' --json |
  python3 client/measurement_view.py --quantity "reference length" --unit px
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

The sample uses fictional archive records and locators. Preserve the
archive's namespace, accession spelling and sequence version. An entry
metadata update may leave its sequence unchanged.

```sh
omnigraph query record_by_accession --target local-reader --graph bio --params '{"provider":"Demo","accession":"A1"}'
omnigraph query record_editions --target local-reader --graph bio --params '{"record":"atlas"}'
omnigraph query edition_entities --target local-reader --graph bio --params '{"edition":"atlas-e8"}'
omnigraph query entity_records --target local-reader --graph bio --params '{"entity":"atlas-protein"}'
omnigraph query record_mappings --target local-reader --graph bio --params '{"edition":"atlas-e8"}'
omnigraph query referring_editions --target local-reader --graph bio --params '{"record":"transcript"}'
omnigraph query resolved_mappings --target local-reader --graph bio --params '{"edition":"atlas-e8"}'
omnigraph query mapping_isoforms --target local-reader --graph bio --params '{"mapping":"tx-link"}'
omnigraph query edition_sequences --target local-reader --graph bio --params '{"edition":"atlas-e8"}'
omnigraph query sequence_revisions --target local-reader --graph bio --params '{"record":"atlas"}'
omnigraph query invalid_sequence_versions --target local-reader --graph bio
omnigraph query sequence_references --target local-reader --graph bio --params '{"revision":"atlas-1"}'
omnigraph query sequence_features --target local-reader --graph bio --params '{"revision":"atlas-1"}'
omnigraph query sequence_features --target local-reader --graph bio --params '{"revision":"atlas-2"}'
omnigraph query evidence --target local-reader --graph bio --params '{"claim":"missing-label"}'
omnigraph query sequence_experiments --target local-reader --graph bio --params '{"revision":"atlas-1"}'
omnigraph query sample_measurements --target local-reader --graph bio --params '{"sample":"atlas-lot"}'
omnigraph query experiment_entries --target local-reader --graph bio --params '{"experiment":"atlas-image"}'
omnigraph query sequence_analysis_history --target local-reader --graph bio --params '{"revision":"atlas-1"}'
omnigraph query sequence_provenance --target local-reader --graph bio --params '{"artifact":"audit-file"}'
omnigraph query source_impact --target local-reader --graph bio --params '{"artifact":"audit-file"}'
```

For the [sample protein record](README.md#sample-data), check the
sequence the audit used and the row cited by the missing-label claim.
Both catalogue editions refer to version 1. The audit output identifies
the blank label at row 2. An empty feature list for version 2 leaves the
label status unknown. Only the frame width explicitly names a measured
lot. Both reference lengths come from the same notebook entry, but the
text identifies the camera pair as the subject of that comparison.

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
   affected_decisions on each returned observation. Check reported_claims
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

## Revisit an interpretation

Use revise_claim on a branch with a fresh slug, the previous claim ID,
statement, observation ID and reason. Even when only the cited set changes,
copy the original statement to a fresh ID and supply the complete intended
evidence with cite_observation before review. Check the outcome explicitly.
Run claim_revisions on the previous ID and compare evidence and reviews
for both IDs. Each proposal has one predecessor. Several proposals
can coexist. Check the diff for reused IDs and cycles. A reviewer records a
fresh judgment on the wording they accept. Reports and decisions remain
attached to their original records.

## How the records fit together

### Registry and sequence history

A protein design team can track a sequence across archive releases.
A new release may change the label and leave the sequence intact.
Annotations stay with the sequence version they describe. The lab decides
which accessions refer to the same biological entity. The sequence itself
stays in the source file.

```mermaid
graph LR
  RecordEdition -- edition of --> BiologicalRecord
  RecordEdition -- sourced from --> Artifact
  RecordEdition -- describes --> SequenceRevision
  RecordEdition -- identifies --> BiologicalEntity
  RecordMapping -- reported in --> RecordEdition
  RecordMapping -- targets --> BiologicalRecord
  RecordMapping -- for isoform --> BiologicalRecord
  SequenceRevision -- revision of --> BiologicalRecord
  SequenceRevision -- archived in --> Artifact
  Material -- represents --> SequenceRevision
  Claim -- annotates --> SequenceRevision
```

### Physical lots and measurements

A numeric result can describe a study participant, an image or a physical
lot. Record a lot only when the source identifies it. The
[measurement view](client/measurement_view.py) compares compatible values
in a common unit and preserves the readings as reported.

```mermaid
graph LR
  Experiment -- used --> Sample
  Reading -- quantifies --> Observation
  Observation -- measures --> Sample
  Sample -- instance of --> Material
  Sample -- held in --> Container
  Container -- stored at --> Location
  StockEvent -- changes --> Sample
  StockEvent -- transferred from --> StockEvent
  StockEvent -- handled by --> Person
```

### Study groups and repeated observations

A group is one value of a study variable, such as a particular visit.
The same subject can appear at several visits. A reading can belong to
several groups. A comparison has its own source row and names both sides.
See the [worked example](#read-groups-units-and-comparisons).

```mermaid
graph LR
  Experiment -- performed by --> Person
  Experiment -- used --> Instrument
  Observation -- concerns --> StudyUnit
  Observation -- belongs to --> StudyGroup
  Observation -- compares --> StudyGroup
  StudyGroup -- defined in --> Experiment
```

### Analysis files, authorship and review

A run log can show which files a computation read. The report's citations
show which findings the author used. A reviewer can accept a claim and
still conclude that it contradicts the hypothesis under study.

Each checklist answer identifies the item and the checklist version. A
failed check, a skipped check and a check with missing evidence are distinct
outcomes. A blank tells you only that nobody recorded an answer.

```mermaid
graph LR
  Analysis -- analyzed --> SequenceRevision
  Analysis -- produced --> Artifact
  Artifact -- derived from --> Artifact
  Execution -- consumed --> Artifact
  Execution -- emitted --> Artifact
  Document -- written by --> Person
  Document -- references --> Artifact
  Review -- checks an item in --> Artifact
  Review -- made by --> Person
  Decision -- made by --> Person
```
