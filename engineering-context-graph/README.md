# Engineering Context Graph

An engineering context graph for software teams and AI agents. Connect
requirements, design decisions and service ownership to the issues, pull
requests, releases and incidents they explain. An engineer can delegate a
change with its acceptance criteria, review the implementation against the
original design and check what reached production.

A ticket describes the request. The reason for a design choice may be in
an RFC, the last failed attempt in a postmortem and the fix in a different
repository. When another engineer takes over, those links determine which
work they can reuse and which checks they need to repeat.

- **Plan a change.** Find the components it touches, who owns them and
  which specifications and decisions apply.
- **Review the work.** Check for existing pull requests, unresolved
  dependencies and rules the change needs to satisfy.
- **Follow a release into production.** Compare the plan with the changes
  included in the release, then trace a reported failure to the deployment,
  code change and follow-up decision.

> Agents should read [AGENTS.md](AGENTS.md) before proposing a change.

## The data model

```mermaid
graph LR
  SpecFile -- specifies --> Epic
  Epic -- contains --> Issue
  Issue -- owned by --> Actor
  Issue -- targets --> Component
  Component -- depends on --> Component
  Decision -- applies to --> Component
  Invariant -- about --> Component
  Issue -- waits for --> ExternalBlocker
  Issue -- implemented by --> PR
  Release -- includes --> PR
  Deployment -- of --> Release
  Incident -- caused by --> Deployment
  Incident -- caused by --> PR
  Learning -- analyzes --> Incident
```

| Work | Records | What to look for |
|---|---|---|
| Define the change | `Epic`, `SpecFile`, `Issue`, `Capability` | The product goal, approved specification and acceptance criteria |
| Find the people and systems involved | `Actor`, `Repo`, `Component`, `Comment`, `Label` | Ownership, dependencies and earlier discussion |
| Review a design | `Decision`, `Invariant`, `Principle`, `Gap`, `Assumption` | Why the team chose an approach, which properties must hold and where the system falls short |
| Coordinate delivery | `Gate`, `ExternalBlocker`, `PR`, `Commit`, `Release`, `Deployment` | Pending approvals, upstream fixes, included changes and rollout history |
| Investigate failures | `Incident`, `Learning` | Affected services, recorded causes and lessons for the next change |

An issue can target a release before anyone writes the code. A pull
request can merge and miss the release. A release can reach preview while
production still runs an earlier version. The [schema](schema.pg) records
these facts separately. An agent checking delivery should report the last
step it can substantiate.

## Branching and merging

A release engineer can ask an agent to reconcile the proposed release
notes with the pull requests in the release. On a graph branch the agent
can attach a discrepancy to the relevant issue. The engineer checks the Git
tag, build and deployment records, reviews the diff and decides whether to
merge the finding. Merging publishes the graph change. Publishing release
notes or deploying code requires a separate action in the source tool.

The [example policy](policies/graph.policy.yaml) lets readers inspect the
record. Writers and admins can write directly to `main` and merge branches.
There is no dedicated agent role here. The team must arrange human review
when an agent uses writer credentials. Keep the graph commit with the
review so a later investigator can read the evidence as it stood then.

## Agents and workflows

| Kind | Job | What to delegate and who decides | Stored queries |
|---|---|---|---|
| Capture | Plan a feature | Compare a request with existing work on the component. After the lead agrees on scope, propose an issue under the right epic. | `issues_for_component`, `create_issue`, `add_issue_to_epic`, `link_issue_targets_component` |
| Capture | Track implementation | Match a Git event to the repository and pull request. Ask the author to confirm which issue it implements and whether it closes it. | `pr_lookup`, `create_pr`, `update_pr_status`, `link_issue_implemented_by_pr` |
| Capture | Record a rollout | Match a deployment receipt to a release and environment. The release engineer checks the outcome and any rollback. | `release_prs`, `record_deployment` |
| Maintain | Triage the backlog | Separate work with no recorded blockers from work needing a dependency check. The lead sets priority and assigns ownership. | `ready`, `blocked_on_upstream`, `issue_owner`, `set_issue_priority` |
| Maintain | Prepare an implementation brief | Collect acceptance criteria, affected components, design decisions and existing work. Ask the owner to settle conflicting instructions. | `issue_detail`, `issue_components`, `decisions_for_component`, `issue_implementations` |
| Maintain | Assess an upstream fix | Compare the shipped version, local pin, workaround and test evidence. The maintainer decides when the team can proceed. | `issue_waits_on`, `assumptions_for_blocker`, `mark_blocker_shipped` |
| Maintain | Review a proposed design | Identify known violations and gaps. The component owner decides whether to change the design or require more evidence. | `unheld_invariants`, `gaps_undermining_invariants`, `decisions_for_component` |
| Act | Implement and test | With repository access and approval, prepare a draft pull request in GitHub or GitLab. Return the commit and CI results for code review. | `issue_detail`, `issue_implementations`, `prs_for_component` |
| Act | Check a release | Compare the planned scope with included changes. Draft corrections and leave disputed claims for the release manager. | `epic_release`, `issue_implementations`, `release_prs`, `add_comment_on_issue` |
| Act | Investigate an incident | Give the on-call engineer the affected services, implicated commits and prior investigations. The incident lead confirms the cause and follow-up. | `incident_components`, `incident_root_cause`, `learnings_for_incident`, `add_learning` |

### Software Factory

In their talk [Building Blocks for Uber’s Software Factory](https://www.youtube.com/watch?v=17-YSUHo6Lk),
Uday Kiran Medisetty and Adam Huda follow a proposed stadium pickup
feature through design, implementation, review and maintenance.
Uber’s engineering post [Running a Software Factory Efficiently at Uber Scale](https://www.uber.com/us/en/blog/efficient-software-factory/)
explains how its AI Context Graph helps agents find services, teams,
design documents and past incidents.

The [worked example](seed.md#software-factory) uses a fictional project
to show what an engineer can delegate when a feature is due to ship.

1. **The engineer defines success.** Give the agent an issue and a candidate
   release. Ask for the applicable design, current implementation, tests
   to check and any reason to wait.
2. **The agent checks work already in progress.** If there is an open pull
   request, inspect that revision before starting another. Return the
   repository, pull request, exact commit reviewed and missing evidence.
3. **A reviewer checks the result.** Compare the change with the acceptance
   criteria and CI results for that commit. Check release membership and
   the deployment environment before announcing availability.
4. **The next engineer can resume.** Leave a finding on the issue with
   the sources, unresolved question and decision owner. Recheck the head
   commit and deployment history if either has moved.

For multi-agent work, the [Agent work queue](../beads/) coordinates claims
on tasks. The [Code graph](../code-graph/) identifies callers and
implementations in an indexed TypeScript revision. For agent evaluation,
[Agent operations](../agent-ops/) connects a run to the instructions it
used and the judgments it received. These are independent cookbooks.
Carry the issue reference, repository and commit, and run ID between tools
when you use them together. The samples have separate data and no automatic
synchronization.

## Data sources

| Source | What to bring into the graph | What stays in the tool |
|---|---|---|
| Linear, Jira or GitHub Issues | `Epic`, `Issue`, `Comment` and ownership links | The live backlog if you keep the tracker |
| GitHub or GitLab | `Repo`, `PR`, `Commit` and `Release` references | Source code, diffs, approvals and merge history |
| Confluence, Notion or design docs in Git | `SpecFile` versions, `Decision` records and links to components | Original documents and review threads |
| GitHub Actions, GitLab CI or Argo CD | `Gate` and `Deployment` records | Logs, test results, artifacts and rollout controls |
| PagerDuty, incident.io or Datadog | `Incident`, affected components and `Learning` records | Alerts, telemetry and the incident timeline |

Choose one place to edit the backlog. The graph can hold issues and
epics directly, or your team can import them from a tracker and retain
its identifiers. Your team supplies the import or sync, the coding
environment and access to each tool. The cookbook ships no connectors,
job scheduler or CI runner.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which accepted decisions are linked to this component? | `decisions_for_component` |
| Which issues pass the initial readiness check? | `ready` |
| Which issues are waiting on a fix upstream? | `blocked_on_upstream` |
| Which spec describes this epic? | `epic_spec` |
| Which pull requests does this release include? | `release_prs` |

## Sample data

[Meridian](seed.md) is a fictional collaborative editor. Its sample contains
102 records and 239 links. On a fresh load you can verify all five answers.

- The sync component has one linked accepted decision to use an RGA-based
  data structure for concurrent editing.
- Five issues pass the initial check, including a flaky sync test and a
  Safari login bug. This check looks for blocking links. It cannot reserve
  work or confirm a dependency has cleared.
- The offline edit queue waits on a fix in the automerge-rs library.
- The offline editing epic has an approved RFC at version 2.1.
- Release 1.4.0 includes pull requests #198 and #205. The incident record
  links the presence memory leak to #205.

Try the [Software Factory review](seed.md#software-factory) with another
reader. The release notes mention offline editing. Can they verify that
it shipped from the recorded pull requests and deployments alone?

## Run it

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Engineering Context Graph cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/engineering-context-graph
```

For [local setup](../docs/local-setup.md), use the folder
`engineering-context-graph` and graph ID `dev`. Follow
[AGENTS.md](AGENTS.md) to review a change on a branch.
