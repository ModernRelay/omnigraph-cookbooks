# Working in the Engineering Context Graph

Use graph `dev` to connect the engineering directory, technical decisions,
source control and operational evidence. Keep the backlog in the team’s
tracker. Read the [README](README.md) and [setup](../docs/local-setup.md).
Check the target, `omnigraph schema show`, `omnigraph queries list` and
`omnigraph access` for the intended graph and branch.

The [sample policy](policies/graph.policy.yaml) gives readers access to
the evidence and writers and admins permission to change and merge into
`main`. There is no restricted agent role. With writer access, propose
changes on a new branch and get a human review before merging. An actor
in a record identifies the source of a fact. It conveys no permissions.

## Prepare a change

1. Ask for a permanent source-qualified work ID. Resolve any display key
   in the tracker first. Use the [tracker handoff](../project-tracking/AGENTS.md#resolve-the-work-first)
   or encode the immutable ID from Linear, Jira or GitHub as
   `<source>:<workspace>:<kind>:<id>`. Preserve that `WorkItem.slug`
   even when the issue moves. An optional URL is a locator.
2. Read `work_components`, `work_specs`, `work_implementations` and
   `work_context`. The last query requires a service and owner. Check
   any missing code targets against `service_code` and `unowned_services`.
   Request a mapping when evidence is missing. Use `target_component`
   for planned scope and `record_pr_component` for an actual diff.
3. Check `decisions_for_component` and `unheld_invariants` against the
   actual design documents. An accepted replacement must identify the
   decision it supersedes and its own scope. `supersede_decision` alone
   only records the link. Keep the earlier decision for historical review.
4. Resolve service ownership separately from component maintenance,
   repository access and team membership. Use `service_callers` to plan
   tests and `service_dependencies` to identify upstream contracts.
   These are direct calls. Follow the next hop as needed and track visits.
5. Confirm the repository ID, change number, exact head revision and
   previous attempts at the Git host. Check `pr_checks` and `pr_dependencies`.
   A successful check on an older revision leaves the current one unverified.
   Running tests, pushing or posting a review needs separate approval.

## Verify delivery

| Question | Evidence to compare | When to stop |
|---|---|---|
| What was planned? | `release_plan` and `work_implementations` against `release_prs` | Release notes refer to a feature whose PR is open or absent. Return the discrepancy. |
| Which services might be affected? | `change_services`, service owners and direct callers | Today’s dependency map cannot reconstruct a past artifact. Ask for the build manifest. |
| What actually ran? | `change_rollouts`, `service_deployments` and the deployment source | Missing receipts, failure, rollback, a later attempt or conflicting manifests prevent a claim about the current running version. |
| Who could use it? | `flag_history` for the right service, flag, environment, audience and time | A setting for preview staff leaves customer availability unknown. Usage requires telemetry. |
| What caused an incident? | `service_incidents`, `incident_rollout`, `incident_root_cause` and the postmortem | Affected services and simultaneous deployments alone do not identify a cause. Check the investigation’s finding. |

Use `on_call` with an exact instant and time zone. A shift includes its
start and excludes its end. Compare `incident_services` with
`incident_responders` at the incident start. Check `incident_commanders`
separately. Never invent a start time for a date-only report. Confirm
missing, overlapping or invalid intervals with the scheduler.
Hand the incident lead the receipts and gaps. Check the live paging tool
before any authorized notification.

For a service transfer, confirm the old owner in `service_directory`.
Use `remove_service_owner` with that team, then `set_service_owner` with
the confirmed replacement on the same branch. Review membership, callers
and duty coverage separately.

## Propose a review note

In the [sample](seed.md#software-factory), review `pr-offline-queue`
against `rel-v1-5-0`. Check `pr_comments` first. If this finding already
exists, return its ID. Otherwise propose it on a fresh local branch.

```sh
omnigraph branch create review/offline-queue --from main --target local-writer --graph dev
omnigraph mutate add_review_note --target local-writer --graph dev --branch review/offline-queue \
  --params '{"slug":"review-301-v150","pr":"pr-offline-queue","actor":"agent:orion","at":"2026-07-10","body":"PR #301 is open and absent from v1.5.0."}'
omnigraph branch diff review/offline-queue --into main --target local-reader --graph dev
```

Expect one comment linked to the PR and its author. Reread `pr_comments`
on that branch. Give the reviewer the evidence, graph commit and merge
preview. The Git host, tracker and production environment are unaffected.

## Search and imports

- Resolve services, teams and actors by stable directory ID. Scope a PR,
  release or commit to its repository. Match a deployment to its source
  attempt ID and service. Keep each retry by the deployment system as a
  distinct attempt. Model a shared rollout as one attempt per service.
- Use the [stored writes](queries/) where available. The team supplies
  imports for directory membership, endpoint calls, CI receipts and flag
  observations. Preserve the original source references.
  Reject conflicting identities and check the branch head before writing.
- Replaying one source event must reuse its ID, endpoints and values.
  After an uncertain write inspect the branch and diff before retrying.
  Keyed inserts can replace data. Record corrections with the supporting
  source on a reviewed branch and keep the prior graph commit.
- Record manifest entries only from the build evidence. Run
  `manifest_discrepancies` for entries missing from the release list.
  An empty result does not establish that every build was imported.
- The [cluster configuration](cluster.yaml) leaves semantic search off.
  Check provider configuration, stored vectors, indexes and coverage
  before using it. Follow the installed Omnigraph skill for embeddings
  and maintenance. Use exact IDs and links for verification.
