# Working in the Engineering Context Graph

Use graph `dev` for the engineering organization and software lifecycle.
Read the [README](README.md) and [local setup](../docs/local-setup.md).
Confirm the target, inspect `omnigraph schema show` and
`omnigraph queries list`, then check `omnigraph access` on the intended
branch. Use the [sample](seed.md) for the first run.

The [policy](policies/graph.policy.yaml) lets writers and admins change
`main` and merge. Readers inspect evidence. There is no restricted agent
role. Propose edits on a fresh branch and leave publication to a human
reviewer. An actor in a record conveys no permissions. Graph review
cannot hold back a page, deployment, Git review or message. Check the
destination for earlier actions, draft first and get separate approval.

## Bring one real service

Start with one question a maintainer needs answered. Import one service,
its directory owner, a component, a change and the evidence for that
question on a branch. Compare the answer with the maintainer’s source
before expanding the import. Leave missing evidence visible.

- Agree on the source namespace, permanent IDs, role codes and receipt
  format before two agents import the same fact. Use the permanent Git
  host repository ID for a repo. Qualify change IDs, full lowercase commit
  hashes and release IDs by repository. `sourceRef` is a path or locator.
  Identify an endpoint by provider ID and fully qualified operation.
- Check the current branch head and values first. A keyed insert can
  replace facts. Reuse IDs and values on replay. Inspect the branch and
  diff after an uncertain write. Keep a new attempt or correction
  distinguishable from the earlier one.
- Use the [stored operations](queries/) where available. Your team
  imports directory membership, repositories, endpoint calls, designs,
  commit membership, CI runs, release lists, flags and incident sources.
  Preserve source revisions and check keys before loading reviewed batches.
  The [design notes](../docs/engineering-ontology.md) cover extensions.
- Record the graph commit, upstream revisions, open questions and next
  decision owner with each handoff. Report an empty result as missing
  evidence until source coverage is known. Keep a copy of any external
  action receipt in the system that performed it.

## Understand an unfamiliar system

1. Start with `service_directory` and `unowned_services`. For each owner,
   compare `subteams`, `team_members` and `team_roles`. Verify shifts with
   `on_call` at the requested instant. A shift includes its start and
   excludes its end. Check gaps and overlaps with the scheduler.
2. Read `service_code` before `component_repos` and
   `component_maintainers`. A missing repository can leave a component
   unmapped. Check `service_dependencies`, `decisions_for_component` and
   `component_lessons`. Return a map with the source of each assignment.
3. Ask the responsible team to confirm omissions. Use `register_service`
   and `link_service_code` for confirmed catalog facts. For a transfer,
   remove the exact prior team with `remove_service_owner` and use
   `set_service_owner` on the same branch. Check the directory again.
   Change offices with `record_team_role` or `end_team_role` independently.
   Validate intervals before `record_shift`.

## Prepare an implementation

Resolve the display key with the [tracker](../project-tracking/AGENTS.md#resolve-the-work-first)
or the team’s existing planning tool. Obtain the acceptance criteria,
assignee, dependencies and separate permanent issue and project IDs.
Use `<source>:<workspace>:<kind>:<id>` across renames. Check each ID with
`work_reference`. Only use `register_work` after confirming identity and
URL. A null URL clears an existing locator.

```sh
omnigraph query work_specs --target local-reader --graph dev \
  --params '{"refs":["tracker:meridian:issue:103","tracker:meridian:project:1"]}'
omnigraph query work_implementations --target local-reader --graph dev \
  --params '{"work":"tracker:meridian:issue:103"}'
```

1. Keep the returned work ID beside each spec. Project guidance alone
   cannot establish issue approval. Check `work_gates` and
   `work_capabilities` at their own scope. Use `capabilities_by_tier` and
   `prs_for_component` to find prior work. Search titles or names with
   `search_components`, `search_specs`, `search_decisions` and `search_prs`
   when IDs are missing. Confirm candidates with their source owners.
2. Read `work_components`, `component_specs` and `component_lessons`.
   Compare `work_mentions` with `work_implementations`. Keep a stable
   locator for each citation with `record_mention`. Only use
   `record_implementation` with evidence confirming the intended scope.
   Open implementation work can still be incomplete.
3. Verify the diff and discussion at the host. Use `create_pr` for a
   new source change, `target_component` for planned scope and
   `record_pr_component` for observed edits. Return a brief listing prior
   work to extend, acceptance tests and unresolved choices. Wait for the
   assignee to choose the approach.

## Assess a proposed change

- Start with planned components or those in the proposed diff. Inspect
  `component_consumers` and `component_services`. Compare `work_context`
  with the full list. It returns only targets with a service and owner.
  Check `unowned_services` and keep libraries without a service in scope.
- Match `service_callers` to the exact endpoint ID. Follow direct
  dependencies one hop at a time and track visited IDs. Use the
  [code graph](../code-graph/) for symbols at a known revision.
- Compare `component_invariants` with `invariant_specs` and
  `component_assumptions`. Give maintainers a list of affected contracts,
  reviewers, tests and uncovered dependencies. Where a design changes,
  propose `record_decision` with its component and use `supersede_decision`
  only for a confirmed replacement. An accepted replacement applies to
  its own components. Preserve the earlier decision for other consumers.

## Review an implementation

Resolve the current head in the Git host. Compare `pr_lookup`,
`pr_commits`, `prerequisite_prs` and `pr_dependencies`. Check the pinned
dependency and any workaround with `assumptions_for_blocker`. A shipped
upstream fix needs evidence of local adoption.

Compare `pr_gates` with the host’s required checks and `pr_checks` for
the full SHA. Use the revision the CI run actually tested. A missing
revision, earlier pass, pending retry or unexplained failure cannot clear
the change. Check the diff and relevant tests in the repository with
separate authorization. Confirm the current head again before approval.

### Propose a review note

For the sample PR, use the returned commit ID for the note and the full
SHA for CI. Check `review_notes` first. If the same finding exists,
return its ID. For a new finding on the untouched sample run the following.

```sh
omnigraph query pr_commits --target local-reader --graph dev --params '{"pr":"pr-offline-queue"}'
omnigraph query pr_checks --target local-reader --graph dev \
  --params '{"pr":"pr-offline-queue","sha":"cea33ab18697580ad99103812ab1585632793356"}'
omnigraph query review_notes --target local-reader --graph dev --params '{"pr":"pr-offline-queue"}'
omnigraph branch create review/offline-queue --from main --target local-writer --graph dev
omnigraph mutate add_review_note --target local-writer --graph dev --branch review/offline-queue \
  --params '{"slug":"review-301-v150","pr":"pr-offline-queue","commit":"commit-i9j0","actor":"agent:orion","at":"2026-07-10T10:00:00Z","body":"PR #301 is open. The v1.5.0 list omits it. No production manifest recorded."}'
omnigraph query review_notes --target local-reader --graph dev --branch review/offline-queue \
  --params '{"pr":"pr-offline-queue"}'
omnigraph query review_conflicts --target local-reader --graph dev --branch review/offline-queue
omnigraph branch diff review/offline-queue --into main --target local-reader --graph dev
omnigraph branch merge review/offline-queue --into main --dry-run --target local-writer --graph dev
```

Expect one finding linked to the PR, revision and author. Investigate
every conflict before merge. Pass the branch, commit and work IDs to a
second reader. They should recover the finding, compare `release_prs` and
recheck the revision without the first reader’s chat. Leave approval to
the reviewer. Nothing was posted to the Git host.

## Verify a release

1. Compare `release_plan` and `release_prs` with the implementations.
   Release prose and tag ancestry alone cannot establish list membership.
   Use `change_services` for current impact only.
2. Use `record_deployment` once per source attempt and service. Verify
   environment and outcome. Use `record_manifest_entry` only with the
   build manifest. Reconcile `manifest_discrepancies` with the build
   owner. An empty report cannot establish full import coverage.
3. Inspect `change_rollouts` and `service_deployments` for later attempts,
   failure and rollback. Check the live deployment system for current
   state. Compare `flag_history` by service, environment, audience and
   time. Resolve feature mappings with `flag_capabilities`. If observations
   conflict, retain both receipts and ask the provider.
4. Draft the claim each manifest supports and list missing evidence.
   The release lead decides what to announce. Usage needs telemetry.

## Investigate an incident

1. Compare `incident_services` and `incident_components` with
   `incident_responders` at onset. Check `incident_commanders` separately.
   For an authorized page verify the live scheduler first.
2. Compare `service_incidents` with `incident_rollout`,
   `deployment_initiators` and `incident_root_cause`. The last requires an
   implicated PR and a matching implicated commit. Check the postmortem
   before attributing cause. Explain uncertainty to the incident lead.
3. Verify `incident_time_conflicts` after import. Use `resolve_incident`
   only with a confirmed time at or after onset and any mitigation.
   Zero affected rows means reread. Never manufacture an event time.
4. Read `incident_decisions` and `learnings_for_incident`. After review
   propose `add_learning` with the incident and affected component.
   Confirm the finding appears in `component_lessons` so a future change
   starts with the investigation’s conclusion.
