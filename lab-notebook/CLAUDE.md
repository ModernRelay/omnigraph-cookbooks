# Working in the lab notebook

Follow [local setup](../docs/local-setup.md) for graph `lab`. Run
`omnigraph skill show` and inspect the live schema before writing.
The example reader can read the entire graph. Writers and admins can write
main and merge. Only admins deploy. The agent can change any unprotected
branch, so coordinate branch names and check the authors before merging.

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

```sh
omnigraph branch create review-scale --target local-agent --graph lab
omnigraph mutate record_experiment --target local-agent --graph lab --branch review-scale --params '{"slug":"repeat-scale","question":"Does the reading repeat?"}'
omnigraph mutate record_artifact --target local-agent --graph lab --branch review-scale --params '{"slug":"repeat-file","uri":"archive/repeat/v1/repeat.csv"}'
omnigraph mutate record_observation --target local-agent --graph lab --branch review-scale --params '{"slug":"repeat-b","experiment":"repeat-scale","finding":"125 pixels","artifact":"repeat-file","locator":"row=2"}'
omnigraph mutate record_claim --target local-agent --graph lab --branch review-scale --params '{"slug":"repeat","statement":"Camera B agrees across runs.","observation":"cam-b"}'
omnigraph mutate cite_observation --target local-agent --graph lab --branch review-scale --params '{"claim":"repeat","observation":"repeat-b"}'
omnigraph query evidence --target local-agent --graph lab --branch review-scale --params '{"claim":"repeat"}'
```

Expect cam-b and repeat-b. Keep the receipts. Inspect the branch before
retrying any write with an unknown outcome. Stop for human review.

## Researcher review

Check both exports and the current main observations. A clean merge cannot
validate an interpretation. Only the reviewer runs the final merge.

```sh
omnigraph branch diff review-scale --target local-writer --graph lab
omnigraph branch merge review-scale --into main --dry-run --target local-writer --graph lab
omnigraph branch merge review-scale --into main --target local-writer --graph lab
```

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
A report or decision appears only if explicitly linked. File a corrected
revision under a fresh artifact ID and URI. Keep the old findings and
citations available. Ask the author to judge which conclusions still hold.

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

Inventory omits lots without events. Negative balances are visible for
reconciliation. The schema does not enforce nonnegative totals or immutable
history. The branch policy limits where agents write, not which types they
can change there. A reviewer must enforce these conventions.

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
   Immutability and review of external metadata are conventions.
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

Use bounded batches on a proposal branch. Load records, entities and files
first, then revisions, editions and mappings. Write each node with its
required outgoing edges. Keep each source locator. Compare full key sets,
both version histories and links against the export. Inspect the diff for
lost qualifiers, rewritten labels, incorrect roles and circular replacements.
Each batch publishes separately. Inspect the receipt after a refusal.

### Earlier draft graphs

The earlier PR used Sequence plus a separate BiologicalRecord URI. This
schema changes keys and endpoints and needs a fresh graph. Keep the original
graph. Export it and reconcile provider/accession pairs with the source
archive. Move alphabet and topology to each known sequence revision.
Recover the metadata editions and their locators before attaching the old
record links. Leave ambiguous identities unresolved. Verify both histories,
citations and analysis provenance on the new graph before switching readers.
Never point a live cluster apply at the draft as an in-place upgrade.

## Explore a snapshot

From the cookbook directory, export a new file and open it in a browser.

```sh
python3 client/explore.py --target local-reader --graph lab /tmp/evidence.html
```

Add `--branch review-scale` for a draft. For an unserved local graph omit
`--graph` and pass its directory as the target. The first read pins the
commit. The HTML embeds every finding, citation, report link, judgment,
decision and correction visible in that snapshot. Keep the file private.
It contains no live connection. Export a new file to see later changes.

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
new statement, observation ID and reason. Add further evidence with
cite_observation. Run claim_revisions on the previous ID and compare evidence
and reviews for both IDs. Each proposal has one predecessor. Several proposals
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
