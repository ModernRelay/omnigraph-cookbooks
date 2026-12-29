# Inspect a saved publication catalogue

Use a saved [Genome Gazing](https://conjectures.claude.com/genome-gazing)
catalogue to compare publication snapshots or find papers that cite the
same title. This optional example links publications and references to
a project in [Biology R&D](../../biology-rd/). Its records and queries
stay separate from the lab bundle.

## Try it offline

1. Use the [released CLI](../../docs/local-setup.md#before-you-start) and
   a disposable graph. In a temporary file, combine the
   [lab schema](../../biology-rd/schema.pg) followed by the
   [catalogue extension](schema.pg). Initialize the graph with that schema.
2. Give [the converter](conjectures.py) a directory with `index.html` and
   one `pages/ID.html` per linked page. Supply the capture time with its
   UTC offset using `--captured`. The converter reads only local files.
3. Inspect the emitted JSONL and append it once to the empty graph.
   Each capture has a project ID in the first record. Use that ID with
   `publications` and `title_counts` in [the catalogue queries](catalogue.gq).
4. Check the numbered list with `publication_references`. Look up individual
   occurrences with `citing_publications`. Title counts use distinct
   publication URLs. Compare the same URL across captures.

## Limits

The first outcome paragraph is a publisher label. Absence means unknown.
Evidence and limitation counts describe page structure. Only curly-quoted
reference titles are extracted. Check the numbered original for missing or
ambiguous titles. Shared text does not establish work identity. The import
creates no lab observations, claims or reviews.
