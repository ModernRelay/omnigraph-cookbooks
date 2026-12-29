# Working with the Engineering Context Graph

Use graph `dev`. Follow [local setup](../docs/local-setup.md) for the
`engineering-context-graph` folder. Read the [workflow table](README.md#agents-and-workflows)
for assignments and [seed.md](seed.md#software-factory) for a worked review.

## Establish the scope

- Confirm the target, graph and branch. Read the deployed schema, stored
  operations and access report. Use the installed Omnigraph skill for syntax.
- With the [example policy](policies/graph.policy.yaml), use `local-reader`
  for investigation and `local-writer` on a review branch for a proposal.
  Writers can write and merge `main`. Arrange a human reviewer before writing.
  The actor in a record describes who did the work. The caller's credential
  determines access.
- Agree where the backlog is edited. If a tracker owns it, match its project
  and issue ID to the graph before updating anything. If the graph owns it,
  reuse the existing issue slug. Similar titles are leads, never enough to
  merge records. Use repository and PR number together. For a review, record
  the full head commit from the Git host.
- Keep the graph commit with your findings. Pin related reads to the same
  snapshot when the record is changing. Before acting, compare the latest
  issue state, code revision and rollout with that evidence.

```bash
omnigraph access --target local-reader --graph dev --branch main
omnigraph schema show --target local-reader --graph dev
omnigraph queries list --target local-reader --graph dev
```

The [example aliases](omnigraph-config.example.yaml) are optional. The
[stored queries](queries/) define parameters and returned fields. Dates
in this graph have day precision. Use the source system to order events
within a day.

## Prepare a change from an issue

1. Run `issue_detail`, `issue_owner`, `issue_comments` and
   `issue_implementations` with the issue slug. Report missing acceptance
   criteria or unclear ownership to the lead. Check existing PRs before
   you open one. `assign_issue_owner` adds a link. It cannot transfer
   ownership or reserve work for an agent.
2. Use `issue_components` to find targets. For each, use
   `issues_for_component` and `prs_for_component` to spot overlap.
   Check the incoming `RepoHasComponent`, `SpecDescribes` and
   `ComponentDependsOn` links separately. They give the repository,
   component specs and direct consumers. A missing link leaves that
   question open.
3. For an epic use `epic_spec` and `epic_release`. If you have only the
   issue, follow incoming `EpicContainsIssue` for membership.
   `issue_parent_epic` checks a different link that affects readiness.
4. Check `decisions_for_component` against incoming `DecisionSupersedes`
   links. The read selects directly linked decisions marked accepted.
   `record_decision` and `supersede_decision` alone leave the original
   status and component links in place. If the replacement is missing
   from the results, give both IDs to the owner for reconciliation.
5. Inspect incoming `InvariantAboutComponent` links and the associated
   guard references. `unheld_invariants` and `gaps_undermining_invariants`
   cover the whole graph. A guard path tells you which check to run. For
   a verdict, obtain the result at the reviewed commit from CI.

Return the issue, accountable engineer, relevant specs and decisions,
existing PRs, affected components, evidence and remaining questions.
A worker's task claim belongs in its queue. A run ID belongs in the
execution system. Preserve both references when handing work over.

## Triage and capture

| Event | Action | Check before continuing |
|---|---|---|
| A new request arrives | Match the source first. Use `create_issue`, `add_issue_to_epic` and `link_issue_targets_component` for missing records. | Verify with `epic_issues`, `issue_components` and `issue_owner`. Ask before assigning a second owner. |
| A worker asks what to start | Use `ready` as a first pass. Check `issue_blockers`, `issue_parents`, `issue_parent_epic`, `issue_gates`, `blocked_by_wait` and `issue_waits_on`. | Retained links can exclude finished dependencies. Check conditional dependencies separately. A priority of zero means unset here. |
| An upstream fix ships | Compare `blocked_on_upstream` with the vendor release and the application's actual pin. Use `assumptions_for_blocker` to locate tests. | `mark_blocker_shipped` records a version. It leaves the wait link, local pin and workaround in place. Require evidence of adoption before announcing clearance. |
| A PR changes | Match `pr_lookup` to the source. Use `create_pr` for a new PR or `update_pr_status` for an existing one. Record implementation and intended closure separately. | `link_issue_implemented_by_pr` and `link_pr_closes_issue` express different facts. Neither updates the issue status. Check the host and acceptance criteria first. |
| A deployment finishes | Match the rollout ID, environment, release, date and outcome before `record_deployment`. Use a separate ID for each attempt. | Check the source receipt for later failures and rollbacks. An issue's target release is only a plan. |
| An incident is investigated | Use `incident_components`, `incident_root_cause` and `learnings_for_incident`. | The cause read follows the implicated PR to its commits. Check direct incident links too. The incident lead confirms cause and resolution before `resolve_incident` or `add_learning`. |

The stored writes cover only part of the model. Creating a release,
commit or incident and attaching a new component decision require a
separately reviewed import. Keep Git, CI, deployment and incident tools
authoritative for their events. Posting, merging code and deploying need
their own permission and an independent check for previous attempts.

## Software Factory review

On a fresh sample, check the issue and release together. These are the
first reads for the [release exercise](seed.md#software-factory).

```bash
omnigraph query issue_implementations --target local-reader --graph dev --params '{"issue":"iss-offline-queue"}'
omnigraph query release_prs --target local-reader --graph dev --params '{"release":"rel-v1-5-0"}'
```

For actual delivery, follow `DeploymentOfRelease` from the deployment to
the release. This read also shows what the release notes claim. An empty
result means the join found no deployment. Check the release itself before
concluding that the release is missing.

```bash
omnigraph query -e 'query rollout($release: String) {
    match { $r: Release { slug: $release } $d deploymentOfRelease $r }
    return { $r.status, $r.releaseNotes, $d.slug, $d.env, $d.outcome, $d.startedAt }
}' --params '{"release":"rel-v1-5-0"}' --target local-reader --graph dev
```

### Propose a finding

Run this once on a fresh sample after checking the discrepancy. In your
own project, use the evidence, author and date of the review. Use a stable
comment slug for this issue, release and review revision.

```bash
omnigraph branch create review/offline-queue --from main --target local-writer --graph dev
omnigraph query -e 'query existing($slug: String) {
    match { $c: Comment { slug: $slug } }
    return { $c.body, $c.createdBy, $c.createdAt }
}' --params '{"slug":"cmt-offline-v150-review-1"}' --target local-reader --graph dev --branch review/offline-queue
```

Continue only if the slug is unused and the issue has no equivalent finding.
If the branch exists, inspect it first. Reusing a node slug can overwrite
fields and repeating an unkeyed link can add another copy. For an uncertain
write, check the receipt, comment, author and issue links before any retry.
If the same finding is already present, return its reference. If the
evidence changed, use a new comment that cites the earlier one.

```bash
omnigraph mutate add_comment_on_issue --target local-writer --graph dev --branch review/offline-queue \
  --params '{"slug":"cmt-offline-v150-review-1","issue":"iss-offline-queue","actor":"agent:orion","at":"2026-07-10","body":"Ravi, please verify the offline beta before release. PR #301 is open and absent from v1.5.0. The only recorded deployment is to preview."}'
omnigraph query issue_comments --target local-reader --graph dev --branch review/offline-queue --params '{"issue":"iss-offline-queue"}'
omnigraph branch diff review/offline-queue --into main --target local-reader --graph dev
omnigraph branch merge review/offline-queue --into main --dry-run --target local-writer --graph dev
```

Expect one comment linked to the issue and its author. The issue owner,
status and release membership must be unchanged. Save the commit and pass
the diff and preview to the reviewer. Stop before merging. After an approved
merge, verify the comment on `main` and recheck any changed evidence.

## Search and imports

Load the sample once into an empty graph. For later imports review identity,
unique fields and link duplication on a branch. Keep decisions, commits,
deployments, learnings and comments as historical records by convention.
The schema permits keyed upserts. Never overwrite an earlier account to
make it match a later one.

Semantic search needs a configured query provider and populated vectors.
See [cluster.yaml](cluster.yaml), the [embedding guide](https://github.com/ModernRelay/omnigraph/blob/v0.18.1/docs/user/search/embeddings.md#offline-file-pipeline)
and [live updates](../docs/local-setup.md#live-updates). Check coverage and
whether the search was exhaustive. The sample has no embeddings. Use exact
identifiers and links to check for prior work.
