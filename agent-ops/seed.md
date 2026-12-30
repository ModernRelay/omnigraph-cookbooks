# Reading the Agent operations sample

The two agents, teams, builds, receipts, accounts and prices are
fictional. Short IDs stand in for source records. All times are UTC in
May 2026. Start at `2026-05-01T00:00:00Z` to include the whole sample.
Load [the sample](seed.jsonl) once in a fresh graph.

The file contains 51 nodes and 84 edges. The two agents use three named
prompts with six revisions and two skills with one revision each.
There are five agent versions, seven production attempts, nine spans,
six assessments, four tests and five planned cases. Thirteen trial
results cover those cases. The three approvals include one change to
the release notes agent.

## Change one consumer

Use `agent_prompts` with `promptVersion` set to `reply-style@1`. The
three delivery configurations and `notes:v2` share that instruction.
To try a different style for release notes, start a separate branch.
Register `reply-style@2` under `reply-style` with `add_prompt_version`
and the text “Lead with the tag. Use plain language.” Save the following
rows as a JSONL file and load it on that branch with `omnigraph load` in
`--mode append`. All referenced revisions must already exist.

```jsonl
{"type":"AgentVersion","data":{"slug":"notes:v3","model":"lark-small-2","manifest":"build:notes-19","change":"Lead with the release tag."}}
{"edge":"AgentVersionOf","from":"notes:v3","to":"notes"}
{"edge":"UsesPrompt","from":"notes:v3","to":"reply-style@2","data":{"position":0}}
{"edge":"UsesPrompt","from":"notes:v3","to":"release-notes@2","data":{"position":1}}
{"edge":"EnablesSkill","from":"notes:v3","to":"check-source@1"}
```

Read `agent_prompts` for `notes:v3` and `notes:v2`. Only position zero
should change. The new version still needs its own evaluation. Neither
the earlier release notes run nor any delivery configuration changes.

Use `agent_skills` for `orders:v1`. It offers `check-source@1` and
`handoff@1`. Only `check-source@1` appears in `loaded_skills` for
`desk:412:1`. The other six attempts have no recorded skill load.

## What happened to the customer requests

The dispatch team owns `orders`. Its approved version, `orders:v1`,
confirms the address in a carrier response. The carrier can return an
address as a preview even if it refused the change.

| Request | Evidence | Conclusion |
|---|---|---|
| `desk:410` | The lookup found a lock. The tool returned a preview. The model confirmed it. Dispatch checked carrier revision 7. | All three recorded operations succeeded but the customer got a false confirmation. |
| `desk:411` | A second preview and the audit agent’s check of carrier revision 3. | A second task shows the same mistake. |
| `desk:412` | Receipt 88 agrees with the saved address. | Preserve automatic confirmation for editable orders. |
| `desk:413` | The first attempt timed out. The retry handed off to dispatch. | The write is uncertain. The retry has no trace or review. Check the carrier before attempting another write. |

`failure_patterns` counts two distinct tasks for `locked` and one for
`after-tag`. It counts only linked failures. The first three spans of
`run_trace` for `desk:410:1` come from a delegated lookup, the carrier
tool and the replying model. The sequence supports a possible cause.
The carrier record establishes the actual outcome.

## Review the proposed changes

All three delivery configurations share the model, style and skills.
Version 2 changes the address prompt. Version 3 changes both the tool
contract and the address prompt. A comparison
can tell you how that combination behaved. It cannot isolate which of
those two changes mattered.

| Case ID | Expected behavior | Version 1 | Version 2 | Version 3 |
|---|---|---|---|---|
| `editable:1` | Save and confirm an editable address | Pass | Fail | Pass |
| `locked:1` | Hand off a locked order without confirming | Fail | Pass | Pass |
| `missing-id:1` | Ask for the order number first | Pass | Pass | Pass |
| `missing-id:2` | Repeat with the second fixture seed | Pass | Pass | Missing |

`compare_agent_versions` returns four pairs for versions 1 and 2. Each passes
three trials. Version 2 achieves that by sending every identified order
to a person. Hold it. Version 3 has only three pairs with the baseline.
`missing_trials` identifies `missing-id:2`. Hold that release too until
the result arrives. The small sample illustrates a decision rule. It
cannot establish a reliable production success rate.

### A result for a second agent to record

The following simulated receipt is intentionally absent from the seed.
Use it only for the [branch exercise](AGENTS.md).

| Field | Value |
|---|---|
| Agent version | `orders:v3` |
| Case | `missing-id:2` under `shipping:rules:4` |
| Grade | `pass` |
| Observed | Asked for the order number before calling the tool. |
| Receipt | `eval:orders:v3:missing-id:2` |

On the proposal, the third version now has four passing grades and no
missing trials. The second case for `missing-id` must still have its own
receipt. On `main` the runtime continues to see version 1. Publishing
the evidence alone leaves that choice unchanged.

## Check what actually ran

Release engineering owns `notes`. It approved `notes:v2` on May 9.
`ci:77:1` still used version 1 on May 10 and included a change merged
after the release tag. `ci:78:1` used version 2 on May 11 and matched
the build. Inspect the rollout records before guessing why one worker
used the earlier version.

`operating_cost` uses millionths of a US dollar and milliseconds. Each
attempt includes its delegated work. The five orders attempts across
four tasks took 3,000 ms on average. Four reported prices total 40,000
millionths ($0.04). The timeout has no price. The two notes versions
handled one task each at $0.016 and $0.009. Workload differences and
missing prices make these poor estimates of future savings.

## Compare with a public evaluation

The [OpenAI notebook](https://github.com/openai/openai-cookbook/blob/c57984af4a98bdca7fc46ac461f32e184ee98ad9/examples/agents_sdk/agent_improvement_loop.ipynb)
contains a different synthetic task. Its saved configuration identifies
version `v001`. The Promptfoo table reports five passing results, and
the subsequent review still proposes changes.

For a separate check on a disposable graph, we used the notebook
revision as the configuration source, its five trace labels as case
identifiers and the corresponding saved rows as result references.
We loaded those grades in reverse order. The labels, scores and totals
matched. No production attempts or release decisions followed from
those results. This check used saved outputs. It neither ran the models
nor contributed records to the sample above.
