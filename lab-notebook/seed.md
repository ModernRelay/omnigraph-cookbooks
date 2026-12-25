# Camera calibration and sequence catalogue audit

One fictional experiment compares two images of the same reference line.
The source locators illustrate rows in a lab export. No file is required.

| Read | Input | Rows |
|---|---|---|
| experiments | none | catalog-check, scale |
| observations | scale | cam-a (100 pixels), cam-b (125 pixels), cam-b-v2 (120 pixels) |
| evidence | different-scales | cam-a and cam-b, rows 2 and 3 of calibration.csv |
| affected_claims | cam-b | caption and different-scales |
| affected_claims | cam-a | different-scales only |
| project_experiments | optics | catalog-check, scale |
| contributors | scale | lee |
| instrument_runs | scope | scale |
| sample_runs | slides | scale |
| stock_history | slides | received (+4) |
| inventory | none | slides, BX-001, Optics cabinet, 4 slides |
| source_impact | export | cam-a → different-scales, cam-b → caption and different-scales |
| affected_documents | caption | figure by lee |
| bibliography | figure | standard |
| entries | optics | figure |
| reviews | caption | check (revise) |
| affected_decisions | cam-b | hold via caption and check |
| affected_decisions | cam-a | none |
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
| sequence_experiments | atlas-1 | none, no physical lot registered |
| sequence_analysis_history | atlas-1 | audit produced audit-file |
| sequence_provenance | audit-file | audit used Demo A1 version 1 |
| corrections | none | cam-b-v2 corrects cam-b |
| findings | none | blank, cam-a, cam-b, cam-b-v2 |
| citations | none | 4 links, none to the corrected finding |
| reported_claims | none | figure reports caption |
| judgments | none | check requests revision of caption |
| decisions | none | hold follows check |
| revisions | none | none |
| claim_revisions | caption | none |
| publications | unimported project | none |
| publication_references | unimported publication | none |
| title_counts | unimported project | none |
| citing_publications | unimported project, any title | none |

Camera B has a second export excluding the margin. The reference belongs to the
figure entry. The count is the sum of events, independent of experiment links.
