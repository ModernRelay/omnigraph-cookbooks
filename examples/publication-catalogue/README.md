# Inspect a saved publication catalogue

This example describes the page layout of
[Genome Gazing](https://conjectures.claude.com/genome-gazing). It adds
publication snapshots and numbered references to the Project type in
[Biology R&D](../../biology-rd/). The default cookbook neither installs
these types nor loads these queries.

## Try it offline

Use the [repository's CLI release](../../docs/local-setup.md#before-you-start).
Set `ARCHIVE` to a directory containing `index.html` and a saved
`pages/ID.html` for each linked page. Set `CAPTURED` to the capture time
including the UTC offset. The converter makes no network requests.

Run from this directory. Use a fresh scratch graph for the example.

```sh
(
  set -e
  work=$(mktemp -d)
  export OMNIGRAPH_HOME="$work/operator"
  graph="$work/catalogue.omni"
  cat ../../biology-rd/schema.pg schema.pg > "$work/schema.pg"
  omnigraph lint --schema "$work/schema.pg" --query catalogue.gq
  omnigraph init --schema "$work/schema.pg" "$graph"
  python3 conjectures.py "$ARCHIVE" --captured "$CAPTURED" > "$work/batch.jsonl"
  omnigraph load --target "$graph" --data "$work/batch.jsonl" --mode append
  params=$(python3 -c 'import json,sys; print(json.dumps({"project":json.loads(sys.stdin.readline())["data"]["slug"]}))' < "$work/batch.jsonl")
  omnigraph query publications --target "$graph" --query catalogue.gq --params "$params"
  omnigraph query title_counts --target "$graph" --query catalogue.gq --params "$params"
  printf 'Scratch graph at %s\n' "$graph"
)
```

Each capture has its own project. Compare by URL across captures.
Use `publication_references` with a publication ID for the numbered list.
Use `citing_publications` with a project ID and title for every occurrence.
Title counts use distinct publication URLs.

## Limits

The first outcome paragraph is a publisher label. Absence means unknown.
Evidence and limitation counts describe page structure. Only curly-quoted
reference titles are extracted. Check the numbered original for missing or
ambiguous titles. Shared text does not establish work identity. The import
creates no lab observations, claims or reviews.
