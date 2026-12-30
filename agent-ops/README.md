# Agent operations

Engineering teams use agent traces and evaluations to decide which
instructions to run next. In Omnigraph, an agent can trace a failed
review back to a tool call, check which instructions were in use and
propose a revision with the evidence attached. A reviewer can inspect
that evidence, publish the instructions and compare later runs.

Keep the approved instructions and judgments in Omnigraph if you want
agents to read and update them directly. Your existing scheduler starts
the work. The software running each agent records what happened. You can
link to those sessions or import selected events for analysis.

- **Investigate a failure.** Follow a run into the sessions it started.
  Check the input, tool result and final output before deciding whether
  the instructions, environment or tool need attention.
- **Review a proposed fix.** Compare the exact wording with the previous
  revision and see which judgments the change addresses.
- **Check the outcome.** Compare verdicts, tool failures and reported
  cost. Check which runs have comparable inputs and complete evidence.

> Read [AGENTS.md](AGENTS.md) for the roles, import rules and a proposal
> you can try on the sample.

## The data model

```mermaid
graph LR
  Revision -- revision of --> Workflow
  Revision -- written from --> Revision
  Revision -- proposed by --> Agent
  Revision -- cites --> Evaluation
  Workflow -- judged by --> Criterion
  Workflow -- uses --> Skill
  Run -- ran --> Revision
  Run -- executed by --> Agent
  Trace -- session of --> Run
  Trace -- spawned by --> Trace
  Trace -- started by call --> TraceSpan
  TraceSpan -- event of --> Trace
  TraceSpan -- result for --> TraceSpan
  Output -- action of --> Run
  Evaluation -- judges --> Run
  Evaluation -- against --> Criterion
  Evaluation -- cites --> TraceSpan
  Evaluation -- by --> Agent
```

| Job | Types | What to keep |
|---|---|---|
| Define the work | `Workflow`, `Revision`, `Skill`, `Criterion` | The outcome and acceptance criteria, the instructions at each revision and the procedures available to the agent. |
| Record an attempt | `Agent`, `Run`, `Output` | Who ran which instructions and what the outside system says happened. |
| Inspect a session | `Trace`, `TraceSpan` | A session reference and any imported events. A result links to its call. A subagent session links to its parent and the call that started it. |
| Review the outcome | `Evaluation` | A verdict on one criterion for one run. A reviewer can follow citations to individual events. |

A new attempt gets a new run ID, even on the same input. Every run points
to the revision it used. Activating new instructions leaves that history
intact. Skills and criteria can change in place. Preserve the source
versions used for any comparison that depends on them.

A session reference establishes where to look. Calculating cost or
counting errors requires imported events. Missing usage data leaves the
total uncertain. A session with no events contributes no usage row.

## Branching and merging

A judging or tuning agent proposes changes on an unprotected branch.
A reviewer checks the original run, the cited events and the wording,
then activates or rejects the revision on that branch. Merge the
decision and its reason so later agents can see what was tried.

- The proposal role (`act-agent`) cannot write to `main`, merge or delete
  branches. It can call any stored mutation on an unprotected branch.
  Check who made each change before accepting it.
- A writer or admin can merge. Preview the combined record while new
  runs continue to arrive on `main`. Verify that each active workflow
  has exactly one active revision and that intervening runs are present.
- The executor (`act-executor`) can write directly to **any branch**,
  including `main`, and cannot merge. Its grant also permits changes to
  instructions. Use it only for trusted recording and ingestion. If
  your team requires enforced review of every prompt change, narrow
  that access before adoption.

## Agents and workflows

| Kind | Workflow | Assignment | Stored queries |
|---|---|---|---|
| Capture | Start and finish a run | Verify the workflow is active. Record the exact revision and attempt ID. Check the outcome in the execution system. | `active_revision`, `start_run`, `finish_run`, `recent_runs` |
| Capture | Account for sessions | Link external sessions or import their events. Check for missing sessions and reconstruct the calls that started subagents. | `attach_trace`, `run_traces`, `run_trace_tree`, `runs_without_trace` |
| Capture | Evaluate a run | Check each criterion against the output. Record a human or agent verdict and cite the events that justify it. | `runs_to_judge`, `record_human_evaluation`, `record_evaluation`, `cite_span` |
| Maintain | Investigate errors | Find sessions with several errors. Check which calls failed and whether the agent retried the same operation. | `tool_failures`, `failing_sessions`, `trace_spans`, `span_search` |
| Maintain | Propose instructions | Find an unanswered failure, read earlier decisions and link the proposal to the judgments it addresses. | `failures_to_answer`, `revision_history`, `propose_revision`, `cite_evaluation` |
| Maintain | Compare revisions | Compare verdicts, tool use and costs. Check for missing sessions and different case mixes. | `revision_scorecard`, `tool_usage`, `revision_cost`, `trace_usage` |
| Act | Decide a proposal | A reviewer checks the change and evidence, then accepts or rejects it with a reason. | `revision_instructions`, `revision_evidence`, `activate_revision`, `reject_revision` |
| Act | Report a failure | Prepare a report for the owner. Check the destination for a previous message before an authorized send. Record the receipt. | `failed_runs`, `run_outputs`, `record_output` |

For a review agent that keeps raising style issues, give the tuning agent
the workflow ID. Have it read `failure_spans` and compare the findings
with the current instructions. If the rule already exists, check the
examples and tool output before changing it. A person reviews the diff
and the evidence. After publication a fresh agent reads `active_revision`
on the main branch and records which revision it actually ran.

## Data sources

| Source | What to bring into Omnigraph | What stays with the source |
|---|---|---|
| Claude Code, Codex or another agent runtime | Attempt IDs, sessions, parent calls and permitted events | Execution, credentials and the original session |
| Langfuse, LangSmith or an OpenTelemetry collector | Session references or selected events with timestamps, model and reported usage | Collection, live inspection and retention |
| Prompt repository or registry | Approved instructions, criteria and earlier review decisions | Keep one place responsible for the current revision. Teams using a separate registry supply the mapping and reconciliation. |
| GitHub, a help desk or a messaging service | Permalinks and receipts for actions taken | Permissions, delivery and the actual effect |

Supply your own importer and scheduler. The cookbook includes no live
collector, automatic sync, job dispatch or delivery guarantees. Redact
sensitive material before import. Everyone with read access can see
imported text. Leave restricted sessions in their source system.

## Questions you can ask

| Question | Stored query |
|---|---|
| How did review verdicts differ between prompt revisions? | `revision_scorecard` |
| Which criteria have failed or partial judgments under active instructions? | `criterion_failures` |
| Which tools fail most, and under which instructions? | `tool_failures` |
| What does each kind of agent cost, subagents included? | `agent_type_cost` |
| Which sessions recorded at least two errors? | `failing_sessions` |

## Sample data

Harbor Labs is fictional. Four agents work across six workflows. The
sample contains 27 runs, 39 sessions including 14 subagent sessions,
376 events, 21 outputs and 31 evaluations.

- **Revision comparison.** Pull request review has 5 failing and 7
  passing judgments over 6 judged runs on revision 1. Revision 2 has
  1 failing and 7 passing judgments over 4 judged runs. The runs covered
  different pull requests. The counts alone cannot establish that the
  prompt caused an improvement.
- **Criteria.** Four criteria each have one failed or partial judgment
  under active instructions. They concern style, a failing script,
  version identification and correct routing.
- **Tool errors.** Both groups involve Bash. Review revision 1 has two
  failures in one run. Bug reproduction revision 1 has one failure.
- **Cost.** Six judging subagent sessions account for $2.52, alongside
  $0.64 for the parent sessions. Four reproducer sessions account for
  $1.71, alongside $1.18 for their parents.
- **Repeated errors.** The session reviewing pull request 403 has two.
  Its tool results show both test attempts hit the same missing fixture.

[seed.md](seed.md) gives the records and expected results. The checker
also exercises a separate retry, a session kept in another tool and a
revision decision while new work arrives.

## Run it

Paste this prompt into a coding agent such as Claude Code or Codex.

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the agent-ops cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/agent-ops
```

For manual setup, follow [local setup](../docs/local-setup.md) with
folder `agent-ops` and graph `agents`. Then try the review in
[AGENTS.md](AGENTS.md).
