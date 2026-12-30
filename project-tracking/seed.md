# Meridian’s project plan

Meridian makes a collaborative editor. All names, dates and work are
fictional. [The sample](seed.jsonl) contains 43 records and 78 links.
One initiative covers two of the four projects. Three teams have 18 issues,
three milestones and three cycles. Five people and one agent participate.
There are three comments and two dated project reports.

Dates use the team’s calendar. Cycle 14 runs from July 1 through July 14,
2026. Event times are UTC. Priority 0 means unset, 1 is urgent and 4 is
low. Issues can have no cycle, project or assignee.

## Review the plan

Use the [featured parameters](site.json) with the [planning reads](queries/planning.gq)
on the original sample. Resolve issue keys with `find_issue`.

| Stored query | Expected result | What to check before acting |
|---|---|---|
| `project_blockers` | The Editor team’s WEB-35 waits on SYNC-42 and SYNC-43, both in Collaboration. | SYNC-43 is also a child of SYNC-42. The two explicit prerequisites each need checking. |
| `triage` | Editor has one report, WEB-47, about intermittent Safari login failures. | `duplicates` already links WEB-48 to it. Check both reports before accepting or splitting the issue. |
| `cycle_plan` | Collaboration has SYNC-40, SYNC-42 and SYNC-43. | SYNC-40 is a flaky convergence test. The cycle spans more work than the replay beta milestone. |
| `delegated_work` | Ravi Menon has delegated SYNC-42 to Orion. | Ravi decides whether the implementation meets the offline replay criteria. No execution receipt is supplied. |
| `project_updates` | Nadia Okonkwo reported the offline project on track on June 10 and at risk on July 2. The latest update comes first. | Compare both reports with the blockers before proposing a new forecast. |

Try the [intake assignment](AGENTS.md#propose-a-plan). Schedule WEB-47
in the Platform cycle on a throwaway branch. `cycle_conflicts` should
identify WEB-47. Unschedule it and select `cycle-editor-14` instead.
Check that the original plan on `main` remains unchanged.

## Review an assignment

For this exercise, suppose Mei agrees that opening a second tab in Safari
should keep the editor signed in. On the intake branch, use `plan_issue`
to record that criterion, set priority 2 and move WEB-47 from `triage` to
`todo`. Assign Mei and delegate the work to Orion.

Compare `delegated_work` on the branch and on `main`. An agent cannot
merge the plan. A writer’s preview still leaves Orion with only SYNC-42
on `main`. After the writer reviews and merges the proposal in the
disposable graph, Orion can also see WEB-47 with Mei as reviewer and
read the agreed criterion with `issue_detail`. No coding job has started.

## Transfer an issue

Suppose the Editor team takes over SYNC-42 and gives it the key WEB-55.
The issue, its discussion and any links to code must survive.

1. On a fresh review branch, resolve SYNC-42 to `tracker:meridian:issue:103`.
   Read `issue_detail` and save `teamLink`. Confirm the new key is unused.
2. Import the team change on that branch with `omnigraph load` in `merge`
   mode. Replace the destination of the existing `IssueTeam` by its exact
   edge ID. The one-line JSONL below applies only to the untouched fixture.
   A real import must use the ID returned by the graph.
3. `cycle_conflicts` now finds the old cycle. Use `unschedule_issue` for
   `cycle-collaboration-14`. Use `change_identifier` with previous key
   SYNC-42 and new key WEB-55. Leave the next cycle open for the new team.
4. Confirm `find_issue` resolves WEB-55 to the original slug and no longer
   resolves SYNC-42. Recheck the assignee, delegate, milestone, comments
   and both blockers of WEB-35. Review the diff and merge preview.

```json
{"edge":"IssueTeam","id":"team:tracker:meridian:issue:103","from":"tracker:meridian:issue:103","to":"team-editor","data":{}}
```

Pass the returned slug and the project from `issue_project` to the
[engineering sample](../engineering-context-graph/seed.md#software-factory).
The original issue ID still finds PR #301. The project ID
`tracker:meridian:project:1` finds the approved offline editing RFC.
The change of backlog gives Editor no ownership of the Documents service.

## Review two plans together

Starting from the original sample, have one proposal make issue 103
wait for issue 107 and another make 107 wait for 103. Use the permanent
IDs with `add_blocker`. Neither proposal contains a loop by itself.
The [combined plan](AGENTS.md#review-the-combined-plan) contains one in
both merge orders. `cycle_conflicts` stays empty because neither team
changed its schedule. Leave the test plans unpublished.

## Verify completion

Resolve SYNC-37. The team accepted the presence fix and marked it done.
Give the release lead `tracker:meridian:issue:105` to check against
deployment manifests. The engineering sample has a preview receipt.
There is no production receipt for this change.
