# Meridian, a fictional collaborative editor

The [sample](seed.jsonl) contains 102 records across 22 node types and
239 links across 83 edge types. Names, URLs, issue IDs, Git references,
test paths and release history are fictional. There is no source checkout
or CI history to fetch. The graph ships without embeddings. Use a fresh
graph as described in [local setup](../docs/local-setup.md).

## Software Factory

Give an agent the issue and proposed release and ask for a recommendation.

> Check whether we can announce offline editing in `rel-v1-5-0`. Start
> with `iss-offline-queue`. Find the specification, affected services and
> existing implementation. Show what was tested and deployed, what you
> still need to verify and who should decide. Leave your finding on a
> review branch. Do not change the issue status or publish the notes.

### Check the brief

Use the [agent guide](AGENTS.md#software-factory-review) to reproduce the
review. Read the records at one graph commit. Where a named read covers
only part of the evidence, follow the listed links in the [schema](schema.pg).

| Check | Evidence in this sample |
|---|---|
| Request and owner | `issue_detail` requires offline edits to converge without data loss across three-way partitions. `issue_owner` names Ravi Menon. The work is in progress. |
| Design | `EpicContainsIssue` leads back to `epc-offline-sync`. `epic_spec` returns the approved offline editing RFC 2.1. `issue_components` gives `cmp-sync-core`. The component also has the approved document model 3.0. `decisions_for_component` returns `dec-crdt-choice`. |
| Impact | The API gateway and presence service depend directly on sync-core through `ComponentDependsOn`. The graph records service dependencies. Consult the code at the intended revision to identify affected callers. |
| Test evidence | `InvariantAboutComponent` links two rules to sync-core. Convergence is recorded as holding. `inv-single-writer` is recorded as violated and points to `tests/sync/single_writer_test.rs`. The PR has a passed CI gate, but the sample has no result for that test at the PR head. |
| Remaining dependency | `issue_waits_on` identifies `blk-crdt-lib`. `blocked_on_upstream` shows automerge-rs pinned at 0.5.9 with a nightly workaround. Check the actual dependency and the guard in `assumptions_for_blocker` before recommending clearance. |
| Implementation | `issue_implementations` finds `pr-offline-queue`, open as PR #301. No second implementation is needed to answer this request. |
| Delivery | The notes for version 1.5.0 mention the offline beta. `release_prs` returns #241 and #258. The only linked deployment is `dep-v1-5-preview`, a successful preview. |

**Recommendation.** Hold the announcement. Ask Ravi to reconcile #301
with the release manifest and supply current test evidence. The release
manager needs a production rollout record and confirmation of feature
availability. The sample cannot establish that users received the beta.

### Compare three delivery outcomes

Use the same checks on two other issues. A successful preview and
a successful production deployment answer different questions.

| Issue | Implementing PR | Included in the release? | Recorded deployment |
|---|---|---|---|
| `iss-offline-queue` | #301 open | Absent from 1.5.0 | Preview for the release, no evidence for #301 |
| `iss-presence-leak-fix` | #258 merged | Yes, 1.5.0 | Preview only |
| `iss-tenant-check` | #198 merged | Yes, 1.4.0 | Staging and production |

To follow the production release into maintenance, inspect
`inc-presence-leak`. Its recorded cause is #205, the other change in
1.4.0. The incident points to the deployment and commit `e5f6a7b`.
The postmortem records missing eviction in a cache. The fix is #258 in
the next release. Closing the incident alone cannot establish where that
fix was deployed.

### Hand the review to someone else

Give the reviewer just the issue ID, release ID and graph branch. They
should find one new comment by Orion, recover the supporting records
above and see that Ravi still owns the issue. The branch diff should
contain one comment and its two links. Repeating the assignment with
unchanged evidence should return the existing finding. The writer must
check for it before trying the mutation again.

## Other assignments

| Assignment | What to verify |
|---|---|
| Triage the backlog | `ready` returns `iss-auth-mfa`, `iss-flaky-sync-test`, `iss-safari-login`, `iss-presence-scale` and `iss-billing-metering`. Results within a priority can appear in any order. |
| Explain a delay | `iss-offline-conflict-ui` is blocked by `iss-offline-queue` and also waits on `iss-offline-replay-test`. The latter has a parent issue. Check all three before suggesting a start date. |
| Review the scope of an approval | `iss-tenant-migration` has a pending gate and a parent epic. `iss-tenant-check` already shipped in the same epic. One completed issue tells you little about the outstanding approval. |
| Check a design correction | `dec-crdt-choice` supersedes `dec-crdt-v0`. The accepted decision and superseded one have different IDs. The old record still explains the earlier approach. |
| Check an upstream dependency | `asm-crdt-gc` points to a guard for `blk-crdt-lib`. The storage ordering assumption has no guard reference. Ask the owner for evidence. |
| Look for unimplemented plans | `cap-offline-editing` has no implementing component linked. A planned capability and an issue targeting a component answer different questions. |

## Sample inventory

Meridian has a browser editor with live presence, offline sync, tenant
isolation and usage billing. The following tables identify the records
you can use for another assignment. The [load file](seed.jsonl) holds the
full values, dates and relationships.

| Node type | # | Node type | # | Node type | # |
|---|---|---|---|---|---|
| Issue | 18 | Component | 8 | Actor | 7 |
| PR | 7 | Decision | 6 | Comment | 5 |
| Commit | 5 | SpecFile | 5 | Label | 5 |
| Capability | 4 | Invariant | 4 | Epic | 4 |
| Deployment | 4 | Release | 3 | Principle | 3 |
| Learning | 3 | Repo | 2 | Gap | 2 |
| ExternalBlocker | 2 | Assumption | 2 | Gate | 2 |
| Incident | 1 | | | | |

### Team

| Slug | Name | Kind | Role (informal) |
|---|---|---|---|
| `act-nadia` | Nadia Okonkwo | human | Eng lead, owns `repo-meridian`, `epc-offline-sync` |
| `act-ravi` | Ravi Menon | human | Backend, owns sync-core, auth, storage, webhooks |
| `act-mei` | Mei Lin | human | Frontend, owns presence, web-client |
| `act-tomas` | Tomas Alvarez | human | SRE, owns `repo-infra`, incident commander |
| `act-priya` | Priya Shah | human | PM, owns tenant-isolation + billing epics |
| `agent:orion` | Orion | agent | Triage automation agent |
| `svc-ci` | CI Runner | service | Records the CI gate and triggers staging and preview deployments |

### Repositories and components

Nadia owns `repo-meridian`, the monorepo that contains all eight
components. Tomas owns `repo-infra`.

| Slug | Name | Criticality | Owner |
|---|---|---|---|
| `cmp-sync-core` | sync-core | critical | Ravi |
| `cmp-auth` | auth | critical | Ravi |
| `cmp-api-gateway` | api-gateway | high | Nadia |
| `cmp-web-client` | web-client | high | Mei |
| `cmp-storage` | storage | high | Ravi |
| `cmp-presence` | presence | medium | Mei |
| `cmp-billing` | billing | medium | Priya |
| `cmp-webhooks` | webhooks | low | Ravi (subcomponent of api-gateway) |

The `ComponentDependsOn` links are api-gateway → {auth, sync-core}, presence →
sync-core, web-client → api-gateway, sync-core → storage, billing → webhooks.

### Epics

| Slug | Title | Status | Owner | Target release |
|---|---|---|---|---|
| `epc-offline-sync` | Offline editing & sync | active | Nadia | v1.5.0 |
| `epc-tenant-isolation` | Hard tenant isolation | active | Priya | v1.4.0 |
| `epc-billing-v2` | Usage-based billing v2 | shaping | Priya | — |
| `epc-observability` | Sync observability baseline | done | Tomas | v1.3.0 |

### Issues

Priorities run from 1 (urgent) to 4 (low). Zero means unset. The terminal
states are `done`, `canceled` and `duplicate`.

| Slug | Title | Status | Pri | Type | Epic | Component |
|---|---|---|---|---|---|---|
| `iss-split-brain` | Split-brain writes under partition | done | 1 | bug | offline-sync | sync-core |
| `iss-tenant-check` | Enforce tenant check on storage reads | done | 1 | feature | tenant-isolation | storage |
| `iss-offline-queue` | Offline edit queue with replay | in_progress | 2 | feature | offline-sync | sync-core |
| `iss-offline-conflict-ui` | Conflict-resolution UI | todo | 2 | feature | offline-sync | web-client |
| `iss-presence-leak-fix` | Fix presence memory leak | done | 1 | bug | — | presence |
| `iss-presence-scale` | Rework presence fan-out | todo | 3 | task | — | presence |
| `iss-billing-metering` | Meter document-edit events | backlog | 3 | feature | billing-v2 | billing |
| `iss-billing-webhooks` | Stripe usage webhook handler | backlog | 3 | feature | billing-v2 | webhooks |
| `iss-tenant-migration` | Backfill tenant_id on legacy docs | todo | 2 | task | tenant-isolation | storage |
| `iss-auth-mfa` | Add TOTP MFA to auth | backlog | 2 | feature | — | auth |
| `iss-crdt-gc-guard` | Guard test for CRDT gc assumption | needs_review | 3 | chore | — | sync-core |
| `iss-flaky-sync-test` | Flaky convergence test in CI | todo | 2 | bug | — | sync-core |
| `iss-webhook-idempotency` | Idempotency keys for webhooks | done | 2 | feature | — | webhooks |
| `iss-observability-dash` | Grafana dashboards for sync | done | 3 | task | observability | api-gateway |
| `iss-rate-limit` | Rate-limit presence updates | hold | 3 | task | — | presence |
| `iss-safari-login` | Login fails on Safari | todo | 2 | bug | — | auth |
| `iss-dup-login-bug` | (duplicate of Safari login) | duplicate | 3 | bug | — | auth |
| `iss-offline-replay-test` | Property test for replay ordering | todo | 3 | task | offline-sync | sync-core |
