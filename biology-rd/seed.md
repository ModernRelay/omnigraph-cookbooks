# Image calibration and Protein atlas

The two fictional projects share a reading. A correction changes what the
imaging team knows. Both reports still cite the original. The atlas also
records a catalogue audit and a second experiment. Only the
[original](archive/calibration/v1/calibration.csv) and
[corrected](archive/calibration/v2/calibration.csv) calibration CSVs are
included as files. Count the header as row 1. Read the notebook text in
the graph. The catalogue, audit and checklist paths are illustrative.

| Read | Input | Rows |
|---|---|---|
| experiments | none | atlas-image, catalog-check, scale |
| hypotheses | none | equal |
| hypothesis_tests | equal | atlas-image and scale |
| uncited_findings | equal | atlas-a, atlas-b, frame-width and cam-b-v2 |
| hypothesis_evidence | equal | compare accepts different-scales and says it contradicts equal |
| hypothesis_decisions | equal | label follows compare |
| invalid_groups, incomplete_comparisons, misplaced_observations | none | none in the seed |
| study_groups | scale | none in the seed |
| group_observations | scale-a | none in the seed |
| study_units | optics/slides | none in the seed |
| unit_observations | unit key from study_units | none in the seed |
| observed_units, study_comparisons | scale | none in the seed |
| experiment_results | scale | caption and different-scales, neither classified |
| artifact_by_uri | archive/calibration/v2/calibration.csv | revised, available October 6 |
| uncorrected_observations | scale | cam-a and cam-b-v2 |
| citations_with_corrections | scale | caption and different-scales both cite cam-b, corrected by cam-b-v2 |
| measurements | scale | 100, 125 and 120 px, including the superseded reading |
| measurements | atlas-image | 640 px image width and two reference lengths of 80 px |
| experiment_results | atlas-image | no claim cites a finding from this experiment |
| observations | scale | cam-a (100 pixels), cam-b (125 pixels), cam-b-v2 (120 pixels) |
| evidence | different-scales | cam-a and cam-b, rows 2 and 3 of calibration.csv |
| affected_claims | cam-b | caption and different-scales |
| affected_claims | cam-a | different-scales only |
| project_experiments | optics | scale |
| project_experiments | protein-atlas | atlas-image and catalog-check |
| contributors | scale | lee |
| instrument_runs | scope | atlas-image and scale |
| sample_runs | slides | scale |
| sample_measurements | slides | none, use in an experiment alone does not identify a measured lot |
| sample_measurements | atlas-lot | frame-width, 640 px from sentence 2 of field-log-v1 |
| transfer_destinations | slides | none, no other lot of the same material |
| stock_transfers | none | no paired movements |
| stock_events | ["received"] | slides, +4 slides |
| stock_history | slides | received (+4) |
| inventory | none | slides, BX-001, Optics cabinet, 4 slides |
| artifact_inputs, artifact_outputs, derived_impact | export | none, the seed records no file derivations |
| execution_inputs, execution_outputs | run-a | none, the seed has no recorded executions |
| artifact_executions, consuming_executions, execution_impact | audit-file | none, the sequence report alone does not establish a run |
| source_impact | export | cam-a → different-scales, cam-b → caption and different-scales |
| reported_claims | observation cam-b | figure in optics reports caption, atlas-notes in protein-atlas reports different-scales |
| reported_claims | claim caption | figure by lee |
| bibliography | figure | standard |
| entries | optics | figure |
| entries | protein-atlas | atlas-notes, field-log-v1 and field-log-v2 |
| experiment_entries | atlas-image | field-log-v1 and field-log-v2 by lee |
| document_revisions | field-log-v1 | field-log-v2 clarifies whether the border counts |
| reviews | caption | check (revise) |
| reviews | different-scales | compare by lee (accept), scope-check by morgan (revise) |
| review_checks | standard | check records a failed value, an unverifiable image and a skipped size check. The reference length passes on compare. |
| affected_decisions | cam-b | hold via caption and label via different-scales |
| affected_decisions | cam-a | label only |
| reported_claims, affected_decisions | observation cam-b-v2 | none |
| record_by_accession | Demo, A1 | atlas |
| record_editions | atlas | editions 7 and 8 of the same record |
| entity_records | atlas-protein | Demo A1 editions 7 and 8 |
| edition_entities | atlas-e8 | atlas-protein |
| edition_sequences | atlas-e8 | atlas-1 |
| record_mappings | atlas-e8 | tx-link refers to transcript version 2 |
| referring_editions | transcript | atlas-e8 via tx-link |
| resolved_mappings | atlas-e8 | none, transcript version 2 is external |
| mapping_isoforms | tx-link | Demo A1-1 |
| invalid_sequence_versions | none | none |
| sequence_revisions | atlas | atlas-1 (100 symbols), atlas-2 (101 symbols) |
| sequence_references | atlas-1 | atlas-e7 and atlas-e8 |
| sequence_features | atlas-1 | missing-label at feature=F1 |
| sequence_features | atlas-2 | none |
| sequence_experiments | atlas-1 | atlas-slide → atlas-lot → atlas-image |
| sequence_analysis_history | atlas-1 | audit produced audit-file |
| sequence_provenance | audit-file | audit used Demo A1 version 1 |
| corrections | none | cam-b-v2 corrects cam-b |
| findings | none | atlas-a, atlas-b, frame-width, blank, cam-a, cam-b, cam-b-v2 |
| citations | none | 4 links, none to the corrected finding |
| reported_claims | none | figure reports caption, atlas-notes reports different-scales and missing-label |
| judgments | none | check requests revision of caption, compare accepts different-scales, scope-check asks for narrower wording |
| decisions | none | hold follows check, label follows compare |
| revisions | none | none |
| claim_revisions | caption | none |

The calibration CSVs describe one October 2 experiment. The revised
camera B export excludes the five-pixel margin. It became available
after all three reviews. The reference length difference fell from 25
to 20 pixels. The atlas comparison on October 7 recorded equal lengths.
Those readings cite field-log-v1 even after field-log-v2 was filed.

The figure cites the standard. The reviews named check and compare have
checklist answers for that revision. The audit finding has no recorded
observation time or source availability date.

The stock count comes from movements. No count is recorded for atlas-lot.
Its absence from inventory means the balance is unknown.

The sample includes no study groups, identified study units, comparisons
with recorded sides or computational runs. For an exercise, use the
[study guide](AGENTS.md#read-groups-units-and-comparisons) to explain
what additional information would establish whether two readings describe
the same slide.
