# Working on agent operations

Use graph `agents`. Start with the [local setup](../docs/local-setup.md)
and the [policy](policies/graph.policy.yaml). Check the target, branch,
caller and [stored operations](queries/) against the live catalog. Each
graph represents one trust boundary. A reader can see drafts, too.

```sh
omnigraph access --target local-agent --graph agents --branch main
omnigraph queries list --target local-reader --graph agents
omnigraph query agents --target local-reader --graph agents --branch main
```

## Decide what needs attention

Start with `agents` for the owner and goal. Use `agent_versions` to
resolve a configuration and `approved_agent_versions` on `main` to see
what the runtime should use. A known agent can have no approval yet.

- **Recover the instructions.** Use the `agentVersion` from the approval
  for a new deployment or from `production_runs` for an earlier attempt.
  Pass only that ID to `agent_prompts` and `agent_skills`. Keep the
  prompt parts as separate system messages in ascending position. Preserve
  the exact text. Skills are optional. Stop on missing prompts, an
  unverifiable build or a missing resource. For deployment, check that
  all three reads returned the same graph commit. Restart if it changed.
- **Check a skill load.** Look for an explicit runtime event with the
  revision and span ID. Record the successful operation with `record_span`
  and link it with `record_skill_load`. Compare `loaded_skills` to the
  source. Availability, loading and following instructions are three
  different claims. A sampled trace can miss a load.
- **Account for actual work.** Ask the runtime for a small batch of
  finished attempts, including a retry. Map its stable task ID and
  attempt ID separately. Match `production_runs` to the runtime and
  compare `operating_cost` with the team’s bill for that batch. Use
  inclusive UTC finish times. Count each attempt once, including its
  delegated work. Missing prices leave the total incomplete.
- **Check a reported problem.** Find the attempt before interpreting an
  empty `run_trace`. Follow its trace reference to the authorized source.
  An absent span may reflect sampling. Verify the result against the
  saved state, user report or correction. Record the evidence, author,
  verdict and time with `record_feedback`. Keep conflicting assessments
  and escalate them to the owner. `awaiting_review` finds no assessment
  at all. `feedback` also shows uncertain outcomes.
- **Explain a pattern.** Read `failure_patterns` and `test_evidence`.
  These cover only feedback someone has linked to tests. Inspect the
  other failed reviews too. Distinguish a missing instruction from data
  or a tool the agent never had. Explain why your change could prevent
  a repeat and name a case it might break.

## Propose an improvement

Work on an unprotected branch as `act-agent`. Other contributors can
write there too. Read the diff again after a handoff. Start from an
agreed expectation, pin the grader and save a sanitized input. Link the
supporting reviews. Include ordinary successful work in the plan.

For a new job, use `define_agent` with the owner and success criterion.
Use `prompt_versions` and `skill_versions` to check existing revisions.
For a shared change, pass only `promptVersion` to `agent_prompts` or
`skillVersion` to `agent_skills` to find all consumers. Register new
content with `add_prompt_version` or `add_skill_version`. Keep the
stable name and give each revision its own globally scoped ID. Pin
supporting files to an immutable artifact. Never resolve a moving tag.

Give each changed configuration a new `AgentVersion`. For one prompt
and no skills use `add_agent_version`. For multiple prompts or any
skills, [append the whole configuration](seed.md#change-one-consumer)
in one batch on the proposal branch. Do not add pins to an existing
version. Use `target_test` before inspecting results. To isolate a
prompt change, keep the model, build, other prompts and skills fixed.

Only use an authorized, isolated evaluation runner. Check its run
history before starting a job. Record its receipt and observed behavior
for every version and case, including inconclusive results.

For example, investigate the two false confirmations in the sample.
Check the carrier responses before changing the prompt. Draft an
alternative that still lets the agent handle editable orders. Give the
next reviewer the new version ID, the relevant production reviews and
the missing trials. Stop there if you have no evaluation runner.

On the [fictional fixture](seed.md), act as the agent receiving the last
evaluation result. Verify the handoff there before recording it. Use a
fresh branch and stop before the mutation if the case already has a grade.

```sh
omnigraph branch create review/orders --from main --target local-agent --graph agents
omnigraph query missing_trials --target local-reader --graph agents --branch review/orders --params '{"agentVersion":"orders:v3"}'
omnigraph mutate record_trial --target local-agent --graph agents --branch review/orders --params '{"agentVersion":"orders:v3","case":"missing-id:2","grade":"pass","observed":"Asked for the order number before calling the tool.","receipt":"eval:orders:v3:missing-id:2"}'
omnigraph query compare_agent_versions --target local-reader --graph agents --branch review/orders --params '{"baseline":"orders:v1","candidate":"orders:v3"}'
omnigraph query approved_agent_versions --target local-executor --graph agents --branch main
omnigraph query agent_prompts --target local-executor --graph agents --branch main --params '{"agentVersion":"orders:v1"}'
omnigraph query agent_skills --target local-executor --graph agents --branch main --params '{"agentVersion":"orders:v1"}'
```

Return the branch and commit, the four paired results, any remaining
gaps and the current approved version. The exercise supplies a simulated
result. Never manufacture a receipt for real work.

## Keep independent writes compatible

- Namespace IDs by stable source and object ID. Match `record_run` to
  the version in the runtime receipt. Never infer it from today’s
  approval. A retried task keeps its task ID and gets a new run ID.
  For `record_span` include the source, trace and span IDs. Keep secrets,
  personal data and unredacted transcripts outside this graph.
- Scope feedback to the assessment ID. A correction is a new assessment
  with its own evidence and a reference to the earlier finding. Reuse
  a test only if its expectation and grader still apply. Give a changed
  rule a new test ID. Each input, setup or planned repetition gets a
  separate case ID shared by all compared versions.
- After a timeout, look up the original ID and compare the values and
  links. An identical record means the write landed. Stop on disagreement.
  `define_agent` can replace the goal and owner. A second insert for a
  run, agent version, prompt revision, skill revision, review or case
  through these operations violates the single parent rule. The graph
  rejects repeated grades and reused receipts.
  Inspect the original runner output if a grade is wrong. For a faulty
  input, add the corrected case and propose `retire_case` with the reason.
  Recheck both versions. Never retire a case just because a version fails.

## Hand off a release

1. Resolve both versions under the same agent. Read `test_plan` and
   `missing_trials` on both sides. A missing version also returns no
   missing trials. Hold on an empty plan, any gaps, inconclusive grades,
   unverified receipts or an unexplained regression. Compare all pairs
   and review the observed details in `trial_results`.
2. Check `conflicting_skills`, `invalid_skill_loads`, `invalid_feedback_links`,
   `invalid_targets`, `invalid_trials` and `invalid_approvals`. Each must
   be empty. Inspect the diff and merge preview. Raw writes can change
   existing pins or bodies. Reject those edits and check that each pin
   belongs to a new configuration. If either head changed, recheck the
   combined state. A clean merge can introduce an untested case.
   Inspect every retirement.
3. Only a writer or administrator can merge. Verify every proposed
   approval with the owner. A reviewer may merge the evidence alone,
   then use `approve_agent_version` with `--if-commit` on the reviewed head.
   Record the next sequence from `approval_history`, starting at one,
   the reviewer, UTC decision time, reason and frozen evidence reference.
   For rollback select the old version in a new decision.
4. Save the commit. As `act-executor` resolve the approved configuration
   on `main` as above. Deployment requires separate authority. Check
   rollout receipts before acting. Verify the build on subsequent runs.
   Reopen the investigation if the original failure returns.
