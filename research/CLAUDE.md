# Working with the Research graph

Use this record to answer a research question across experiments. Keep a
reported finding separate from the claim, the reviewer’s interpretation
and the decision someone made. Each can change independently.

## Before you start

- Confirm the hypothesis, expected studies, sources you may read and
  decision the researcher needs to make. If the list is incomplete, state
  what the review covers.
- For a shared deployment, use [local setup](../docs/local-setup.md) with
  folder and graph ID `research`. Check the target, branch, schema, access
  and `omnigraph queries list`. The [query files](queries/) define inputs.
- Under the [shipped policy](policies/graph.policy.yaml), an agent can
  read all studies, create branches and write any unprotected branch.
  Give concurrent proposals distinct branches. Writers and admins can
  publish to main. A person named in the data gains no permissions.

## Check the evidence

Start from the proposed explanation. Use `hypothesis_tests` to compare
recorded experiments with the expected list. A link can exist before
results arrive. Inspect each test’s `observations` and `measurements`.
Flag missing files and unresolved units before interpreting a difference.

Read `uncited_findings` for current observations that no claim cites.
Check the source location and the conditions of each experiment. A result
can be uncited and irrelevant. Compare with `evidence` for the prior claim
and `hypothesis_evidence` for each reviewer’s interpretation. Explain what
would change the conclusion.

**Try it offline.** Use an empty disposable graph with a separate
`OMNIGRAPH_HOME`. Initialize it from [schema.pg](schema.pg), append
[seed.jsonl](seed.jsonl) once and run the [featured reads](site.json)
with their listed parameters and local query files. Direct graphs have
no server roles. Check the [page requests and expected results](seed.md).
Both tests start empty. Find the counterexample to `fifo-capacity` and
explain why it leaves the narrower cycle comparison intact.

## Writing the same record from different sources

- Reuse assigned IDs for people, experiments and sources. Resolve ambiguous
  labels with the source owner. Agree on a namespace before two writers
  start independently.
- Look up an exact source revision with `artifact_by_uri`. For a new one
  without an assigned ID, use its immutable URI as the ID. Exclude secrets
  and expiring tokens. A new export gets a new URI.
- Match an observation by experiment, artifact revision and locator.
  Include the column or result slot if several findings share a row.
  Reuse a verified ID. Otherwise, for a new finding with no assigned ID,
  use the compact UTF-8 JSON tuple
  `["Observation",experiment,artifact,locator]`. Resolve multiple matches
  before writing. A correction at the same location needs a fresh ID.
- Keep observation time separate from when the source became available.
  Leave unknown times absent. Availability cannot prove who read a file.
- A qualitative observation needs no reading. Keep quantity, value, unit,
  any bound and reported uncertainty together. Preserve the original unit.
  The schema rejects negative standard uncertainty. Leave it absent when
  the source gives none.
- Keyed writes can overwrite properties. Skip exact matches. Preserve
  populated fields when a later source omits them. Stop on contradictory
  values or an uncertain write and inspect the branch and commit history.

## Propose a counterexample

On a new branch, use `omnigraph mutate record_claim` with a fresh ID,
a statement limited to the tested conditions and the first supporting
observation. Add other findings with `cite_observation`. Use the live
catalog for parameter names. Verify the complete set with `evidence`.

For the sample, cite `mixed-3` and `mixed-4` together. Adding a frame
increased faults on this trace. Leave `cycle-improvement` and its reviews
intact. A second reader should recover both rows from the new claim ID.
The branch should have no remaining uncited findings for this hypothesis.
There is no verdict on the new claim until a reviewer supplies one.

## Review a change

Inspect the diff and merge preview. Check both branches for new reviews
and compare the actual citations with the proposed wording. Reuse a claim
ID across proposals only for the same statement and evidence. A merge
can combine different citation sets under one ID. Stop if either branch
moves or a proposal changes a reviewed claim in place. A writer checks
the new state after merging.

- **A source was corrected.** Use `correct_observation` with the reason,
  exact source and locator. Add any replacement reading. Old citations
  stay on the original. Follow `corrections` through later replacements.
- **A conclusion changed.** Use `revise_claim` and supply every citation
  again. A revision inherits no verdict. A competing interpretation of
  the same evidence can stand as a separate claim.

## Record the review and brief the owner

Keep the exact wording, evidence and graph commit the reviewer checked.
For a live review, condition `record_review` on that commit with
`--if-commit`. Save the receipt and check `reviews` and `evidence` at
the resulting snapshot. For an imported review, the original notes
establish what the reviewer saw. Record checklist answers only when
documented, with the checklist revision.

Use `interpret_evidence` for the reviewer’s stance toward a hypothesis.
A reviewer can accept a finding yet consider its broader implications
inconclusive. Use `record_decision` only after the owner decides, with
the review that informed the choice.

**Try a handoff.** Compare `affected_decisions` for `mixed-4` with
`hypothesis_decisions` for `fifo-capacity`. The new result challenges the
earlier choice even though it arrived later. Draft a note with both
traces and the decision to revisit. Check the destination for earlier
messages and get approval before sending. Delivery stays outside the graph.
