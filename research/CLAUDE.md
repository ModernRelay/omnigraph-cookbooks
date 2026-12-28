# Working with the Research graph

Keep the hypothesis, what the experiment measured and what a reviewer
concluded separate. A claim needs a citation even when it contradicts an
earlier report. A person decides whether the claim changes the team's plans.

## Check the evidence

From `research/`, use the
[released CLI](../docs/local-setup.md#before-you-start).
The following block creates an isolated graph on disk and runs the five
questions from the README. This direct graph has no server roles.

```sh
(
  set -e
  work=$(mktemp -d)
  export OMNIGRAPH_HOME="$work/operator"
  graph="$work/research.omni"
  omnigraph init --schema schema.pg "$graph"
  omnigraph load --target "$graph" --data seed.jsonl --mode append --json > "$work/load.json" || {
    cat "$work/load.json" >&2
    exit 1
  }
  omnigraph query uncited_findings --target "$graph" --query queries/hypotheses.gq --params '{"hypothesis":"fifo-capacity"}'
  omnigraph query hypothesis_tests --target "$graph" --query queries/hypotheses.gq --params '{"hypothesis":"fifo-capacity"}'
  omnigraph query evidence --target "$graph" --query queries/evidence.gq --params '{"claim":"cycle-improvement"}'
  omnigraph query hypothesis_evidence --target "$graph" --query queries/hypotheses.gq --params '{"hypothesis":"fifo-capacity"}'
  omnigraph query hypothesis_decisions --target "$graph" --query queries/hypotheses.gq --params '{"hypothesis":"fifo-capacity"}'
  printf 'Scratch graph at %s\n' "$graph"
)
```

Open the cited files relative to this folder. Count headers as row 1.
Reproduce the readings from the [page requests](seed.md). State the exact
conditions under which the original claim holds, the strongest objection
to the hypothesis and the earlier decision worth revisiting.

## Work with a team

Use [local setup](../docs/local-setup.md) with folder `research` and graph
`research`. The commands below use the local example roles and a fresh
seed. Check `omnigraph access` for your own targets.

- Readers can inspect all experiments. Agents can read, create branches
  and write on any unprotected branch. Give each writer a distinct branch.
- Writers and admins can write on main and merge or delete branches.
  The authenticated actor identifies the caller. A person's ID in a review
  records attribution and confers no permissions.
- A merge publishes the proposed records. Confirm review verdicts and
  decisions with the named people before recording them.

## Check coverage before drafting

Start with the study list supplied by the researcher. Match the hypothesis
wording and experiment IDs before reading the previous conclusion.
Compare every linked experiment with the expected set. A test link only
records intent. An empty result can mean an export is missing.

```sh
omnigraph query hypotheses --target local-reader --graph research
omnigraph query hypothesis_tests --target local-reader --graph research --params '{"hypothesis":"fifo-capacity"}'
omnigraph query observations --target local-reader --graph research --params '{"experiment":"cycle"}'
omnigraph query observations --target local-reader --graph research --params '{"experiment":"mixed"}'
omnigraph query measurements --target local-reader --graph research --params '{"experiment":"mixed"}'
omnigraph query uncited_findings --target local-reader --graph research --params '{"hypothesis":"fifo-capacity"}'
omnigraph query evidence --target local-reader --graph research --params '{"claim":"cycle-improvement"}'
omnigraph query reviews --target local-reader --graph research --params '{"claim":"cycle-improvement"}'
omnigraph query hypothesis_evidence --target local-reader --graph research --params '{"hypothesis":"fifo-capacity"}'
omnigraph query hypothesis_decisions --target local-reader --graph research --params '{"hypothesis":"fifo-capacity"}'
```

`uncited_findings` skips observations with a recorded correction or a
citation from **any** claim. A finding may appear in one claim and still
be missing from the particular claim under review. Compare that claim's
`evidence` with `observations` for every test. `hypothesis_evidence` lists
only the reviews for which someone recorded an interpretation.

## Propose a counterexample

Start from the same baseline as the independent reader. Have that reader
reproduce the counts before examining the draft. The mixed result needs a
new claim. The original claim accurately describes the cycle.

```sh
omnigraph branch create check-fifo --target local-agent --graph research
omnigraph mutate record_claim --target local-agent --graph research --branch check-fifo --params '{"slug":"mixed-regression","statement":"On the mixed trace, adding a fourth frame increased FIFO page faults from 9 to 10.","observation":"mixed-3"}' --json
omnigraph mutate cite_observation --target local-agent --graph research --branch check-fifo --params '{"claim":"mixed-regression","observation":"mixed-4"}' --json
omnigraph query evidence --target local-reader --graph research --branch check-fifo --params '{"claim":"mixed-regression"}'
omnigraph query uncited_findings --target local-reader --graph research --branch check-fifo --params '{"hypothesis":"fifo-capacity"}'
```

Both citations should resolve to the mixed trace. On the branch no
uncited findings remain. A writer checks the actual rows, the proposal
and the merge preview. Inspect every changed claim and every changed
`Cites` link. A raw write can add a citation to an already reviewed
claim, even if the statement is unchanged.

```sh
omnigraph branch diff check-fifo --target local-writer --graph research --json
omnigraph query reviews --target local-writer --graph research --params '{"claim":"mixed-regression"}'
omnigraph query evidence --target local-writer --graph research --branch check-fifo --params '{"claim":"mixed-regression"}'
omnigraph branch merge check-fifo --into main --dry-run --target local-writer --graph research --json
```

In this example the claim is new. For an existing claim, compare the
evidence on main and the proposal. Check for reviews on both branches,
including ones added since the proposal started. Stop if a reviewed
claim changed in place, a citation disappeared or either branch moved
during review. Ask for a fresh revision with its own citations.

After approval, a writer merges. Verify that the new claim has no verdict.

```sh
omnigraph branch merge check-fifo --into main --target local-writer --graph research --json
omnigraph query reviews --target local-reader --graph research --params '{"claim":"mixed-regression"}'
```

## Record the review and brief the owner

In this example Riley reproduced both counts, accepted the new claim and
judged that it contradicts the hypothesis. Alex has yet to reconsider the
prototype default. The decision is still linked to the cycle review.

For a live review, save the exact answer the reviewer checked. When two
branches use the same claim ID and wording with different citations, a
merge can combine their citations. Reading the current claim cannot tell
you which rows were attached during either review.

```sh
review=$(mktemp -d)
omnigraph query evidence --target local-writer --graph research --params '{"claim":"mixed-regression"}' --json > "$review/evidence.json"
cat "$review/evidence.json"
```

Once the reviewer confirms those rows, use the commit from that read as
a precondition. Run the next commands in the same terminal. If the graph
moved, stop and review the new version. Keep the receipt with the review.

```sh
(
  set -e
  basis=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["graph_commit_id"])' < "$review/evidence.json")
  omnigraph mutate record_review --target local-writer --graph research --if-commit "$basis" --params '{"slug":"riley-mixed","claim":"mixed-regression","person":"riley","verdict":"accept","occurred":"2026-05-04T09:00:00Z","reason":"The same requests give one extra fault."}' --json > "$review/receipt.json" || {
    cat "$review/receipt.json" >&2
    exit 1
  }
  commit=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["commit"]["graph_commit_id"])' < "$review/receipt.json")
  omnigraph query reviews --target local-reader --graph research --snapshot "$commit" --params '{"claim":"mixed-regression"}'
  omnigraph query evidence --target local-reader --graph research --snapshot "$commit" --params '{"claim":"mixed-regression"}'
)
```

The saved commit identifies the graph state when recorded. For a review
imported later, use the original review notes to establish which sources
the reviewer consulted. Only proceed after verifying the recorded review.

```sh
omnigraph mutate interpret_evidence --target local-writer --graph research --params '{"review":"riley-mixed","hypothesis":"fifo-capacity","stance":"contradicts"}' --json
omnigraph query hypothesis_evidence --target local-reader --graph research --params '{"hypothesis":"fifo-capacity"}'
omnigraph query affected_decisions --target local-reader --graph research --params '{"observation":"mixed-4"}'
omnigraph query hypothesis_decisions --target local-reader --graph research --params '{"hypothesis":"fifo-capacity"}'
```

The direct decision lookup is empty because the new reading informed no
previous decision. The hypothesis lookup finds Alex's earlier choice.
Draft a note citing both traces and explain why one counterexample
settles the universal prediction. Check the destination for a prior
message and get approval before sending. There is no delivery log here.

Only after Alex decides, record that decision with its own ID and the
specific review that informed it. In a **separate continuation** of the
fictional example, Alex chooses to benchmark each target workload.

```sh
omnigraph mutate record_decision --target local-writer --graph research --params '{"slug":"test-per-workload","person":"alex","review":"riley-mixed","occurred":"2026-05-04T11:00:00Z","rationale":"Test each target workload before selecting the number of frames."}' --json
omnigraph query hypothesis_decisions --target local-reader --graph research --params '{"hypothesis":"fifo-capacity"}'
```

## Capture a test and correct a transcription

This independent exercise starts with an **empty scratch graph** in the
`research/` folder. It deliberately drops the zero from 10 when transcribing
row 3 of [mixed.csv](archive/mixed.csv). The source file stays the same.
Keep that distinction when a team instead publishes a corrected file. A
new export gets a new artifact ID and a revision-specific location.

```sh
(
  set -e
  work=$(mktemp -d)
  export OMNIGRAPH_HOME="$work/operator"
  graph="$work/capture.omni"
  omnigraph init --schema schema.pg "$graph"
  omnigraph mutate record_hypothesis --target "$graph" --query queries/hypotheses.gq --params '{"slug":"fifo-capacity","statement":"Starting empty on the same sequence of page requests, FIFO never incurs more page faults with four frames than with three."}'
  omnigraph mutate record_experiment --target "$graph" --query queries/experiments.gq --params '{"slug":"mixed","question":"How does adding a fourth frame change FIFO page faults on a trace that visits five distinct pages?"}'
  omnigraph mutate test_hypothesis --target "$graph" --query queries/hypotheses.gq --params '{"experiment":"mixed","hypothesis":"fifo-capacity"}'
  omnigraph query artifact_by_uri --target "$graph" --query queries/experiments.gq --params '{"uri":"archive/mixed.csv"}'
  omnigraph mutate record_artifact --target "$graph" --query queries/experiments.gq --params '{"slug":"mixed-v1","uri":"archive/mixed.csv"}'
  omnigraph mutate record_observation --target "$graph" --query queries/experiments.gq --params '{"slug":"transcription","experiment":"mixed","artifact":"mixed-v1","locator":"row=3","finding":"FIFO had 1 page fault with 4 frames."}'
  omnigraph mutate record_measurement --target "$graph" --query queries/experiments.gq --params '{"observation":"transcription","quantity":"page faults","value":1,"unit":"count"}'
  omnigraph mutate record_claim --target "$graph" --query queries/evidence.gq --params '{"slug":"under-two","statement":"Four frames kept the count below two on the mixed trace.","observation":"transcription"}'
  omnigraph mutate correct_observation --target "$graph" --query queries/experiments.gq --params '{"slug":"mixed-4","previous":"transcription","experiment":"mixed","artifact":"mixed-v1","locator":"row=3","finding":"FIFO had 10 page faults with 4 frames.","reason":"The transcription dropped the final zero."}'
  omnigraph mutate record_measurement --target "$graph" --query queries/experiments.gq --params '{"observation":"mixed-4","quantity":"page faults","value":10,"unit":"count"}'
  omnigraph query citations_with_corrections --target "$graph" --query queries/evidence.gq --params '{"experiment":"mixed"}'
  omnigraph mutate revise_claim --target "$graph" --query queries/evidence.gq --params '{"slug":"above-two","previous":"under-two","statement":"Four frames exceeded the two-fault threshold on the mixed trace.","observation":"mixed-4","reason":"Rechecked the count in row 3."}'
  omnigraph query claim_revisions --target "$graph" --query queries/evidence.gq --params '{"claim":"under-two"}'
  omnigraph query evidence --target "$graph" --query queries/evidence.gq --params '{"claim":"under-two"}'
  omnigraph query evidence --target "$graph" --query queries/evidence.gq --params '{"claim":"above-two"}'
)
```

The old claim still cites the transcription. Its successor cites the
corrected reading and starts without a review. For a longer chain, follow
`corrections` until there is no successor. `citations_with_corrections`
reports each cited finding and its direct replacement.

## Writing the same record from different sources

- Reuse an assigned study, source or person ID. A label alone cannot
  identify a person or merge two studies. If the source lacks stable IDs,
  agree on a namespace and mapping before independent writers start.
- Resolve an artifact by its exact revision URI with `artifact_by_uri`.
  For a new revision with no assigned ID, use that URI as the ID. Use
  stable locations without credentials or expiring download tokens.
- Match `observations` by experiment, artifact ID and locator. Reuse a
  verified ID. With no assigned ID or existing match, use the compact
  UTF-8 JSON array `["Observation",experiment,artifact,locator]` as the
  slug. Include the column or result slot if a row holds more than one
  finding. Resolve ambiguous matches before writing. Give a correction
  at the same location a new, explicit ID.
- Keep a numeric value, quantity and unit together. Omit the reading for
  a qualitative finding. Preserve limits with `lt`, `le`, `gt` or `ge`.
- Keyed inserts can replace existing values. Skip exact matches and stop
  on conflicting facts. A different interpretation gets its own claim.
  To amend an existing claim use `revise_claim` and cite every finding
  the new wording relies on. It inherits no citations.
- After an uncertain write, inspect the branch and its commit history
  before retrying. Check the wording, links and source revisions. If
  two writers used one ID for different facts, resolve the discrepancy
  with the source owner. Never overwrite the other proposal to force a merge.
