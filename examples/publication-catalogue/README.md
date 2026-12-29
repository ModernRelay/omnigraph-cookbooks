# Compare publication bibliographies

This optional extension links a project in [Biology R&D](../../biology-rd/)
to dated snapshots of publications. Use it to see which reports cite the
same title and to check each occurrence against the numbered bibliography.

## Try the sample

1. Use the [released CLI](../../docs/local-setup.md#before-you-start) with
   a disposable graph. In a temporary file, concatenate the [lab schema](../../biology-rd/schema.pg)
   and [catalogue extension](schema.pg) in that order. Initialize the graph
   with the combined schema.
2. Append [the fictional sample](seed.jsonl) once on a fresh branch. Run
   [the catalogue queries](catalogue.gq) against that branch.
3. For project `image-survey`, `publications` returns two reports. Only
   `survey-a` has a publisher outcome. Leave the other outcome unknown.
4. For `survey-a`, `publication_references` preserves all three positions.
   The middle entry has no known title. For the project, `title_counts`
   counts two distinct publication URLs for “Image calibration”.
   `citing_publications` finds four occurrences, positions 1 and 3 in
   each report.

## Bring another catalogue

For a source such as [Genome Gazing](https://conjectures.claude.com/genome-gazing),
keep the canonical URL and capture time together. A new capture gets a
new publication ID. Record only the outcome the publisher gives. Counts
of evidence sections and limitation notes describe the page structure.

Keep each reference in its original position. A title match is a lead
for a reader to check. It establishes neither identity nor independent
support for a lab finding. The extension creates no lab claims or reviews.
