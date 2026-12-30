# Agent operations guide

Start from the workflow ID, the decision you are helping with and the
source of the evidence. Use [local setup](../docs/local-setup.md) with
folder `agent-ops` and graph `agents`. Inspect the current catalog with
`omnigraph queries list --target local --graph agents` and check access
on the branch you intend to use.

## Choose the role

- Investigate as a reader. With `local-agent`, propose judgments or
  revisions on an unprotected branch. Leave publication to a reviewer.
- Use `local-executor` only for a trusted recorder. The [graph
  policy](policies/graph.policy.yaml) lets it change any data on any
  branch, including instructions on `main`. It cannot merge or delete
  branches. Check the commit actor separately from the agent ID in a run.
- A reviewer with `local-writer` can activate or reject a revision and
  merge the decision. An agent can also call the activation operation on
  an unprotected branch. An activation in a proposal is a reason to stop
  and check who made it.

## Try a proposal on the sample

The review of pull request 412 includes a request to rename a variable.
Find the cited event and check whether the existing instructions already
cover it. The following is a proposal for discussion on the
[fictional sample](seed.md). In a real review, check for a recurring
problem and prior rejected proposals before changing a prompt.

```sh
omnigraph query revision_history --target local-reader --graph agents --branch main --params '{"workflow":"wf-review-pr"}'
omnigraph query failure_spans --target local-reader --graph agents --branch main --params '{"workflow":"wf-review-pr"}'
omnigraph branch create review/naming --from main --target local-agent --graph agents
omnigraph mutate propose_revision --target local-agent --graph agents --branch review/naming --params '{"slug":"wf-review-pr-r3","workflow":"wf-review-pr","previous":"wf-review-pr-r2","agent":"agent-tuner","number":3,"instructions":"Review the diff for correctness and missing tests. Give every finding as path:line and the reason. Before posting, remove formatting and naming suggestions covered by the linter. Summarise the findings in one comment.","rationale":"The review of PR 412 still asked for a local variable rename.","now":"2026-11-24T07:10:00Z"}'
omnigraph mutate cite_evaluation --target local-agent --graph agents --branch review/naming --params '{"revision":"wf-review-pr-r3","evaluation":"wf-review-pr@pr-412/crit-review-no-style-nits"}'
omnigraph query revision_evidence --target local-reader --graph agents --branch review/naming --params '{"revision":"wf-review-pr-r3"}'
omnigraph query revision_instructions --target local-reader --graph agents --branch review/naming --params '{"revision":"wf-review-pr-r3"}'
omnigraph query active_revision --target local-reader --graph agents --branch main --params '{"workflow":"wf-review-pr"}'
```

A reader should find one cited judgment on the proposal, compare
revisions 2 and 3 and still see revision 2 active on `main`. Give the
reviewer the branch, revision and cited run IDs. Leave this example open.

## Record one attempt

1. Let the scheduler decide what is due and reserve the work. For a new
   start, require exactly one `active_revision` row with
   `workflow_status` set to `active`. If none is returned, check the
   workflow ID and `workflows_without_active_revision`. Read
   `workflow_skills` and `workflow_criteria` at the same snapshot.
2. Use the workflow and stable source attempt ID for the run slug.
   Pin `start_run` with `--if-commit` and the graph commit from the
   read. If the branch moved, read again. The write trusts the supplied
   revision. For a historical import, use the one the source actually ran.
3. Record an authorized outside action with `record_output` and its
   receipt. Resolve timeouts at the destination before retrying. A run
   record cannot prevent a duplicate comment, ticket or message.
4. Use `finish_run` and verify the status. Keep an uncertain outcome
   `unknown`. If an insert times out, check the ID and contents first.
   The required unkeyed links reject a repeated insert under the same
   slug. A separate execution gets a new attempt ID. `recent_runs`
   returns at most 50 rows, so check older attempts against the source.

## Bring in one session

First choose a completed run you can check with its owner. Map the source
account and session ID to a stable trace slug. Keep a subagent’s session
on the same run and record its parent and the call that started it.

- **Reference only.** Use `attach_trace` when events must stay in the
  source. Check the ID and URL with `run_traces`. A linked session can
  have no `trace_usage` row. A finished run with no session appears in
  `runs_without_trace`. Verify the run exists before interpreting an
  empty lookup.
- **Import events.** Redact sensitive content before loading. Use only
  events you are authorized to retain. Follow [the sample](seed.jsonl)
  for `TraceOfRun`, `TraceSpanOf`, `ToolResultFor`, `TraceSpawnedBy` and
  `SpawnedBySpan`. Derive each event slug from the trace and stable
  source position. Keep the original positions when omitting events.
  Load the session and its events together, with parents first or in the
  same batch. Do not also insert the session with `attach_trace`.
- **Verify.** Check `run_trace_tree` and `trace_spans` against the source.
  Confirm every result refers to an earlier call in the same session and
  every child belongs to the same run as its parent. The stored event
  read stops at 500. Consult the source for gaps. Count usage once per
  response, on its first event. Leave unreported values absent.

## Evaluate and decide

`runs_to_judge` finds completed successes and failures with a linked
session and no judgments yet. It misses partially judged runs. Compare
`workflow_criteria` with `run_evaluations` before calling a run complete.
When evidence is inaccessible, report the gap. Check any output against
its receipt. Two error events alone do not establish a retry.

Use `<run>/<criterion>` for a judgment. Agree on one verdict for that
pair. Check that the criterion belongs to the workflow and each cited
span belongs to the run. Record the verdict on a branch and use
`cite_span` to link the evidence. A human judgment uses
`record_human_evaluation`.

Read `failures_to_answer` and `revision_history`. Use
`<workflow>-r<number>` with the next free number. If proposals collide,
reconcile them before publishing. A revision carries the complete
instructions. A new goal or deliverable calls for a separate workflow.

Before activation, verify that the proposal replaces the current revision
of the same workflow. The two updates in `activate_revision` can match
independently. Inspect the diff, check the resulting active ID and run
`workflows_without_active_revision` and
`workflows_with_several_active_revisions`. Both should be empty. If
rejecting, use `reject_revision` with a reason and check that the old
revision remains active. Preview the merge. After publication, verify
the decision on `main` and check any runs recorded during review.

Compare matched inputs and the same criteria before attributing an
improvement to the instructions. Check the model and skills in the
source trace. The cookbook does not version skills or run experiments.
