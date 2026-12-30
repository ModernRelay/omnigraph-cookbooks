# Project tracking and the engineering context graph

A product lead can accept work before the release engineer deploys it.
A platform team can assume responsibility for a service while another
team finishes the backlog. Those decisions have different owners,
evidence and effective dates. Each cookbook can therefore run alone.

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
acceptance criteria. For a reproducible report keep the tracker revision
or export and the engineering graph commit with the answer. The graphs
have independent transactions and access policies. There is no background
synchronization or permission transfer.

The two samples also use common directory IDs where the people and teams
coincide. A backlog team and a service owner can differ. In a real import
check directory mappings explicitly before linking them.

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
| Derive the service owner from the issue team | The same transfer leaves Documents with Collaboration. Changing the service owner separately preserves the duty schedule. |
| Use issue completion as proof of availability | SYNC-37 is done. The only recorded deployment of PR #258 is Presence preview. |
| Assume every service in a release received every change | PR #198 has Documents receipts. Other services share the release or use affected code. Neither fact proves they received this change. |
| Rebuild deployment history from today’s dependencies | Add a new consumer of storage. The list of services to check grows while the old manifests stay fixed. |

An individual deployment attempt can fail. A later rollback can undo a
successful one. For a question about the current production state, check
the latest authoritative state in addition to the historical receipts.
