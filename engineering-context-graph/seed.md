# Meridian’s engineering organization

Meridian makes a collaborative editor. The [sample](seed.jsonl) has
113 records and 241 links. The company, people, service map, commits,
builds, flags and incident are fictional. Receipt strings are examples
of evidence locators. They do not point at live systems.

Use the [featured parameters](site.json) on the original sample.
The [project tracker](../project-tracking/seed.md) is optional. Each graph
can run on its own. Both samples use the same source IDs for work.

## Directory and dependencies

- `subteams` for `team-engineering` returns Collaboration, Editor and
  Platform. Ravi belongs to Collaboration and Platform. Membership alone
  cannot determine who owns a service.
- `service_directory` returns four services. Collaboration owns Documents
  and Presence. Platform owns API gateway and Identity. `unowned_services`
  returns Billing. Its contact is still unknown.
- `service_callers` for `svc-documents` returns API gateway and Presence.
  Both use `GET /documents/{id}`. `service_dependencies` for API gateway
  also includes Identity and Presence.
- `on_call` for Documents at 07:59:59 UTC on July 10, 2026 returns Ravi
  Menon. At 08:00:00 it returns Tomas Alvarez, with `schedule/218`.
  At 16:00 Mei Lin takes over. Coverage after 23:00 is unknown.
- `decisions_for_component` for `cmp-sync-core` returns the accepted
  RGA-based CRDT choice. It supersedes the earlier CRDT decision.
  `unheld_invariants` still reports a single-writer violation.

## Software Factory

A release lead wants the agent to check the proposed launch notes.
Resolve the issue keys in the tracker or use the work IDs below. Compare
`work_implementations`, `release_plan`, `release_prs` and `change_rollouts`.
Use `change_services` for current impact. It answers a different question
from the build manifests.

| Tracker key and permanent ID | Implementation and release | What the agent can substantiate |
|---|---|---|
| SYNC-42 · `tracker:meridian:issue:103` | PR #301 is open. The v1.5.0 notes mention the offline beta. | The PR is absent from the release list and manifests. Hold the announcement. |
| SYNC-37 · `tracker:meridian:issue:105` | PR #258 merged and belongs to v1.5.0. | Presence preview succeeded. The only matching receipt is `builds/dep-v1-5-preview/manifest`. Production remains unverified. |
| PLAT-28 · `tracker:meridian:issue:102` | PR #198 merged and belongs to v1.4.0. | Documents staging and production manifests include the change. Identity also uses the code but has no deployment receipt for this PR. |

For SYNC-42, `work_context` points to sync-core, Documents and
`#collaboration`. `pr_checks` on `pr-offline-queue` records a passed run
at a specific commit. `pr_dependencies` still shows the open CRDT library
dependency. The sample has no Git host to confirm the current head.

At 11:00 UTC on July 2, 2026, `flag_history` for Documents shows the
offline flag enabled for preview staff and disabled for production
customers. Neither observation proves a customer used the feature.
Leave the [review note](AGENTS.md#propose-a-review-note) for the release
lead with the evidence and unresolved questions.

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
live schedule before paging anyone.

## Check a correction

On a disposable branch add Presence as another consumer of `cmp-storage`.
PR #198 now has a third potentially affected service. Its two historical
deployment receipts must stay unchanged. On that branch, add a manifest
entry for PR #301 on `dep-docs-v1-5-preview`. `manifest_discrepancies`
should flag the conflict with v1.5.0. Keep this test branch out of `main`.
