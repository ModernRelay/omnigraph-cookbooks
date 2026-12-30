# Engineering Context Graph

An engineering context graph maps the engineering organization and the software
development lifecycle. Engineers and AI agents can find who owns a service, see
which systems depend on it, trace a change from design to production and
investigate incidents. The graph connects evidence across the service catalog,
issue tracker, repositories and operational tools.

A service can share a repository with another team, depend on an API
owned elsewhere and have a different engineer on call every eight hours.
Those distinctions determine who should review a change, which consumers
need testing and whom to contact during an incident.

- **Plan a change.** Give an agent a work item. Find the affected code,
  service owners, callers, design decisions and existing pull requests.
- **Verify delivery.** Compare a proposed release with what each service
  actually deployed. Check feature availability for the intended audience.
- **Investigate an incident.** Identify affected services, the duty roster
  at the relevant time and the changes the investigation implicated.

Keep your existing tracker or use [Project and issue tracking](../project-tracking/)
for the backlog. This graph needs only a durable reference to the work.

> Agents should read [AGENTS.md](AGENTS.md) before proposing changes.

## The data model

```mermaid
graph LR
  Actor -- member of --> Team
  Team -- part of --> Team
  Service -- owned by --> Team
  Service -- on call --> Actor
  Service -- calls --> Endpoint
  Endpoint -- provided by --> Service
  Service -- uses --> Component
  Repo -- contains --> Component
  Decision -- applies to --> Component
  WorkItem -- targets --> Component
  WorkItem -- implemented by --> PR
  Release -- includes --> PR
  Deployment -- of --> Release
  Deployment -- targets --> Service
  Deployment -- includes --> PR
  Incident -- caused by --> Deployment
  FeatureFlag -- observed on --> Service
```

| Work | Records | What the distinction buys you |
|---|---|---|
| Route a question | `Team`, `Actor`, `ServiceOwnedBy`, `OnCall` | Find the accountable team and the scheduled responder independently. The incident commander may be a third person. |
| Assess impact | `Service`, `Endpoint`, `Component`, `Repo` | An API caller and a library consumer depend on different contracts. A single repository can contain code for many services. |
| Review the design | `SpecFile`, `Decision`, `Capability`, `Principle`, `Invariant`, `Gap`, `Assumption` | Check why a design was chosen, which rules it should satisfy and where evidence is missing. |
| Follow implementation | `WorkItem`, `PR`, `Commit`, `Gate`, `ExternalBlocker` | Match a change to its source request, tested revision and external prerequisites. |
| Verify availability | `Release`, `Deployment`, `DeploymentIncludesPr`, `FeatureFlag` | A release list records membership. A manifest identifies the changes in a service artifact. A flag observation covers one audience at one instant. |
| Investigate and learn | `Incident`, `Learning`, `Comment` | Keep an affected system separate from the changes identified as causes and the lessons drawn later. |

The [schema](schema.pg) keeps a `WorkItem` as an immutable tracker ID and
an optional URL. Issue status, assignee, priority and cycle stay in the
tracker. The engineering team owns the links from that ID to technical
evidence. A current dependency map cannot establish what a past build
contained.

## Branching and merging

A platform engineer reviewing a service transfer can ask an agent to
propose the new owner on a graph branch. Compare the directory record,
contact channel, callers and duty coverage with both teams. Confirm that
existing deployment and incident records remain intact before merging.

The [example policy](policies/graph.policy.yaml) lets readers inspect the
record. Writers and admins can change `main` and merge. An agent using
writer credentials needs a human review process. The sample has no
separate agent role. Merging publishes a graph change. Changes to the
service catalog, on-call schedule or production environment require
separate access and approval.

## Agents and workflows

| Kind | Job | What to delegate and who decides | Stored queries |
|---|---|---|---|
| Capture | Maintain the service catalog | Match each service to its directory ID and code. Ask the team lead to confirm any missing owner. | `register_service`, `link_service_code`, `set_service_owner`, `unowned_services` |
| Capture | Follow a change | Match the work ID and repository to a pull request. Check the diff against the intended scope and confirm links with the author. | `register_work`, `create_pr`, `link_work`, `record_pr_component` |
| Capture | Reconcile a rollout | Read the environment, target service, result and build manifest. Ask the release engineer about conflicting receipts. | `record_deployment`, `record_manifest_entry`, `manifest_discrepancies` |
| Maintain | Find a reviewer | Trace the planned scope to services, teams and code maintainers. The owner chooses reviewers for the change. | `target_component`, `work_components`, `work_context`, `component_maintainers` |
| Maintain | Assess a breaking change | List callers and dependencies, including any callers with missing owners. Give the team a test and notification plan. | `service_callers`, `service_dependencies`, `service_directory`, `unowned_services` |
| Maintain | Check a design | Compare applicable decisions, current violations and assumptions with the proposed revision. The engineer judges the evidence. | `decisions_for_component`, `unheld_invariants`, `pr_dependencies`, `assumptions_for_blocker` |
| Act | Review implementation | With repository access, inspect the exact commit, rerun approved tests and leave a finding for the reviewer. | `work_implementations`, `pr_checks`, `pr_comments`, `add_review_note` |
| Act | Check a launch | Reconcile the release list, affected services, deployed artifacts and flag observations before the release lead publishes notes. | `release_prs`, `change_services`, `change_rollouts`, `flag_history` |
| Act | Support on-call | Give the incident lead a list of affected services, scheduled responders and missing coverage. Verify the implicated rollout against the investigation. | `incident_services`, `incident_responders`, `incident_commanders`, `incident_rollout` |

### Software Factory

In [Building Blocks for Uber’s Software Factory](https://www.youtube.com/watch?v=17-YSUHo6Lk),
Uday Kiran Medisetty and Adam Huda follow a proposed stadium pickup feature
through design, implementation, review and maintenance. Their
[context graph diagram](https://assets.ai.engineer/sites/aiecode2025/sha256/921171c3ae2e79ca1a2240151e279587a8ca8004dd2d07f98b81990569935c41.webp)
places a service at the center and shows the issue tracker and project
planning as sources. The engineering post
[Running a Software Factory Efficiently at Uber Scale](https://www.uber.com/us/en/blog/efficient-software-factory/)
also describes connecting datasets and historical table usage. This
cookbook focuses on the engineering organization and software delivery.
It leaves data discovery and usage history to a data catalog.
See the [comparison with Uber](../docs/engineering-ontology.md#how-this-compares-with-uber)
for the questions each model can answer.

In the [worked example](seed.md#software-factory), an engineer wants to
know whether to announce a feature. The agent starts with a stable work
ID from the tracker.

1. Resolve the code targets, services, owners and prior decisions. Identify
   callers and missing ownership before proposing a change.
2. Inspect any existing PR and its exact head in the Git host. Check the
   relevant CI evidence and the acceptance criteria supplied by the tracker.
3. Check the release list, service manifests, deployment outcomes and
   flag state. Report which claims each source supports.
4. Leave a review note on a graph branch. The release lead decides what to
   announce. A second engineer can verify the evidence without the chat.

Use [Code graph](../code-graph/) for callers inside an indexed TypeScript
revision, [Agent work queue](../beads/) to coordinate competing workers
and [Agent operations](../agent-ops/) to evaluate agent runs. They can
operate independently. Carry the exact source ID, repository, revision
and run ID where relevant. The cookbooks have no automatic sync.

## Data sources

| Source | What to bring into the graph | What the source still owns |
|---|---|---|
| Backstage, internal service catalog, team directory | Teams, memberships, service IDs, ownership, code and interfaces | Approved ownership and API contracts |
| Linear, Jira, GitHub Issues or [Project and issue tracking](../project-tracking/) | Source-qualified `WorkItem` IDs and locators | Plans, assignment, dependencies between issues and completion |
| Design documents in Git, Notion or Confluence | Specs, revisions, decisions and constraints | Original documents and approvals |
| GitHub or GitLab | Repository, PR, commit, review and release references | Diffs and merge history |
| GitHub Actions, Argo CD and flag providers | Exact check references, deployment attempts, artifact manifests and observed settings | Logs, deployed binaries, runtime controls and actual usage |
| PagerDuty, incident.io and postmortems | Duty intervals, incidents, recorded causes and lessons | Live paging, incident timeline and telemetry |

Your team supplies the imports and runs the tools. For a historical
question, retain the graph commit and source receipts. Roster membership
and service ownership describe the selected graph snapshot. Duty shifts,
deployment attempts and incidents carry event times.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which teams own the services and how do I reach them? | `service_directory` |
| Which services call this API? | `service_callers` |
| Who was on call for this service at the handoff? | `on_call` |
| Which accepted decisions are linked to this component? | `decisions_for_component` |
| Where was the fix deployed, and which manifest confirms it? | `change_rollouts` |

## Sample data

[Meridian](seed.md) is a fictional editor with 113 records and 241 links.

- Collaboration owns Documents and Presence. Platform owns API gateway
  and Identity. Billing’s owner is unknown.
- API gateway and Presence call the document read endpoint.
- Tomas Alvarez takes over Documents at 08:00 UTC on July 10, 2026.
- Sync-core has one applicable accepted decision to use an RGA-based CRDT.
- The presence fix is in the preview deployment only. Its manifest is
  `builds/dep-v1-5-preview/manifest`.

## Run it

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Engineering Context Graph cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/engineering-context-graph
```

For [local setup](../docs/local-setup.md), use the folder
`engineering-context-graph` and graph ID `dev`. Follow [AGENTS.md](AGENTS.md)
to propose a change on a branch.
