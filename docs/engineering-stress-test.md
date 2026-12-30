# Stress testing project tracking and engineering context

The [tracker](../project-tracking/) should own the plan a team accepts.
The [engineering graph](../engineering-context-graph/) can link to the work
as soon as it has a stable ID. In a GitLab milestone, engineering could
reference all 1,545 records. Promoting them to plans would have required
decisions about ownership, state and project scope that the export left open.

## What changed after the stress test?

The [relationship audit](engineering-ontology.md#audit-by-decision) explains
the changes to the default model. We replayed captured inputs against the
revised cookbooks on disposable graphs. This was a deterministic replay of
existing records and explicit mapping rules. The independent agent trials
below measured the earlier version.

| Replay | Result with the revised cookbooks |
|---|---|
| Kubernetes directory | `team_roles` preserved all 152 positions across 142 person–team pairs. Two mapped SIG IDs recovered 11 positions. The directory alone supplied no membership links. |
| Kubernetes features | Both merge orders agreed on two issues and 24 cited PRs. The checklist alone established no implementations, exact release targets or rollouts. A third issue retained two distinct references to one PR. |
| GitLab milestone | All 1,545 permanent IDs and URLs survived replay. `work_reference` distinguishes an unknown ID from known work with no recorded change. |
| GitHub Actions | `pr_checks` isolated the failure on the current SHA. Omitting its revision link hid that result from the exact check while `pr_gates` still exposed both attempts. |
| Online Boutique | Both directions recovered all 20 calls. Returning the endpoint ID made two synthetic aliases distinguishable. The importer still has to reconcile them. |
| GitHub and Cloudflare | All four incidents, 19 affected service pairs and four findings survived replay. No responder or causal PR was inferred. |

The [local checker](../scripts/check-cookbooks.py) uses smaller fictional
cases to exercise combined plans, a resolution before mitigation, an
unmapped component, conflicting flags, a finding on the wrong revision
and a preview-only fix. The dependency loop check is a reviewer step.
The incident mutation guards its own write. Imports still need the
chronology read.

The remaining sections report the **original trials** at `fe2fc7c`.
Operation names and failure descriptions there refer to that baseline.

## Can independent agents combine their work?

Two writers independently encoded the same snapshot of
[Kubernetes sidecars](https://github.com/kubernetes/enhancements/issues/753).
A third agent read their graphs without the export or the writers’ notes.
Both imports yielded the same issue, SIG Node, assignee and 13 merged PRs.
Each writer could replay its own work with no net change.

| Trial | Identical records across writers | Successful merges | What a reader would see |
|---|---:|---:|---|
| Original instructions | 50 of 57 | 0 of 4 | Matching IDs, conflicting issue and repository fields, different release targets |
| Normalize the original titles, label sets and repository names | 54 of 57 | 4 of 4 | Three exact release targets from one writer survive either order |
| Fresh pair with explicit field and evidence rules | 54 of 54 | 4 of 4 | All 13 PRs. No exact release inferred from a minor version |
| Same fresh pair on [Pod topology spread](https://github.com/kubernetes/enhancements/issues/3094) | 48 of 48 | 4 of 4 | All 11 PRs. The same rule for release targets |

One trial compares both cookbooks, each merged in both orders on fresh
branches. A record is a typed node or link, including all supplied fields.
The denominator is the union of their identities. JSON property order and
row order are immaterial. List order counts. The first pair shared all 23
node identities. The tracker disagreed over a trailing space and label order.
Engineering disagreed over the names of three repositories.

The second row changes only formatting in the original imports. One writer
had turned the minor target 1.33 into the specific release v1.33.0. The
other had withheld it. A clean merge preserved that unsupported assumption.

The fresh writers used numeric GitHub IDs qualified by repository and kind,
trimmed titles, sorted unique labels, verbatim issue bodies and the short
repository name with the full path in `githubRef`. Both used the snapshot day
as a local catalog date where required update dates were missing. Both
required direct evidence for a specific release target. Combining the two
features in either order yielded two work references, 24 PRs, three repos
and five releases, equal to a single deduplicated load.

An unknown work ID and a known reference without changes both returned no
implementations. A separate lookup distinguished the cases. Registering
an existing reference with a null URL cleared its previous locator.

## Which decisions belong to the tracker?

**Ownership.** The [GitLab 17.9 group milestone](https://gitlab.com/groups/gitlab-org/-/milestones/108)
sample covers [one project](https://gitlab.com/api/v4/projects/278964/issues?milestone=17.9&scope=all&per_page=100&order_by=created_at&sort=asc).
The 16 nonempty pages contained 1,474 issues, 70 tasks and one incident.
Of the 1,545 records, 77 have
[multiple assignees](https://docs.gitlab.com/user/project/issues/multiple_assignees_for_issues/).
Taking the first would drop 93 of 1,536 assignments and make the choice
depend on input order. A [two-person issue](https://gitlab.com/gitlab-org/gitlab/-/work_items/37416)
failed a direct import. Competing assignments also conflicted in both merge
orders. That protects the [single accountable person](https://linear.app/docs/assigning-issues)
the tracker promises.

**Admission.** The full forced import failed without partial writes. Of
1,544 closed records, three were explicitly marked duplicates and four
carried other closure reasons. One paired `workflow::complete` with
[`closed::cannot reproduce`](https://gitlab.com/gitlab-org/gitlab/-/work_items/496668).
These are the filters in the narrower trial, applied in order.

| Assumption or condition | Records left |
|---|---:|
| Keep issues only | 1,474 |
| Require closure with `workflow::complete`, `closed::complete` or `closed::duplicate`, excluding other closure reasons | 965 |
| Use exactly one `group::` label as a team proxy | 947 |
| Accept at most one assignee | 907 |

All 907 replayed cleanly. Two carried duplicate status without a canonical
link and both appeared in `unresolved_duplicates`. These are provisional
mappings. A team still has to approve the routing and what its labels mean.

A separate trial kept all 80 reported assignments for the 40 issues held
back at the last step, leaving accountability undecided. Removing the assignee
limit instead made `assignee` return two accountable people on the example.
Keep one owner. Retain the source list separately where the job requires it.
Likewise, a [group milestone](https://docs.gitlab.com/user/project/milestones/)
spanned 440 epics in this sample. There was no basis for selecting one as
its tracker project.

**Open work.** Kibana’s [grid migration](https://github.com/elastic/kibana/issues/301740)
and [follow-up work](https://github.com/elastic/kibana/issues/309328) gave
13 issues, 11 parent links and four explicit prerequisites. All links
survived the import. The trial used a team label and left the parent with two
assignees unassigned pending a decision. Mapping open to triage sent 12 items
to intake. Mapping open to backlog sent all 12 to `unplanned`. The team
needs to choose which queue receives open work.

**Concurrent planning.** We added synthetic prerequisites to the real trees.
Two acyclic proposals merged into a loop. All five standard review reads
remained empty. `cycle_conflicts` checks team scheduling. To detect dependency
loops, run a topological check on all `planning_links` in the combined
candidate, including other projects. Recheck if either branch moves. This
caught two- and five-issue loops in both orders and accepted a valid chain.
A revision precondition stopped a stale individual mutation. It gives no
equivalent guarantee for a branch merge. The loops were test inputs. The
original Kibana dependencies were acyclic.

Replaying intake after a planning decision reset priority, state and
acceptance criteria. Omitting a retired dependency from a merge-mode load
left the old link in place. Separate initial intake from subsequent edits.
Require evidence of removal or a complete, scoped snapshot before deletion.

## What did the changes deliver?

**Contribution.** The reader had to parse the checklist to distinguish five
code entries from eight proposal and docs entries. An ad hoc join of 13 PRs
to three targets through the issue produced 39 combinations, 26 absent from
the checklist. A [third feature](https://github.com/kubernetes/enhancements/issues/3695)
lists PR 136602 under two headings. A single role field lost one heading in
either write order. Keying entries by work, PR, stage and role preserved all
26 entries over 25 PRs. Requiring those fields broke plain imports. Retain
the source checklist unless readers need to query individual assignments.
Even then, the claim is that the checklist lists the PR. For example,
[PR 121307](https://github.com/kubernetes/kubernetes/pull/121307) describes
validator work. Its precise contribution to sidecars remains unverified.

**Plan history.** The sidecar stable target moved from
[1.30](https://github.com/kubernetes/enhancements/blob/0dc6db753668b2e7fc515d82963abbe0ba1a79f4/keps/sig-node/753-sidecar-containers/kep.yaml)
to [1.32](https://github.com/kubernetes/enhancements/blob/56e3e45ecba3cea9b290590d4b8e1ae69a7fcac9/keps/sig-node/753-sidecar-containers/kep.yaml)
to [1.33](https://github.com/kubernetes/enhancements/blob/2a8c6cb81e744ed3d85b6a651ed9d099a5bf86c1/keps/sig-node/753-sidecar-containers/kep.yaml).
In a trial using a synthetic document approval state, graph commits recovered
all five imports. A late import still overwrote the latest value. A dated
observation per source revision and stage answered 15 historical questions
in each arrival order. The clock here was when the PR merged.

**Check results.** On [uv PR 24185](https://github.com/astral-sh/uv/pull/24185),
one workflow [passed on an earlier revision](https://github.com/astral-sh/uv/actions/runs/50951645427)
and [failed on the observed head](https://github.com/astral-sh/uv/actions/runs/50955611205).
`pr_checks` returned both. Filtering by the full head SHA isolated the failure.
The [earlier run’s nested PR record](https://api.github.com/repos/astral-sh/uv/actions/runs/50951645427)
also pointed to the newer commit. Using that field to import the pass put
it on the wrong revision, even after filtering. Bind each attempt using the
run’s own `head_sha` and check it against the commit’s check suite. Omitting
the failed run or leaving its commit unlinked gave identical results. Verify
coverage before treating an empty match as evidence about a check.

**Release evidence.** All ten sampled code merge commits were ancestors of
the corresponding tags. Seven PRs appeared in the published changelogs.
For example, the [v1.33.0 notes](https://github.com/kubernetes/kubernetes/blob/v1.33.0/CHANGELOG/CHANGELOG-1.33.md#L1061)
name PR 129731. The [earlier v1.29.0 tag](https://github.com/kubernetes/kubernetes/compare/fab0d7657410025ad36041141c27b2c5e2413b6f...v1.29.0)
lacks that merge commit. Encoding both ancestry and changelog mentions as
`ReleaseIncludesPr` silently returned ten listed PRs in either merge order.
Neither source proves that a service ran an artifact.

**Deployment history.** The [TypeScript website sample](https://api.github.com/repos/microsoft/TypeScript-Website/deployments?environment=github-pages&per_page=50)
had 50 GitHub Pages requests, 35 revision/environment pairs and 238 status
events. Of 47 requests with a success event, 46 later became
[inactive](https://docs.github.com/en/rest/deployments/statuses). Three
requests had unknown outcomes. Keeping request and status IDs preserved
all 238 events. The capture lacked a confirmed service and release mapping.
Making release optional admitted 47 attempts with a synthetic service and
timing assumptions. The existing `service_deployments` read then hid all 47.

**Feature flags.** Kubernetes declared the sidecar flag off by default in
[1.28](https://github.com/kubernetes/kubernetes/blob/v1.28.0/pkg/features/kube_features.go#L1148),
on in [1.29](https://github.com/kubernetes/kubernetes/blob/v1.29.0/pkg/features/kube_features.go#L1195)
and locked on in [1.33](https://github.com/kubernetes/kubernetes/blob/v1.33.0/pkg/features/kube_features.go#L1749).
These three source defaults give no observations of a running service.
In a control, one observed setting gave zero, one or two rows from
`flag_history` depending on how many capabilities the flag controlled.
Reading settings and capabilities separately kept one row in all three cases.

## Which callers need testing after an API change?

Four source files in Google’s [Online Boutique demo](https://github.com/GoogleCloudPlatform/microservices-demo/tree/097f332bca595d1fa12c1550cf993467bbf5dab3)
contained 20 distinct caller, provider and method combinations. Both
`service_callers` and `service_dependencies` recovered all 20 on first
load and replay. Expanding the 14 service pairs to every declared method
added eight unsupported calls. For the [product catalog](https://github.com/GoogleCloudPlatform/microservices-demo/blob/097f332bca595d1fa12c1550cf993467bbf5dab3/protos/demo.proto#L71-L74),
two callers used GetProduct, two used ListProducts and none of the four
files called SearchProducts. Runtime traffic remains unknown.

A second synthetic ID for the same operation produced two identical rows
in each read. Key endpoints by provider and fully qualified method. Include
the endpoint ID when auditing duplicates. Check the receiver in source
code too. One [GetAds invocation](https://github.com/GoogleCloudPlatform/microservices-demo/blob/097f332bca595d1fa12c1550cf993467bbf5dab3/src/frontend/rpc.go#L123-L126)
calls the client and the next reads a field on the response.

## Who was responsible?

The [Kubernetes directory](https://github.com/kubernetes/community/blob/01105cd0f38a29be72fee2e37290c8fd6876d622/sigs.yaml)
listed 152 leadership assignments across 33 groups and 119 logins. Membership
retained 142 pairs. Ten pairs held both offices. A role-qualified link kept
all 152 assignments. [One chair remained after leaving the tech lead role](https://github.com/kubernetes/community/commit/180a8fc64c1a858a4b3bf718de7c58fbad9bb76f).
The old role required explicit removal.

The independent directory and tracker imports chose different IDs for
the same SIGs. The work ID brought back all 24 PRs, but the two team lookups
both missed. Mapping the two SIG identities recovered 11 leadership roles.
Only one of the two assignees was a listed leader in the corresponding group.
The directory supplies no full roster or service ownership.

## Can an incident be reconstructed?

Four incidents from [GitHub](https://github.blog/news-insights/company-news/github-availability-report-april-2024/)
and [Cloudflare](https://blog.cloudflare.com/18-november-2025-outage/)
yielded 19 incident–product pairs. Public products stood in for services.
GitHub printed the same heading time for two incidents. A timestamp key
lost one on successive imports. Persisting a distinct ID for each source
section retained both. Cloudflare reported two dashboard impact windows.
A trial keyed each observation separately and recovered both windows.

`resolve_incident` accepted a synthetic resolution at 13:05, earlier than
the recorded mitigation at 14:30. A trial guard required resolution at or
after onset and mitigation. It passed six timing cases and retries. A separate
read caught three deliberately invalid imports and flagged none of the four
real incidents. A mutation guard alone leaves bulk imports unchecked.

## Scope and repeatability

The original 2026-12-30 run used local, disposable graphs, cookbook commit
`fe2fc7c9b048c2e09af1b7a09801d840ce0b016d` and Omnigraph 0.18.1. Eleven
subagents participated, including two independent writer pairs and one blind
reader. The reader made 182 calls to shipped queries and 22 ad hoc reads.
The first pair had the cookbook instructions. The second also had a field
mapping and explicit evidence rules. Both pairs used the same model family.
The two issues follow similar templates. These results measure this workload
and leave cross-model reliability open.

Tests used disposable local stores and served fixtures. The
[tracker policy](../project-tracking/policies/graph.policy.yaml) lets agents
propose work on unprotected branches. The
[engineering policy](../engineering-context-graph/policies/graph.policy.yaml)
has no corresponding agent role. The writer used for engineering imports
can change and merge into main. Human review there relies on team practice.

For a new run, freeze the source responses before distributing them. Keep
source answers outside the writers’ context. Save the first records, replay
them in reverse order and combine independent branches in both orders.
Compare the resulting facts against the source, including claims that should
remain unknown. Then replay after a real change. Record newly introduced
controls separately. The [evaluation guide](ontology-evals.md) describes
the protocol and the [design notes](engineering-ontology.md) cover the
smaller regression cases in the repository checker. The alternatives above
ran only on disposable graphs.
