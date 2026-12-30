# Working in the project tracker

Use graph `tracker` for the plan a team agrees to, from intake through
acceptance. Read the [README](README.md) and [local setup](../docs/local-setup.md).
Confirm the target, run `omnigraph schema show` and `omnigraph queries list`
for this graph, and check `omnigraph access` on the intended branch.
The [policy](policies/graph.policy.yaml) lets `act-agent` propose changes
on unprotected branches. A writer or admin reviews and merges.

## Resolve the work first

- Identify the workspace, source, object kind and permanent ID. Use
  `<source>:<workspace>:<kind>:<id>` as the issue or project slug.
  Preserve the origin if the team adopts this tracker. For new work
  allocate the ID once and share it with other writers before retrying.
- Resolve a visible issue key with `find_issue`. Check the returned slug
  with `issue_detail` and inspect `issue_comments`. Stop if the key was
  reassigned or two sources disagree. The title search in `issue_search`
  only suggests candidates.
- Read `issue_project`, `issue_milestone` and `issue_cycle` independently.
  Any can be empty. Check the available options with `projects`,
  `milestones` and `team_cycles`.
- The [schema](schema.pg) enforces key uniqueness within a type and
  requires four parts in an issue or project slug. Verify the source ID
  and preserve it across imports. Use directory IDs for teams, people
  and agents. A name match alone is insufficient. Import missing directory
  records before assigning.
- Check the branch head and existing values before each write. A keyed
  insert can update a record. After an uncertain response, reread the
  target and its links. Reuse the same ID and values for the same event.
  A different report, comment or health assessment gets its own ID.

## File a request

Check both the permanent ID and the display key. If an issue exists,
compare its source and team and use the planning operations for edits.
Replaying the initial report after work has started could reset the plan.

For a new issue, load the issue and team link together in one JSONL file
with `omnigraph load` in `merge` mode on a review branch. Give the link
the ID `team:` followed by the permanent issue slug. For example, a new
report after the sample would look like this.

```jsonl
{"type":"Issue","data":{"slug":"tracker:meridian:issue:120","identifier":"WEB-59","title":"Refresh the session when a tab wakes","status":"triage","priority":0,"createdAt":"2026-07-11"}}
{"edge":"IssueTeam","id":"team:tracker:meridian:issue:120","from":"tracker:meridian:issue:120","to":"team-editor","data":{}}
```

The schema requires exactly one team. The writer supplies the stable
link ID so independent imports agree and a later transfer can retain it.
A generated ID would make two identical proposals conflict. Verify the
ID returned by `issue_detail`, the team and one row in `triage` for the
new request. If another writer chose a different team, resolve the
disagreement with the team leads before merging.

## Propose a plan

On the [sample](seed.md), start with `triage` for `team-editor`. Read both
Safari reports, confirm the canonical issue is unassigned and check that
Mei has agreed to review the work. In the local demo, propose that assignment
on a fresh branch.

```sh
omnigraph branch create review/intake --from main --target local-agent --graph tracker
omnigraph mutate assign_issue --target local-agent --graph tracker --branch review/intake \
  --params '{"issue":"tracker:meridian:issue:116","person":"act-mei"}'
omnigraph query assignee --target local-reader --graph tracker --branch review/intake \
  --params '{"issue":"tracker:meridian:issue:116"}'
```

Expect one person, Mei Lin. Agree on [acceptance criteria](seed.md#review-an-assignment)
and record them with `plan_issue`. If the team approves a delegate, use
`delegate_issue` with `agent:orion`. Check `delegated_work` and the
[review queries](queries/review.gq) on the same branch. Have a writer
inspect the diff against `main`, preview the merge and recheck the plan
if the baseline changed. Return the branch, changed IDs, expected result
and any unresolved questions. Leave publication to the reviewer.

## Decisions and stop conditions

| Assignment | Evidence and action | Stop or escalate when |
|---|---|---|
| Triage a request | Read the source report, reproducer and prior discussion. Use the intake procedure above or link a confirmed repeat with `mark_duplicate`. | Similar wording is the only evidence, the canonical issue is itself a duplicate, or the source cannot be shared. |
| Plan a project | Confirm the lead, goal, target date and scope. Compare `roadmap`, `milestones` and `project_scope`. Use `plan_issue` for priority, criteria and state. | The lead has not accepted the scope, or the expected state no longer matches. Zero affected records means reread. |
| Plan a cycle | Compare `unplanned` and `cycle_plan` with available capacity. Use `unschedule_issue` before rescheduling. Check the [team transfer](seed.md#transfer-an-issue) for a change of team. | The cycle belongs to another team, the dates are invalid or capacity is unknown. |
| Resolve a dependency | Check `planning_links` across projects. Follow prerequisites back from the proposed blocker before using `add_blocker`. | The link would close a loop, point to itself, or rely on a canceled or duplicate prerequisite. Ask whether to replace or drop it. |
| Report progress | Compare `project_progress`, `project_blockers` and `project_updates`. Record a new `report_health` with the actual author, time and reasoning. | A completion count conflicts with the owner’s assessment. Surface both to the lead. |

## Review the combined plan

1. Have a writer create a disposable candidate from the current baseline
   and merge the proposals under review into that candidate. Keep `main`
   unchanged. Resolve conflicts with the affected teams.
2. Run `cycle_conflicts`, `milestone_conflicts`, `unowned_delegations`,
   `unresolved_duplicates` and `stale_duplicate_links` on the candidate.
   Resolve every row. The first query checks scheduling by team.
3. Read **all** `planning_links` on the candidate. Treat each prerequisite
   as preceding its issue. Repeatedly remove issues with no remaining
   prerequisite. If any remain, trace a loop through the outstanding
   links and return it to the owners. A single project can hide a loop
   that crosses teams. An incomplete read leaves the plan unverified.
4. Review the combined diff and preview the merge. Check the heads again
   before publishing. If either side moved, rebuild and repeat. This is
   a reviewer procedure. Omnigraph can merge two individually valid
   plans that together create a dependency loop.

To move an issue between projects, use `clear_milestone` and
`remove_from_project` with the prior IDs. Confirm the new scope before
selecting a new checkpoint. To reopen a duplicate, remove the exact
link with `remove_duplicate_link` and change the state from `duplicate`.
Review the complete change on one branch.

## Delegate and accept

Confirm a person owns the issue and agrees on acceptance criteria. Set
the criteria with `plan_issue` before publishing a delegation. The worker
can read `delegated_work` on `main` to find its issue ID and reviewer.
At the same tracker revision, use that ID with `issue_detail` and
`issue_project` and find its prerequisites in `planning_links`. Stop if
the plan changed, the criteria are missing or the delegation ended.
For software work, request [engineering evidence](../engineering-context-graph/AGENTS.md#prepare-an-implementation)
with the issue ID and any project ID. A project spec can guide work without proving
issue acceptance. Inspect prior attempts before any dispatch.
Graph permissions grant no authority to launch jobs or contact people.

Return the run link, revision and findings for the assignee to check.
Record the outcome with `add_comment`. Use `end_delegation` and
`transition_issue` after review. Keep the assignee when a delegate leaves.
A release announcement needs separate evidence from the deployment system.
