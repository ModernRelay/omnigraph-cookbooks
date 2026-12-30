# Project and issue tracking

Product managers and engineering leads use this tracker to decide what to
build, who will do the work and what could delay delivery. A project can span
teams. Each issue belongs to one team, and its assignee can delegate work to an
AI agent while remaining responsible for the result.

A customer request might involve three teams with different schedules.
The product lead needs one view of the outcome, while each team needs a
short list of what it has agreed to do next. The same issues support both
views. A triage agent can propose assignments and resolve duplicate
reports. Once a lead approves the plan, coding agents can pick up their
issues, acceptance criteria and reviewers directly from Omnigraph.

Use this cookbook if you want Omnigraph to own the backlog you would
otherwise manage in [Linear](https://linear.app/) or Jira. If you plan to
keep your tracker and want to connect issues to running services, start
with the [Engineering Context Graph](../engineering-context-graph/).
You can use either cookbook independently. When you use both, pass
[permanent issue and project IDs](../docs/engineering-ontology.md#what-crosses-the-boundary)
between them.

> Agents should read [AGENTS.md](AGENTS.md) before proposing changes.

## The data model

```mermaid
graph LR
  Project -- contributes to --> Initiative
  Project -- led by --> Person
  Milestone -- belongs to --> Project
  ProjectUpdate -- reports on --> Project
  Issue -- in project --> Project
  Issue -- for milestone --> Milestone
  Issue -- belongs to --> Team
  Issue -- scheduled in --> Cycle
  Cycle -- planned by --> Team
  Issue -- assigned to --> Person
  Issue -- delegated to --> Agent
  Issue -- blocked by --> Issue
  Comment -- discusses --> Issue
```

| Work | Records | How to read them |
|---|---|---|
| Choose outcomes | `Initiative`, `Project`, `Milestone` | A project has a lead and can contribute to several goals. Milestones mark checkpoints within the project. |
| Plan a team’s work | `Team`, `Cycle`, `Issue` | Every issue belongs to one team. Project, milestone and cycle are independent planning decisions. |
| Make a handoff | `Person`, `Agent`, `AssignedTo`, `DelegatedTo` | One person can be accountable while one agent helps. Triage can leave an issue unassigned. |
| Explain a delay | `BlockedBy`, `SubIssueOf`, `DuplicateOf`, `Comment` | A prerequisite holds up another issue. Breaking work into smaller issues does not create dependencies. |
| Report progress | `ProjectUpdate` | Keep each dated assessment. Count work in each state from the issues themselves. |

A team can move a request to another backlog and change its visible key.
The issue’s permanent ID keeps discussion, dependencies and engineering
evidence attached through the move.

## Branching and merging

An agent proposes the next cycle on a branch. The team lead compares the
plan with capacity, checks dependencies and reviews assignments. The
[sample policy](policies/graph.policy.yaml) lets an agent open a branch
and change any unprotected branch. Only writers and admins can change
`main` or merge. Readers can inspect the proposals.

The [schema](schema.pg) rejects two assignees, two teams or two cycles
on one issue. The reviewer checks that the cycle belongs to the right
team, the milestone belongs to the same project and every delegate has
a human reviewer. Two proposals can each be feasible and together make
issues wait on one another. Check the [combined plan](AGENTS.md#review-the-combined-plan)
before merging. A merge publishes the plan. Starting a coding job or
sending an update needs separate authorization.

## Agents and workflows

| Kind | Job | What to delegate and who decides | Stored queries |
|---|---|---|---|
| Capture | Triage feedback | Match a report to prior issues. Propose a duplicate or [file the request](AGENTS.md#file-a-request) with its team and source. | `issue_search`, `find_issue`, `triage`, `mark_duplicate` |
| Capture | Define a project | Turn an approved objective into a project, lead and checkpoints. The product lead confirms scope and dates. | `create_project`, `link_initiative`, `create_milestone`, `scope_issue` |
| Maintain | Plan a cycle | Compare the team backlog and current commitments with available capacity. The team chooses what fits and checks work carried over. | `team_backlog`, `cycle_plan`, `schedule_issue`, `cycle_conflicts` |
| Maintain | Coordinate dependencies | Check the combined plan for loops across projects. Ask the owner before dropping a canceled prerequisite. | `project_blockers`, `planning_links`, `assignee`, `remove_blocker` |
| Maintain | Review progress | Compare counts and open dependencies with the previous report. The lead approves a new assessment. | `project_scope`, `project_progress`, `project_updates`, `report_health` |
| Act | Delegate an issue | Propose a person to review the result and an agent to do the work. After approval, the agent reads its assignment and acceptance criteria from the tracker. | `assign_issue`, `delegate_issue`, `delegated_work`, `issue_detail` |
| Act | Review completed work | Check the submitted result and its evidence with the assignee. End the delegation and update the issue after acceptance. | `delegated_work`, `issue_comments`, `end_delegation`, `transition_issue` |

### Handoff to engineering

1. A triage agent proposes the criteria, assignee and delegate on a
   branch. A lead checks the plan and a writer merges it. A preview
   leaves the accepted assignments unchanged.
2. The coding agent reads `delegated_work` on `main` and uses the issue ID
   to check `issue_detail` and `issue_project`. It can use the issue ID
   and any project ID in the [engineering graph](../engineering-context-graph/#software-factory)
   to find project specifications, affected systems and existing changes.
   Check the Git host for work already underway before starting a job.
3. The assignee reviews the change at a specific revision. Record the
   outcome on the issue. The release lead checks the deployed artifact
   and feature availability separately before announcing a launch.

A delegation is a planning decision. If several workers compete for a
task, [Agent work queue](../beads/) handles exclusive claims and leases.
The tracker has no dispatcher. Keep execution receipts in the worker
system and reference them from the issue.

## Data sources

| Source | Bring into this tracker | Keep in the source |
|---|---|---|
| Linear or Jira export | Teams, people, objectives, projects, cycles, issues, comments and links | Original IDs and archived history for reconciliation |
| Support inbox or customer conversations | A proposed `Issue` and a permitted source reference | The conversation and access controls |
| Product reviews and planning meetings | Acceptance criteria, priorities, milestones and dated assessments | Notes and documents supporting the decision |
| GitHub, GitLab and coding tools | A `Comment` with the reviewed revision or run link | Diffs, reviews, logs and execution history |

After a move from another tracker, make plan changes here. If the team
still plans in the original tracker, leave approval there and index its
issue IDs in the engineering graph. The sample includes no two-way sync.

The model follows Linear’s distinction between [team issues](https://linear.app/docs/creating-issues),
[cross-team projects](https://linear.app/docs/projects) and
[delegation](https://linear.app/docs/assigning-issues). It covers the shared
planning record. Your team supplies the import, interface, notifications
and integrations. The example has fixed workflow states, manual cycles
and graph-wide read access. A rollout that needs private teams, automatic
rollover or custom workflows needs additional work.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which issues are holding up this project? | `project_blockers` |
| What new reports need triage? | `triage` |
| What did the team commit to this cycle? | `cycle_plan` |
| Who is accountable for work delegated to agents? | `delegated_work` |
| How has the project lead’s assessment changed? | `project_updates` |

## Sample data

[Meridian](seed.md) is a fictional collaborative editor. The sample has
43 records and 78 links, including 18 issues across three teams.

- The conflict UI waits for both the offline queue and the replay test.
- The Editor team has one Safari login report to triage.
- Collaboration’s cycle includes the queue, replay test and a flaky sync test.
- Ravi Menon is accountable for the queue and has delegated work to Orion.
- The lead’s assessment moved from on track in June to at risk in July.

Try the [team transfer](seed.md#transfer-an-issue) and see whether a new
reader can still find the original implementation after the key changes.

## Run it

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Project and issue tracking cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/project-tracking
```

For [local setup](../docs/local-setup.md), use the folder
`project-tracking` and graph ID `tracker`. Follow [AGENTS.md](AGENTS.md)
to propose a change on a branch.
