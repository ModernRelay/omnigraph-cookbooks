# Engineering Context Graph

An engineering context graph connects the people who run software with
the decisions, code and deployments behind it. Engineers and coding agents
can prepare a change, identify who needs to review it and verify which
services received it. During an incident, responders can follow the same
records from an affected service to a deployment and the findings of an
earlier investigation.

A service catalog can tell you who owns an API. To change it safely, you
also need the teams that call it, the design constraints in the repository
and the revision that passed its checks. This cookbook sets up Omnigraph
as the shared record of those relationships across your engineering
organization and software development lifecycle.

- **Prepare an implementation.** Find work already underway, the approved
  design and the assumptions another engineer discovered were wrong.
- **Review a change.** Identify downstream consumers, then leave findings
  against the revision you inspected so the next reviewer can verify them.
- **Verify a rollout.** Compare what the team planned with what each
  service deployed and which audience had the feature enabled.

Keep Linear, Jira or GitHub Issues, or use
[Project and issue tracking](../project-tracking/) to own the plan.
Engineering needs only the permanent IDs of relevant issues and projects.

> Agents should read [AGENTS.md](AGENTS.md) before running the workflows.

## The data model

```mermaid
graph LR
  Actor -- holds role on --> Team
  Team -- part of --> Team
  Service -- owned by --> Team
  Service -- on call --> Actor
  Service -- calls --> Endpoint
  Endpoint -- provided by --> Service
  Service -- uses --> Component
  Component -- depends on --> Component
  Repo -- contains --> Component
  Decision -- applies to --> Component
  Invariant -- defined in --> SpecFile
  SpecFile -- specifies --> WorkItem
  WorkItem -- targets --> Component
  WorkItem -- implemented by --> PR
  PR -- includes --> Commit
  PR -- waits for --> Gate
  ReviewNote -- reviews --> PR
  ReviewNote -- at revision --> Commit
  ReviewNote -- by --> Actor
  Gate -- checked --> Commit
  Release -- lists --> PR
  Deployment -- of --> Release
  Deployment -- targets --> Service
  Deployment -- includes --> PR
  Incident -- affects --> Service
  Incident -- attributed to --> Deployment
  Learning -- analyzes --> Incident
  Learning -- informs work on --> Component
  FeatureFlag -- observed on --> Service
```

| Area | Types | What a reader can establish |
|---|---|---|
| Organization | `Team`, `Actor`, `TeamRole`, `OnCall` | A person can hold several offices. Service ownership, code maintenance and scheduled duty can each belong to someone else. |
| Architecture | `Service`, `Endpoint`, `Component`, `Repo` | A client calls an operation on a particular service. Two services can use the same library and deploy independently. |
| Design | `SpecFile`, `Decision`, `Invariant`, `Assumption`, `Capability` | Trace a requirement to its scope, an accepted decision to its replacement, and a design rule to its specification and test. |
| Implementation | `WorkItem`, `PR`, `Commit`, `Gate`, `ExternalBlocker`, `ReviewNote` | Distinguish a cited PR from one implementing the work. Inspect the exact revision behind a check or finding. |
| Delivery | `Release`, `Deployment`, `FeatureFlag` | Compare the release owner's list with a service artifact, the outcome of each attempt and the setting observed for an audience. |
| Operations | `Incident`, `Learning` | Identify affected systems, the incident commander, any changes implicated by the investigation and lessons for future work. |

The [schema](schema.pg) keeps issue titles, assignment, status and
acceptance criteria in the tracker. The project and issue can point to
different specifications. A reader can tell which one each document covers.
The [design notes](../docs/engineering-ontology.md) explain how to adapt
the model and which questions require more data.

## Branching and merging

When a service moves between teams, an agent can propose the new owner on
a branch. Both teams can inspect the contact, code and duty schedule
before a platform engineer merges. Historical manifests still identify
what each service deployed. Keep the graph commit to revisit the directory
as it stood when a decision was made.

The [sample policy](policies/graph.policy.yaml) gives readers access to
the evidence. Writers and admins can change `main` and merge. It has no
restricted agent role. An agent with writer credentials relies on the
team’s review process. A merge publishes only the graph change.

## Agents and workflows

| Kind | Job | What the agent returns and who decides | Stored queries |
|---|---|---|---|
| Capture | Understand an unfamiliar system | On taking over a service, reconcile the catalog with the directory and code. Give the new owner a map of dependencies, responsibilities and gaps to confirm. | `service_directory`, `team_roles`, `service_code`, `link_service_code` |
| Capture | Prepare an implementation | For a new assignment, find project and issue specs, earlier attempts and confirmed changes. Give the assignee a brief identifying existing work to extend and questions to settle. | `work_specs`, `work_mentions`, `work_implementations`, `record_implementation` |
| Maintain | Assess a proposed change | For a library or API change, identify affected consumers and applicable rules. The maintainer chooses reviewers and the verification plan. | `component_consumers`, `service_callers`, `component_maintainers`, `component_invariants` |
| Maintain | Review an implementation | Compare the diff and CI evidence at the proposed revision. Leave a finding on a branch. A reviewer decides whether the change is acceptable. | `pr_commits`, `pr_checks`, `add_review_note`, `review_conflicts` |
| Act | Verify a release | Before an announcement, compare the intended scope, listed changes, service manifests and audience settings. The release lead approves the wording. | `release_plan`, `release_prs`, `change_rollouts`, `flag_history` |
| Act | Investigate an incident | Prepare a handoff with affected services, responders, evidence of cause and unresolved questions. The incident lead confirms the findings that future maintainers should see. | `incident_services`, `incident_responders`, `incident_rollout`, `add_learning` |

### Software Factory

In [Building Blocks for Uber’s Software Factory](https://www.youtube.com/watch?v=17-YSUHo6Lk),
Uday Kiran Medisetty and Adam Huda follow a proposed stadium pickup feature
through design, implementation, review and maintenance. Their
[context graph diagram](https://assets.ai.engineer/sites/aiecode2025/sha256/921171c3ae2e79ca1a2240151e279587a8ca8004dd2d07f98b81990569935c41.webp)
places a service at the center and shows the issue tracker and project
planning as sources. Uber’s article
[Running a Software Factory Efficiently at Uber Scale](https://www.uber.com/us/en/blog/efficient-software-factory/)
also describes connecting datasets and historical table usage.
[Compare the scope](../docs/engineering-ontology.md#how-this-compares-with-uber)
before adapting the cookbook to data discovery.

In the [worked example](seed.md#software-factory), a coding agent and
a release reviewer use the same records at different points in the work.

1. The agent takes the issue, project and acceptance criteria from the
   tracker. It checks applicable designs and open changes before writing
   code. The engineer decides whether to extend existing work.
2. The agent inspects the revision in the Git host. It checks the rules,
   tests and earlier findings, then proposes a review note. Another agent
   can retrieve the author, revision and finding with `review_notes`.
3. The release reviewer checks manifests, later attempts and feature
   settings. A successful preview can support a preview announcement.
   A production claim needs production evidence.

Agents use their own tools for source access, tests, paging and publishing.
Check the destination for an earlier action and get approval before
acting. The graph has no record of a message being sent. For symbol-level
analysis use [Code graph](../code-graph/), for exclusive work claims use
[Agent work queue](../beads/) and for evaluating runs use
[Agent operations](../agent-ops/). The cookbooks run independently.

## Data sources

| Source | What to bring into the graph | What the source still owns |
|---|---|---|
| Backstage, team directory | Team roles, memberships, service IDs, accountable owners and interfaces | Directory assignments and API contracts |
| Linear, Jira, GitHub Issues or [Project and issue tracking](../project-tracking/) | Source-qualified `WorkItem` IDs and locators | Plans, assignment, dependencies between issues and acceptance |
| Design documents in Git, Notion or Confluence | Specifications, versions, decisions and constraints | Original documents and approvals |
| GitHub or GitLab | Repositories, change references, commits and release entries | Diffs, reviews and merge history |
| GitHub Actions, Argo CD and flag providers | Check runs, deployment attempts, artifact manifests and observed settings | Logs, deployed binaries and runtime controls |
| PagerDuty, incident.io and postmortems | Duty intervals, incidents, recorded causes and lessons | Live paging, incident timeline and telemetry |

An agent can index pull requests and deployments here while the Git host
and deployment service retain the originals. It can also record a review
finding directly in Omnigraph against the revision it inspected. That
finding can guide another reviewer before anyone posts it to the Git host.

Your team supplies the connectors. To keep membership in sync, compare
the same directory IDs on each import. Confirm removals against a complete
directory snapshot before changing the graph. A partial export can omit
someone who still belongs to the team. Keep the graph commit and source
revision so a reviewer can reproduce the report.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which teams own the services and how do I reach them? | `service_directory` |
| Which services call this API? | `service_callers` |
| Who was on call for this service at the handoff? | `on_call` |
| Which accepted decisions are linked to this component? | `decisions_for_component` |
| Where was the fix deployed, and which manifest confirms it? | `change_rollouts` |

## Sample data

[Meridian](seed.md) is a fictional collaborative editor with 102 records
and 194 links.

- Collaboration owns Documents and Presence. Platform owns API gateway
  and Identity. Billing’s owner is unknown.
- API gateway and Presence call the document read endpoint.
- Tomas Alvarez takes over Documents at 08:00 UTC on July 10, 2026.
- Sync-core has one applicable accepted decision to use an RGA-based CRDT.
- The presence fix has one deployment receipt, for preview only. Its
  manifest is `builds/dep-v1-5-preview/manifest`.

## Run it

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Engineering Context Graph cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/engineering-context-graph
```

For [local setup](../docs/local-setup.md), use the folder
`engineering-context-graph` and graph ID `dev`. Follow [AGENTS.md](AGENTS.md)
to prepare a change and propose a review note on a branch.
