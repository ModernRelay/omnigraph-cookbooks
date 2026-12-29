# Working in Biology R&D

Start with the scientist’s question, the decision it informs and the
sources they expect you to use. Agree on the result to return. An inventory
check, a registry update and a request to run an analysis need different
evidence and permissions.

## Before you start

- Confirm the target, graph ID `bio`, branch and role. Check the live
  schema and `omnigraph queries list` for the deployed operations. The
  [query files](queries/) define the bundle. Use [local setup](../docs/local-setup.md)
  to serve it with roles.
- Under the [shipped policy](policies/graph.policy.yaml), an agent can read
  every project and change any unprotected branch. Assign a separate branch
  per proposal. Writers and admins can write main and merge. A person ID
  records attribution and grants no permission.
- Use [Research’s evidence rules](../research/AGENTS.md#writing-the-same-record-from-different-sources)
  for shared records. The definitions ship here too. Stay on graph `bio`
  for lab work. Use the [proposal checks](#researcher-review) for lab changes.
- A branch controls changes to the graph. Get separate authorization for
  compute jobs, messages and physical work. Check external run or delivery
  history before repeating an action.

## Plan a study

Compare `hypothesis_tests` with the expected experiments. Read the
[notebook entries and references](queries/notebook.gq), `uncited_findings`
and earlier reviews. Flag missing results and inaccessible sources.
Summarize what the lab has tried and which uncertainty the new test
would resolve.

Record the agreed question, hypothesis and groups. A planned test can
have no observations yet. Keep the protocol revision available with
the plan. The scientist decides the design, comparison and exclusions.

## Reconcile archive records

1. Look up the issuer and accession with `record_by_accession`. Preserve
   spelling and retired IDs. An accession can be known from a citation
   before the lab has a copy of the record.
2. Compare `record_editions` and `edition_sequences`. An annotation update
   may leave the sequence unchanged. Keep the source revision and locator
   for each. Never infer a sequence version from edition order.
3. Ask a scientist to confirm the lab identity. Matching names, references
   or sequences alone cannot establish it. Multiple archive editions may
   identify one entity. Preserve ambiguous or unresolved mappings.
4. Link a material to a sequence revision only when documented. Use
   `sequence_experiments` to find the lots and experiments connected to it.
   Review annotations against the exact revision and source location.

### Identity and replay

Reuse assigned IDs. For new imports without IDs, use compact UTF-8 JSON
arrays with the type name first and these remaining elements in order.
Keep spelling, case, punctuation and leading zeros.

| Type | Remaining elements |
|---|---|
| `BiologicalRecord` | Provider, accession |
| `RecordEdition` | Record ID, source version as text |
| `SequenceRevision` | Record ID, positive integer sequence version |
| `RecordMapping` | Edition ID, stable source slot |
| `StudyGroup` | Experiment ID, factor, level |
| `Execution` | Source namespace, run ID |

Prefer the source’s stable link ID for a mapping slot. Row order and an
optional isoform can change. Stop if the source cannot distinguish two
links. Keep parent, replacement, alternate and reference relationships
distinct. A missing target version stays unresolved. See the
[registry writes](queries/registry.gq) and [archive reads](queries/sequences.gq).

## Receive samples and check stock

Match the material definition, physical lot, container barcode and storage
location separately. Link each lot to its material and container. Record
one counting unit per lot. Check the actual receipt before posting stock.
A proposed lot reserves nothing.

- `inventory` lists lots with movements. A lot absent from this read has
  an unknown balance. Confirm the lot ID before quoting a quantity.
- Inspect `stock_history` for receipts, use and transfers. Sum the integer
  changes at one commit for an exact count. The inventory total can round
  large balances. Investigate a negative total or a physical mismatch.

### Record physical changes as a writer

A writer uses `omnigraph mutate record_stock_event` on main for a confirmed
receipt, use or adjustment. Supply a fresh event ID, the signed whole-unit
change, lot, handler, time and reason. Use `--if-commit` with the inventory
commit you inspected. Verify the event and balance after posting. Correct
a mistake with a compensating event. Never merge competing stock proposals.

### Transfer counted stock between lots

Use [transfer.py](client/transfer.py) with the reviewed inventory commit,
a fresh transfer ID and one positive amount. The tool checks distinct lots
of the same material and unit, event IDs and current balances. It posts
both movements and their link together. It cannot verify a physical move,
convert units or reconstruct every historical balance.

Inspect `stock_events`, `stock_transfers` and both histories after an
uncertain result. A new ID could double-count a move. If both events
already exist separately, verify opposite quantities and the physical
record before pairing them with `link_transfer`.

## Document experiments and results

- File a dated notebook entry with `record_document`. Use a new immutable
  URI for an amendment, link the earlier version and explain what changed.
  Record the people, instruments and samples actually involved.
- Check each source revision with `artifact_by_uri`. Locate findings by
  experiment, artifact and exact row, field or notebook cell. Distinguish
  observation time, authorship and source availability. Keep unknown
  dates absent. Supply offsets for reported times.
- Preserve the printed reading, including precision and bounds. Record a
  numeric value with its quantity, unit and any reported standard uncertainty.
  Use [measurement_view.py](client/measurement_view.py) for compatible
  units of the same quantity. Keep the original reading. The lot’s stock
  unit is independent of the measurement unit.
- Link a measured lot only when the source identifies it. An experiment
  can use several lots. Record a correction as a new observation with the
  reason and replacement reading. Earlier citations stay on the original.

## Read groups, units and comparisons

Count subjects, observations and group memberships separately. A subject
can appear at multiple visits and a reading can belong to several groups.
Use the source namespace and local ID to resolve `study_units`. Reuse
the returned key. Leave unidentified observations unlinked.

Use `study_groups` for the levels of each factor, including empty groups.
Keep technical repeats separate from visits. Record roles and unit kinds
only when the study reports them. A comparison is its own sourced result.
Use `study_comparisons` to check which groups were on each side. A group
can change sides across comparisons.

Before review, resolve blank labels, assignments across experiments and
one-sided comparisons. Include missing IDs and ungrouped findings in the
coverage report. The [study examples](study-design.md) show why this matters.

## Record a completed computation

1. Show the scientist the source revisions, samples, comparison groups,
   repeats, proposed exclusions, method, expected outputs and relevant
   costs. Resolve discrepancies before launching work.
2. Use the approved external notebook or workflow environment. If submission
   times out, check the run ID there before retrying. Verify logs, warnings,
   output files and figures. Preserve the code, parameters and environment.
3. Register each exact file revision. Use `record_execution` for a completed
   run with its software, release, actual start time, first input and first
   output. Attach the remaining files with their roles. Compare
   `execution_inputs` and `execution_outputs` with the run log.
4. Link each reported finding to its output location. Return enough
   information for a colleague to reproduce the calculation. Give a rerun
   its own ID even when the output is identical.

A file dependency alone warrants `record_derivation`. A report about
sequence revisions belongs in `Analysis`. Neither proves that a particular
run occurred. Check all producers before attributing a shared output.
Use `consuming_executions` to find runs using an input. `execution_impact`
finds claims citing their outputs. A match warrants investigation.
Queued jobs and failed attempts without an output stay in the external tool.

## Researcher review

Use [proposal.py](client/proposal.py) for additive changes. Its `write`
operation uses an existing proposal branch and guards the inspected commit.
For bounded JSONL batches, `import` creates a fresh branch from main.
Keep it exclusive during loading. Use one row per key with required links.
Check the receipt’s parent. A failed import may leave a branch.

When you omit the ID, the proposal tool matches artifacts and documents
by immutable URI and observations by experiment, artifact and locator.
Verify any ambiguous match. Give a different finding or correction at
the same location a fresh ID. Use those same IDs in bulk imports.

Skip exact replays. Preserve known fields when a source omits them.
A raw keyed write can replace values. After any uncertain write, inspect
the branch history and the records before retrying.

Have a writer inspect the diff and run the proposal tool’s `check` on a
linear branch from main. It checks for changes to reviewed claims,
citations or annotation targets, lost values, stock events, lineage cycles
and invalid study or sequence records. It also previews the merge.
Compare both returned commit IDs with the versions reviewed. Keep both
branches fixed through publication. If either moves, review again.
Direct writes and manual merges can bypass these checks.

Only a scientist can supply a verdict. Preserve the reviewed statement,
citations, commit and receipt. A changed conclusion needs a new revision
with its own citations. Follow [the review guidance](../research/AGENTS.md#record-the-review-and-brief-the-owner)
for interpretation and decisions. A source available before a review may
still have gone unread.

## Open the local sample

Use a fresh disposable graph and separate `OMNIGRAPH_HOME`. Initialize it
from [schema.pg](schema.pg), append [seed.jsonl](seed.jsonl) once and run
the [featured questions](site.json) with their listed parameters and local
query files. A direct graph has no server roles. Check [seed.md](seed.md)
for expected answers and which files are available.

### Check the registry and inventory

Follow Demo A1 through its editions and sequence version to the atlas
experiment. Check the notebook for the barcode. Compare the measured lot
with the lot that has a stock count. Explain why the count cannot be
promised for the atlas team.

### Reproduce a calculation

Compare reference length B minus A in each [calibration export](archive/calibration/).
Check the units and whether the margin is already excluded. Treat the two
files as revisions of one experiment. Return both differences, the source
rows and the reason for the change. For an approved computational run,
record its actual inputs, code and output on a proposal branch.

### Propose a report revision

Check whether the claim that the cameras *always* differ survives the
atlas comparison. Reuse the existing correction. Propose narrower wording
with the four relevant readings. Amend the atlas notes, retaining the
unrelated catalogue warning. Give another reader only the branch and
original report ID. They should find the revised text and all four sources,
with the earlier reviews still attached to the original claim.
