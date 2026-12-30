# Meridian’s engineering organization

Meridian makes a collaborative editor. The [sample](seed.jsonl) has
102 records and 194 links. The company, people, service map, commits,
builds, flags and incident are fictional. Receipt strings are examples
of evidence locators. They do not point at live systems.

Use the [featured parameters](site.json) on the original sample.
The [project tracker](../project-tracking/seed.md) is optional. Each graph
can run on its own. Both samples use the same source IDs for work.

## Directory and dependencies

- `subteams` for `team-engineering` returns Collaboration, Editor and
  Platform. Ravi belongs to Collaboration and Platform. `team_roles`
  shows him as both manager and tech lead for Collaboration. Ending one
  role leaves the other and his memberships intact.
- `service_directory` returns four services. Collaboration owns Documents
  and Presence. Platform owns API gateway and Identity. `unowned_services`
  returns Billing. Its contact is still unknown.
- `service_callers` for `svc-documents` returns API gateway and Presence.
  Both use `GET /documents/{id}`. `service_dependencies` for API gateway
  also includes Identity and Presence.
- `on_call` for Documents at 07:59:59 UTC on July 10, 2026 returns Ravi
  Menon. At 08:00:00 it returns Tomas Alvarez, with `schedule/218`.
  At 16:00 Mei Lin takes over. Coverage after 23:00 is unknown.
- `service_code` for Documents names sync-core and storage.
  `component_repos` locates sync-core in `repo-meridian`.
  `decisions_for_component` for `cmp-sync-core` returns the accepted
  RGA-based CRDT choice. It supersedes the earlier CRDT decision.

## Software Factory

### Prepare the offline queue

Ravi delegated SYNC-42 to Orion. The tracker requires offline replay to
converge without data loss across three-way partitions. Give the agent
the issue ID `tracker:meridian:issue:103` and its project ID
`tracker:meridian:project:1`.

1. Run `work_specs` on the issue alone. There are no rows. With both IDs
   the approved offline editing RFC v2.1 appears under the project.
   `work_components` gives sync-core. Its `component_specs` also includes
   the document model v3.0.
2. Check `work_mentions` and `work_implementations`. Two entries cite
   merged PR #241. It is a prerequisite. Only open PR #301 implements
   this issue. Inspect that diff before starting another implementation.
3. `work_context` gives Documents and `#collaboration`.
   `component_consumers` names API gateway and Presence. Compare their
   use of the library with their calls to the Documents API.
   `component_maintainers` identifies Ravi as a reviewer.
4. `component_invariants` lists convergence as holding and the
   single-writer rule as violated. `invariant_specs` links the latter to
   the document model. `component_assumptions` and `component_lessons`
   describe the failed expectation about tombstone collection. Include
   partition tests and cleanup behavior in the review plan.

### Hand off a review

Follow the [review procedure](AGENTS.md#propose-a-review-note) on a branch.
The recorded revision of `pr-offline-queue` has a passing check.
`pr_dependencies` still shows an open library dependency. The fictional
sample has no Git host to confirm that this revision is still the head.
Give the next reader just the branch, work IDs and assignment. They can
recover the exact SHA, finding and author with `review_notes`, then use
the release records to check the finding independently.

### Verify the launch notes

Resolve the other issue keys in the tracker or use the work IDs below. Compare
`work_implementations`, `release_plan`, `release_prs` and `change_rollouts`.
Use `change_services` for current impact. It answers a different question
from the build manifests.

| Tracker key and permanent ID | Implementation and release | What the agent can substantiate |
|---|---|---|
| SYNC-42 · `tracker:meridian:issue:103` | PR #301 is open. The v1.5.0 notes mention the offline beta. | The PR is absent from the release list and manifests. Hold the announcement. |
| SYNC-37 · `tracker:meridian:issue:105` | PR #258 merged and belongs to v1.5.0. | Presence preview succeeded. The only matching receipt is `builds/dep-v1-5-preview/manifest`. Production remains unverified. |
| PLAT-28 · `tracker:meridian:issue:102` | PR #198 merged and belongs to v1.4.0. | Documents staging and production manifests include the change. Identity also uses the code but has no deployment receipt for this PR. |

At 11:00 UTC on July 2, 2026, `flag_history` for Documents shows the
offline flag enabled for preview staff and disabled for production
customers. Neither observation proves a customer used the feature.
Give the release lead the verified scope and the remaining questions.

## Investigate the incident

The April 4 memory incident affected Presence and API gateway.
`incident_rollout` for `inc-presence-leak` points to the production
deployment `dep-v1-4-prod` of Presence. `incident_root_cause` connects
PR #205 and the implicated commit beginning `e5f6a7b`. The Documents
deployment of the same release is a separate attempt.

The incident started at 11:32 UTC on April 4, 2026. `incident_commanders`
names Tomas. `incident_responders` finds Mei on the Presence shift
recorded in `schedule/052`. Compare with `incident_services`. API gateway
is also affected but has no matching shift in the sample. Check the
live schedule before paging anyone. `incident_decisions` returns the
accepted backpressure decision. The cache eviction finding appears in
both `learnings_for_incident` and `component_lessons` for `cmp-presence`.

## Check a correction

On a disposable branch add Presence as another consumer of `cmp-storage`.
PR #198 now has a third potentially affected service. Its two historical
deployment receipts must stay unchanged. On that branch, add a manifest
entry for PR #301 on `dep-docs-v1-5-preview`. `manifest_discrepancies`
should flag the conflict with v1.5.0. Keep this test branch out of `main`.
