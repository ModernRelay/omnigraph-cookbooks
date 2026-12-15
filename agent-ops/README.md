# Agent operations: improving agents from their traces

Trace analysis for the agents you run in production, where every span is tied to the prompt revision that produced it, so you can see why agents fail and whether a change fixed it. It holds each run with the instructions it used and every agent session it left, subagents included, as messages, tool calls and results you can query across runs. A judging agent cites the spans behind each verdict, a tuning agent proposes new instructions from them, and a person reviews each proposal on a branch before agents run it.

Most teams keep traces in a tracing tool, prompts in code and judgments in a
spreadsheet or an annotation queue. Working out why an agent keeps failing, and
whether the last prompt change stopped it, means reading sessions one at a time
and joining the rest by hand. This cookbook sets Omnigraph up as the one
place where agents read what to run and write down what happened, down to the
tool call.

- **Traces you can query.** Every message, tool call and result of every
  session is a span, so "which tool fails most under the new instructions" is
  one read across all runs, not an afternoon in a trace viewer.
- **Fixes from evidence.** Judgments cite the spans they rest on, a tuning
  agent proposes new instructions from those spans, and nothing reaches the
  agents until a person merges it.
- **Subagents included.** A subagent's session is linked to the session and
  the tool call that started it, so failures and cost are read per kind of
  agent as well as per run.

> If you are an agent: the commands, roles and workflows are in
> [AGENTS.md](AGENTS.md). Read that file before running anything.

## The data model

```mermaid
graph LR
  Revision -- revision of --> Workflow
  Revision -- written from --> Revision
  Revision -- proposed by --> Agent
  Revision -- cites --> Evaluation
  Trigger -- starts --> Workflow
  Workflow -- judged by --> Criterion
  Workflow -- uses --> Skill
  Agent -- holds --> Skill
  Run -- ran --> Revision
  Run -- executed by --> Agent
  Run -- triggered by --> Trigger
  Run -- loaded --> Skill
  Run -- retry of --> Run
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

| Area | Types | Holds |
|---|---|---|
| Who and how | `Agent`, `Skill` | The agents that run, judge and tune work, and the procedures they load |
| The job | `Workflow`, `Revision`, `Trigger`, `Criterion` | What a job is for, its instructions over time, what makes it due and what a good run does |
| What happened | `Run`, `Trace`, `TraceSpan`, `Output`, `Evaluation` | Each attempt, every agent session it left and each event in it, what it did in other tools and how it was judged |

- **The goal is the workflow; the prompt is the revision.** A `Workflow` holds
  what the job is for. Its instructions live on a `Revision`, and exactly one
  revision is active. A run reaches its workflow through the revision it ran,
  so every comparison of prompts is a read over runs and their traces.
- **A span is one event, copied from the trace.** A `TraceSpan` is a message,
  a thinking block, a tool call or a tool result, with its tool name, text,
  error flag, exit code, duration, model, tokens and cost where the harness
  reports them. A result links to the call it answers.
- **A run is a tree of sessions.** A subagent's session is a `Trace` of the
  same run, linked to the session that started it and to the exact tool call
  that did. Tokens, cost and tool counts are summed from spans when you read
  them, so no total can disagree with the events.
- **A judgment points at its evidence.** An `Evaluation` cites the spans its
  verdict rests on. A tuning agent reads those spans across failures instead
  of whole sessions.
- **Records are written once.** Starting a run for an occurrence that already
  has one, loading a trace twice, proposing a revision number that exists or
  judging a run twice against the same criterion is refused and changes
  nothing.

## Branching and merging

Agents read the instructions on `main`. A change to them is made on a branch,
and agents run it once a person merges.

- **A proposed revision is a branch.** The tuning agent writes a new revision
  and the judgments it answers on its own branch. A person reads the change
  beside the instructions it replaces and the spans it cites, activates or
  rejects it there, and merges. A rejected revision is merged too, so its
  reason stays on record and the same idea is not proposed again.
- **Judgments wait for review.** The judging agent writes evaluations and
  their cited spans on a branch, so a person can check a batch before it
  counts.
- **Runs and traces go straight to `main`.** Starting a run claims an
  occurrence, and the next dispatcher has to see that claim at once. The
  executor role writes runs, traces and outputs on `main`; it cannot merge.
- **`main` keeps moving while a proposal waits.** Runs and traces land on
  `main` the whole time a branch is open. The merge is three-way, so it brings
  in the new revision without losing the runs recorded since.

## Agents and workflows

Agents run, judge and tune the work from its traces; people decide which
instructions agents run.

| Kind | Workflow | What it does | Stored queries |
|---|---|---|---|
| Capture | Record a run | The executor claims an occurrence, then records its result, the window it read and what it did in other tools | `start_run`, `finish_run`, `record_output` |
| Capture | Load traces | Loads each agent session of a run, subagents included, with its spans and the calls that spawned them, from Claude Code, Codex or LangSmith | `run_traces`, `run_trace_tree`, `runs_without_trace` |
| Capture | Human feedback | A person judges a run against a criterion and points at the span, as in an annotation queue | `record_human_evaluation`, `cite_span` |
| Maintain | Judge runs | Reads each finished run's spans and records a verdict for every criterion, citing the spans it rests on | `runs_to_judge`, `trace_spans`, `record_evaluation`, `cite_span` |
| Maintain | Find failure patterns | Reads which tools fail, which sessions retry a failing call, which kind of agent the failed judgments point at, and where an error message appears | `tool_failures`, `failing_sessions`, `failures_by_agent_type`, `span_search` |
| Maintain | Propose a revision | Reads the spans behind the failures no revision answers and what was rejected before, and proposes new instructions citing them | `failure_spans`, `failures_to_answer`, `revision_history`, `propose_revision` |
| Maintain | Check a change | Compares revisions on their own runs: verdicts, the tools agents called, and cost per kind of agent | `revision_scorecard`, `tool_usage`, `revision_cost`, `agent_type_cost` |
| Maintain | Close stuck runs | Finds runs whose agent stopped without closing them and marks them unknown | `stuck_runs`, `finish_run` |
| Act | Dispatch due work | Picks the workflows a schedule makes due, loads their instructions and skills, and runs them | `due_workflows`, `active_revision`, `workflow_skills`, `start_run` |
| Act | Review queue | Tells the owner which proposed revisions wait for a decision, with their evidence | `proposed_revisions`, `revision_evidence`, `revision_instructions` |
| Act | Failure alert | Posts the runs that failed and the sessions stuck retrying a tool since the last alert | `failed_runs`, `failing_sessions`, `record_output` |
| Act | Weekly report | Posts verdicts by revision, tool failures and cost per kind of agent to the team's channel | `workflow_scorecard`, `tool_failures`, `agent_type_cost`, `record_output` |

Every workflow follows the same loop:

1. A trigger makes it due, an event arrives, or a person asks.
2. The agent reads the active revision, the skills it names and its criteria.
3. It claims the occurrence with `start_run`, does the work and records each
   action outside the record as an `Output` as soon as it is taken.
4. It closes the run, and its sessions load as traces: one batch per session,
   with its spans and the call that spawned it.
5. Judging and tuning agents read the spans, write to a branch, and a person
   merges.

- **An agent cannot change what agents run.** The tuning and judging agent
  writes only on branches and cannot merge. Activating a revision is a
  person's step on the branch before the merge.
- **The record does not hold back what a run does outside it.** A review
  comment, a message or a pull request is sent by the agent's own tools, and
  the policy cannot stop it. Keep those workflows to commenting and notifying.
  An `Output` with the link shows the action was taken, and `output_at` finds
  it before the same thing is done twice.
- **The executor's reach is a practice.** The executor role writes `main` so
  that its claims count at once. Nothing in the policy limits it to runs and
  traces; every commit records its actor, and a workflow or revision change by
  the executor is a defect to look for.
- **Bring your own agent.** Claude Code, Codex or a LangGraph service connects
  through the CLI or `omnigraph mcp`, with its own target per role. The
  cookbook ships no skill of its own; the workflows' skills live in the record.

## Data sources

The record connects the tools a team already runs agents with; each tool stays
the authority for its own data, and the record keeps a copy of each trace's
events to query.

| Source | Examples | Feeds |
|---|---|---|
| Agent harnesses | Claude Code, Codex, Cursor, Antigravity | `Trace`, `TraceSpan`, `Run` |
| Tracing and evaluation tools | LangSmith, Langfuse, Braintrust, Arize Phoenix | `Trace`, `TraceSpan`, `Evaluation` |
| OpenTelemetry GenAI traces | Agent and tool spans from an OpenTelemetry collector | `TraceSpan` |
| Agent frameworks | LangGraph, OpenAI Agents SDK, Claude Agent SDK | `Run`, `Trace`, `TraceSpan` |
| Code hosting | GitHub, GitLab | `Trigger`, `Output` |
| Chat and help desks | Slack, Zendesk, Intercom | `Trigger`, `Output` |
| Skill libraries | Agent Skills folders in a repository | `Skill` |

The cookbook has no connectors. An importer of your own maps a harness's
session files or a tracing tool's export to spans and loads each session as one
batch on `main`; `attach_trace` links a session without its spans when they
stay in the tracing tool. Redact secrets before a trace is loaded: its text is
copied into the record.

## Questions you can ask

Nobody reads sessions one by one or keeps a scorecard by hand for these; each
is read from the runs and their spans.

| Question | Stored query |
|---|---|
| Did the last change to its instructions make a workflow better? | `revision_scorecard` |
| Which criteria does each workflow fail under its current instructions? | `criterion_failures` |
| Which tools fail most, and under which instructions? | `tool_failures` |
| What does each kind of agent cost, subagents included? | `agent_type_cost` |
| Which agent sessions keep retrying a tool that fails? | `failing_sessions` |

## Sample data

Harbor Labs, an invented engineering team, runs four agents on six workflows:
pull request review, bug reproduction, hourly support triage, daily judging,
weekly tuning and a weekly report. The seed holds 27 runs from 20 October to
23 November 2026 with 39 traced sessions, 14 of them subagents, made of 376
spans, plus 21 outputs and 31 evaluations that cite 32 spans. Bug reproduction
runs in a reproducer subagent, the judge fans out one subagent per run, and the
support desk hands each batch to a classifier. On a fresh load, the questions
above return:

- Pull request review, revision 1: 5 failing and 7 passing judgments over 6
  runs. Revision 2: 1 failing and 7 passing over 4 runs.
- Four criteria fail under the active revisions, once each: no style nits
  (pull request review), the failing script and the version (bug
  reproduction), and routing to the owner (support triage).
- Two tools fail: `Bash` twice in one run of review revision 1, where the
  tests could not import a fixture, and once in bug reproduction, a checkout
  of a tag that had not been fetched.
- The run-judge subagents cost $2.52 over 6 sessions, more than the judge's
  own sessions ($0.64); the reproducer subagents cost $1.71 beside $1.18 for
  the reproduction sessions that started them.
- One session retried a failing tool: the review of pull request 403, two
  failed test runs.

[seed.md](seed.md) describes it and what each stored read returns on it.

## Run it

Paste this prompt into a coding agent such as Claude Code or Codex:

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the agent-ops cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/agent-ops
```

To do it by hand, follow the shared [local setup](../docs/local-setup.md)
using folder `agent-ops` and Graph ID `agents`. [AGENTS.md](AGENTS.md) has the
exact command for each question and workflow on this page.
