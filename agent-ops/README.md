# Agent operations

Use Omnigraph as the system of record for operating and improving AI
agents. Track which tasks agents complete correctly, where people have to
intervene and what the work costs. Agents can use that history to
investigate failures, turn them into regression tests and propose changes
to their own prompts, tools and models. The people accountable for the
work define success and decide which changes to release.

A customer correction often lives in a support ticket, the tool calls in
a trace and the prompt in a separate registry. Joining them by the
attempt that produced the answer lets a reviewing agent check the actual
outcome, reproduce the problem and test a fix. The next agent can pick
up that work without asking someone to reconstruct it from three tools.

To make this routine, have your scheduler start a review after a batch
of work or a user correction. Give the reviewer access to the evidence,
a test environment and a branch for proposed changes. After a release,
use the same process to check whether the problem recurs.

The [agent guide](AGENTS.md) walks through a release review. Your runtime
still executes the work, and your evaluation runner exercises proposed
changes in isolation.

## The data model

```mermaid
flowchart LR
  Agent -- Approved --> Version
  Run -- RanVersion --> Version
  Span -- InRun --> Run
  Feedback -- Reviews --> Run
  Feedback -- Illustrates --> Test
  Version -- Targets --> Test
  TestCase -- CaseOf --> Test
  Version -- Trial --> TestCase
```

**Run the service.** An `Agent` has a continuing job, an owner and a
standard for success. A `Version` pins its prompt, model and a build
manifest covering tools, routing and delegated work. Each approval
records a choice and its evidence. A rollback selects a previous version
again. A `Run` records the version the runtime actually used, even during
a partial rollout. Retrying the same task creates another attempt with
its own cost.

**Check the outcome.** A `Span` captures a relevant operation from the
trace. A `Feedback` record says whether the work met the goal and cites
evidence such as the resulting order or a human correction. Several
people or agents can assess the same run. Keep disagreements visible.

**Improve the system.** A `Test` states the behavior to protect and the
grading rule. Each `TestCase` supplies one fixed input or repetition.
A `Trial` records one version’s result on that case. Keeping the plan
separate exposes missing results even when both versions skipped a case.
The owner can retire a faulty case with a reason. The original grade
stays available for review. A replacement needs its own result.

## Branching and merging

An agent can draft a prompt change on one branch while another records
new production evidence on a second. Both start from the accepted
versions on `main`. The [policy](policies/graph.policy.yaml) lets
`act-agent` create and change unprotected branches. It cannot write to
`main`, merge or delete a branch. The runtime role, `act-executor`, can
read all of `main`, including candidates, and cannot read drafts on
other branches. It must use `approved_versions` to select a build.

A writer or administrator checks the diff and the three-way merge
preview. Two decisions with the same number for one agent conflict at
merge. Adding a test on one branch and a candidate on another can merge
cleanly. Check the combined plan for missing results before approving.

Merging a candidate makes it available for evaluation. A separate
`approve_version` decision on `main` tells the runtime which version to
use. The policy lets agents draft that decision on a branch, so verify
the owner’s approval before merging it. Check the runtime’s deployment
receipt to see when the change took effect.

## Agents and workflows

| Kind | Workflow | Assignment | Stored queries |
|---|---|---|---|
| Act | Set up an agent | Agree on an outcome with the owner. Register the configuration and check the prompt and build a worker would receive. | `define_agent`, `add_version`, `versions`, `approved_versions` |
| Capture | Account for production work | Match each attempt to the observed build. Record retries, costs and selected tool or subagent calls. | `production_runs`, `record_run`, `record_span`, `operating_cost` |
| Maintain | Check the work | Find unreviewed runs. Compare the response with the resulting state and cite any correction or uncertainty. | `awaiting_review`, `run_trace`, `record_feedback`, `feedback` |
| Maintain | Investigate recurring mistakes | Group reports by behavior. Check independent tasks and identify the first point where the agent could have acted differently. | `failure_patterns`, `test_evidence`, `run_trace`, `versions` |
| Act | Build a regression test | Agree on the expected behavior, preserve the examples and add a case that should still work after the fix. | `add_test`, `link_feedback`, `add_case`, `test_plan` |
| Maintain | Correct the test plan | Replace a faulty input, document why the old case was retired and check which versions need another evaluation. | `add_case`, `retire_case`, `missing_trials`, `trial_results` |
| Act | Test a change | Propose a version and name its intended effect. With permission, run both versions in the evaluation harness and attach each result. | `add_version`, `target_test`, `record_trial`, `trial_results` |
| Maintain | Review a release | Check coverage on both versions, inspect regressions and hand the owner the results and any unresolved risks. | `change_targets`, `missing_trials`, `compare_versions`, `trial_results` |
| Act | Release or roll back | Record the owner’s choice. After an authorized rollout, reconcile the runtime’s receipts and the versions serving real tasks. | `approval_history`, `approve_version`, `approved_versions`, `production_runs` |

To improve an agent that confirms changes to customer records, give a
reviewing agent the failed outcomes and access to the relevant traces.
It can check whether the tool saved the change or only returned a preview.
If the tool never reports which happened, a more emphatic prompt leaves
the agent guessing. The engineer can change the tool to return a receipt.

The reviewing agent can now propose instructions that require that
receipt, test an ordinary edit alongside a blocked one and leave the
comparison on its branch. A second agent can use the case IDs to find
the grader, inputs and receipts and verify both results. The owner
decides whether the change is worth any extra handoffs. Once a writer
publishes the decision, the next worker can read the approved configuration
directly and check subsequent user feedback for the same failure.

## Data sources

Omnigraph can replace a prompt registry, a spreadsheet of regression
cases and the release log. People and agents write those records directly.
A team that already serves prompts from another registry should choose
one place to publish each version and keep its immutable ID in the other.

| Source | What to keep and who connects it |
|---|---|
| Agent runtime and build system | The platform team supplies build references and attempt receipts. The runtime loads the approved configuration, runs the agent and reports what actually ran. |
| [Langfuse traces](https://langfuse.com/docs/observability/overview) or another trace store | The instrumentation owner maps trace and span IDs to attempts and selects redacted evidence. Retain full payloads and timing trees at the source. |
| Support desk, operational database or reviewer | The service owner links the user’s correction or the saved result to the attempt. A finished trace alone cannot establish success. |
| Evaluation runner | The evaluator maintains fixtures, pinned graders and individual results. [OpenAI’s worked example](https://developers.openai.com/cookbook/examples/agents_sdk/agent_improvement_loop) shows how to build tests from traces. [Podium](https://www.langchain.com/blog/customers-podium) describes using production feedback to compare models. |

Start with one agent and a batch of attempts you can check with the
service owner. Your team maintains the [instrumentation](https://langfuse.com/integrations)
and any synchronization. For a correction, keep the source revision,
link the new assessment to the same attempt and verify both records
before retrying an import. The cookbook includes no connectors, job
scheduler or deployment service.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which mistakes affected the most tasks in production? | `failure_patterns` |
| What did the agent see before it confirmed the address change? | `run_trace` |
| What did the new prompt fix and what did it break? | `compare_versions` |
| Which tests still need to run before release? | `missing_trials` |
| How much work did each version handle and what did it cost? | `operating_cost` |

## Sample data

Two fictional agents handle delivery changes and draft release notes.
The [sample](seed.md) covers five versions, seven production attempts,
eight trace spans, six reviews and 13 trial results across five cases.

- The delivery agent falsely confirmed two changes. The release notes
  agent included one unshipped change. On the first delivery request,
  the tool returned a preview without a receipt and the model reported
  success.
- The original and revised prompts each pass three of four cases.
  The revision fixes locked shipments but sends editable orders to a
  person. A third version passes three cases and still needs the second
  trial with a missing order number.
- Four delivery requests took five attempts. The four reported costs
  total $0.04. A timeout has no recorded price. Each version of the
  release notes agent handled one task, at $0.016 and $0.009 respectively.

## Run it

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Agent operations cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/agent-ops
```

For [local setup](../docs/local-setup.md), use graph `agents`. Follow
the [agent guide](AGENTS.md) to complete the missing trial on a branch
and verify that the runtime still sees the accepted version.
