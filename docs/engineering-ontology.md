# Project tracking and the engineering context graph

A product lead can accept work before the release engineer deploys it.
A platform team can assume responsibility for a service while another
team finishes the backlog. Those decisions have different owners,
evidence and effective dates. Each cookbook can therefore run alone.
The [stress test on public engineering data](engineering-stress-test.md)
shows where the two records compose and which decisions need more evidence.

| Decision | Source of truth | Evidence a second reader needs |
|---|---|---|
| What did we agree to build, by when and with whom? | [Project and issue tracking](../project-tracking/) or an existing tracker | The issue, team, criteria, accountable person, delegate, dependencies and dated project assessments |
| Who owns the affected system? | Engineering directory and service catalog, connected in the [Engineering Context Graph](../engineering-context-graph/) | The service, team, code, callers and duty schedule at the time of the question |
| What changed and who could use it? | Git host, CI, deployment and flag providers, connected in the engineering graph | The exact revision, check receipt, release membership, service manifest, deployment result and audience observation |

The tracker follows Linear’s [team issue](https://linear.app/docs/creating-issues),
[cross-team project](https://linear.app/docs/projects) and
[delegation](https://linear.app/docs/assigning-issues) distinctions.
A team can replace its planning record or retain Linear or Jira. Pick one
authority for planning fields. Two writable copies of assignment or status
would require a conflict policy for every update.

## What crosses the boundary

An issue or project gives engineering a durable reference. Resolve the
display key in the source and pass `<source>:<workspace>:<kind>:<id>`.
Use stable source and workspace identifiers, even after a rename. For
example, two workspaces can each have an issue numbered 103. In either
one, project 103 can also exist. Qualifying the ID prevents these joins.

The tracker uses that string as the key of an `Issue` or `Project`. The
engineering graph uses it as the key of a `WorkItem` and may record a URL.
An agent reads the originating record for current status, assignee and
acceptance criteria. Pass the issue and any parent project separately to
`work_specs`. Preserve the returned scope. A project approval alone does
not establish issue acceptance. For a reproducible report keep the tracker
revision or export and the engineering graph commit with the answer. The graphs
have independent transactions and access policies. There is no background
synchronization or permission transfer.

The two samples also use common directory IDs where the people and teams
coincide. A backlog team and a service owner can differ. In a real import
check directory mappings explicitly before linking them.

## Which relationships belong in the default model?

A relationship earns its place when two plausible source records would
lead someone to different actions and the team can maintain the
distinction. For example, a merged PR in the discussion of an open issue
may be a prerequisite. Calling it the implementation can make a release
report claim the wrong thing shipped. Give the citation its own source
entry and confirm implementation separately.

A service catalog alone answers the ownership question cheaply. A copy
of every source system could also answer questions about document edits,
individual CI logs and paging events. It would give each integration a
second history to reconcile. The default connects the records needed
across systems and leaves the detailed histories with their owners.
A team can adopt either cookbook independently.

### Audit by decision

The audit starts from the 87 relationships in the
[original model](engineering-stress-test.md#scope-and-repeatability).
Of these, 47 retain their names and 40 are replaced or omitted. Six new
names bring the result to 53. The [schema](../engineering-context-graph/schema.pg)
owns the definitions. The table assigns one primary job to each link
even when several workflows use it.

| Job and decision | Retained | Introduced |
|---|---|---|
| Understand a system. Route a question to its accountable team, maintainer or scheduled responder. | `TeamPartOf`, `MemberOfTeam`, `ServiceOwnedBy`, `OnCall`, `ServiceUsesComponent`, `RepoHasComponent`, `ComponentMaintainedBy` | `TeamRole` keeps concurrent responsibilities distinct. |
| Prepare implementation. Decide what to reuse and which documents and requirements apply. | `WorkTargetsComponent`, `SpecSpecifies`, `SpecDescribes`, `CapabilityTrackedBy`, `CapabilityImplementedBy`, `WorkWaitsForGate`, `WorkImplementedBy` | `WorkMentionsPr` preserves each citation independently of confirmed scope. |
| Assess impact. Select affected contracts, downstream consumers and tests. | `EndpointOf`, `CallsEndpoint`, `ComponentDependsOn`, `DecisionAppliesToComponent`, `DecisionSupersedes`, `InvariantAboutComponent`, `InvariantDescribedIn`, `AssumptionAboutComponent`, `AssumptionCoversBlocker` | None |
| Review a revision. Determine which checks and findings apply to a specific change. | `PrInRepo`, `PrTouchesComponent`, `PrIncludesCommit`, `PrBlocksPr`, `PrWaitsForGate`, `PrWaitsForBlocker`, `GateCheckedCommit` | `ReviewOfPr`, `ReviewAtCommit` and `ReviewBy` require a finding to identify the change, revision and reviewer. |
| Verify a release. Establish the intended target, artifact contents, outcome and audience. | `WorkTargetsRelease`, `ReleaseInRepo`, `DeploymentOfRelease`, `DeploymentTargets`, `DeploymentTriggeredBy`, `DeploymentIncludesPr`, `FlagControls`, `FlagObservedOn` | `ReleaseListsPr` requires a reference to the release owner's list. |
| Investigate an incident. Separate affected systems, command, established causes and lessons. | `IncidentAffectsService`, `IncidentAffectsComponent`, `IncidentCommandedBy`, `IncidentCausedByPr`, `IncidentCausedByDeployment`, `IncidentCausedByCommit`, `DecisionEmergedFromIncident`, `LearningAnalyzesIncident`, `LearningAboutComponent` | None |

The original stored operations never mentioned 46 relationship types.
That suggested where to look. It did not tell us what to remove.
For instance, the invariant-to-specification link gives a reviewer the
exact source rule in a component with multiple approved documents.
It stays, with a read for that question. The sample and stored operations
now exercise every remaining relationship.

| What changed | Original relationships | What the team gives up or checks elsewhere |
|---|---|---|
| Narrow review to a finding on a revision | `CommentOnPr`, `CommentPostedBy`, `PrReviewedBy`, `CommentOnDecision`, `CommentOnSpec`, `CommentOnIncident` | Read full discussion threads and formal approvals in their source systems. A finding alone confers no approval. |
| Verify the release list directly | `ReleaseIncludesPr`, `ReleaseSupersedes` | Inspect tag ancestry and version lineage in the repository. Replacing a version does not identify a deployed artifact. |
| Leave source attribution and organization with the catalog and host | `CommitAuthoredBy`, `PrAuthoredBy`, `SpecAuthoredBy`, `DecisionAuthoredBy`, `RepoOwnedBy`, `ComponentHasSubcomponent` | Use the source for authorship, repository permissions and nested layout. A file author need not maintain the component or operate the service. |
| Keep design history in the document repository | `CapabilityDescribedIn`, `DecisionAppliesToSpec`, `DecisionEmergedFromWork`, `DecisionEstablishesInvariant`, `DecisionRelaxesInvariant`, `SpecReferences`, `SpecSupersedes` | A reviewer can find relevant documents and current rules. Reconstructing the rule-making process requires the document history. |
| Leave formal exceptions and gap management to teams that operate those processes | `DecisionEstablishesPrinciple`, `DecisionRelaxesPrinciple`, `PrincipleDescribedIn`, `PrincipleExceptionForPr`, `GapDescribedIn`, `GapUnderminesInvariant`, `PrNarrowsGap`, `PrWidensGap`, `WorkNarrowsGap`, `LearningAboutGap` | Raise a finding and track remediation in the tracker. Add an exception register only for a team that needs to decide who approved a waiver and when it expires. |
| Keep findings accessible from the incident and code | `LearningAboutAssumption`, `LearningAboutBlocker`, `LearningFromWork`, `LearningReferencesDecision` | Inspect the linked finding for reasoning about a particular dependency. There is no independent index of every reference in its text. |
| Use source labels and local text search for discovery | `ComponentTagged`, `IncidentTagged`, `LearningTagged`, `PrTagged`, `SpecTagged` | Cross-system filtering by a shared taxonomy requires agreement on labels. Search results are candidates for ID verification. |

### Adapt the model to a source

- Write the field mapping before the second import. For a GitHub issue use
  `github:<repository ID>:issue:<issue ID>`. The display number and path
  can change. Keep the short repo name in `name` and the host path in
  `sourceRef`. Trim titles, preserve source bodies and sort label sets.
  Agree on how dates are obtained. Hold back facts missing required
  evidence. A new local import date must never stand in for an event time.
- Translate between directory namespaces explicitly. In the public
  snapshot, `kubernetes:sig:node` in the tracker and `k8s:sig-node` in the
  directory identify the same SIG. Verify that mapping against both
  sources, choose one ID for the shared entity and retain the mapping
  with the import. A confirmed SIG assignment says nothing about who
  operates a particular service.
- Use the source document revision and entry as the receipt for a PR
  mention. Repetition in a second entry is a second fact. A reviewed
  scope statement supports implementation. A release plan names an
  exact target, a list names included changes, and a build manifest
  supports the change in one service artifact. Each has its own receipt.
- The [public examples](engineering-stress-test.md) show when extensions
  pay off. Keep a source assignment list to audit a multi-assignee import,
  dated stage targets to reconstruct a roadmap, status events to replay
  provider history, or individual impact intervals to calculate downtime.
  None can be recovered from a current status alone. Require a worked
  question and an import, correction and replay case before adopting one.

Start with a fresh graph for this version. Several types, edge keys and
stored operations changed. For an existing graph, map the original sources
into a separate graph and compare both sets of answers before switching.
Keep the earlier history available. Never manufacture a receipt to make
an older record fit.

## How this compares with Uber

Uber’s [talk](https://www.youtube.com/watch?v=17-YSUHo6Lk&t=595s) and
[architecture diagram](https://assets.ai.engineer/sites/aiecode2025/sha256/921171c3ae2e79ca1a2240151e279587a8ca8004dd2d07f98b81990569935c41.webp)
put a service at the center. The diagram shows the issue tracker and project
planning among the inputs. Its [engineering article](https://www.uber.com/us/en/blog/efficient-software-factory/)
describes a graph that integrates more than 30 systems. These sources
illustrate the model. They leave the full schema, keys, cardinalities and
import rules private.

| Question | Uber’s public example | This cookbook’s answer and limit |
|---|---|---|
| What is the work? | Work items, epics and project planning | Engineering stores the reference and the technical scope. The tracker owns the hierarchy and the plan. An epic’s mapping to a project depends on the source. |
| Who owns it? | Services, teams, engineers and chat channels | A service has at most one accountable team. Membership can span teams. A team can have a contact channel. The directory has no reporting lines between individual people. |
| Who consumes the interface? | Endpoints, calls, mobile apps and screens | A service calls an endpoint provided by another service. We can name the calling service. We cannot recover a caller’s exact endpoint or mobile screen from that link. |
| Why did the code change? | Design documents, reviews, repositories and changes | Specs, decisions, replacements, assumptions and invariants connect to components and PRs. Verify approvals in the review tool. |
| Did a change reach users? | Services, changes, deployments, features, flags and experiments | Release lists, deployment manifests and flag observations answer separate questions. Exposure, experiment results and usage need additional evidence. |
| What broke? | Alerts, incidents, on-call and operational metrics | We can distinguish affected services, scheduled responders, commanders and recorded causes. The graph has no alert stream or metric history. |
| Where is the data for an analysis? | Databases, streams, pipelines, datasets and historical table usage | This requires catalog and usage data. The engineering sample cannot answer Uber’s analytics demonstration. |

Uber’s talk shows an agent finding the right table to analyze trips.
The transferable part is the relationship that lets the agent find an
authoritative source. For a release review the equivalent is the
manifest link from a specific deployment to a change. Without that link,
an agent must inspect each artifact or leave the rollout unverified.

## How to disprove a proposed shortcut

Use the [planning sample](../project-tracking/seed.md) and the
[engineering sample](../engineering-context-graph/seed.md) on independent
graphs. Run the [checker](../scripts/check-cookbooks.py) with both folders
to exercise these cases.

| Proposed shortcut | Counterexample the answer must survive |
|---|---|
| Generate a fresh team link for every import | Two writers filing the same request generate conflicting links. A stable link ID lets both merge orders agree and still exposes a disagreement about the destination team. |
| Join by issue key | Move SYNC-42 to WEB-55. The original work ID still resolves to PR #301. |
| Check each proposal independently | One dependency in each direction leaves both proposals acyclic. The combined plan contains a loop in either merge order. |
| Check only the issue for requirements | The approved RFC applies to its project. The issue alone has no attached spec. |
| Treat every PR reference as implementation | Two notes cite merged PR #241. The only confirmed implementation is open PR #301. |
| Infer test coverage from a successful run | The check for the full revision matches. A shortened SHA or a different revision yields no verified pass. |
| Derive the service owner from the issue team | The same transfer leaves Documents with Collaboration. Changing the service owner separately preserves the duty schedule. |
| Use issue completion as proof of availability | SYNC-37 is done. The only recorded deployment of PR #258 is Presence preview. |
| Assume every service in a release received every change | PR #198 has Documents receipts. Other services share the release or use affected code. Neither fact proves they received this change. |
| Rebuild deployment history from today’s dependencies | Add a new consumer of storage. The list of services to check grows while the old manifests stay fixed. |
| Join settings to features before counting | A flag can control zero or two features. A recorded observation stays visible exactly once in both cases. |

An individual deployment attempt can fail. A later rollback can undo a
successful one. For a question about the current production state, check
the latest authoritative state in addition to the historical receipts.
