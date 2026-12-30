# Reproducing the FIFO comparison

The [seed](seed.jsonl) contains 19 nodes and 26 edges. The researchers,
reviews, dates and prototype decision are fictional. The four counts come
from replaying the page requests in the two CSV files. Their headers count
as row 1. Each file represents one source revision.

The [cycle](archive/cycle.csv) repeats four pages three times. The
[mixed trace](archive/mixed.csv) uses the sequence in the
[UC Irvine operating systems slides, page 11](https://newport.eecs.uci.edu/~doemer/eee_uci_edu/06w/15810/Lecture7_ch09.pdf#page=11).
It illustrates [Bélády's anomaly](https://research.ibm.com/publications/an-anomaly-in-space-time-characteristics-of-certain-programs-running-in-a-paging-machine).
Giving a FIFO system more space can increase page faults.

## Replay the traces

A frame holds one page. Start with empty frames for each row. A request
for a resident page leaves the queue unchanged. A miss counts as a page
fault. Bring the requested page in and, if necessary, evict the page
that arrived first.

Use the page requests in each CSV row to recompute the fault count.
Check it against the reported value before comparing the two rows.

| Experiment | Row 2, three frames | Row 3, four frames | Change |
|---|---|---|---|
| `cycle` | 12 | 4 | 8 fewer faults |
| `mixed` | 9 | 10 | 1 more fault |

## What the graph says before the proposal

| Read | Expected answer |
|---|---|
| `hypothesis_tests` for `fifo-capacity` | The cycle and mixed experiments both test the hypothesis that a fourth frame never increases faults. |
| `evidence` for `cycle-improvement` | `cycle-3` and `cycle-4` point to the two rows of the cycle CSV. |
| `hypothesis_evidence` for `fifo-capacity` | On May 2 Alex and Riley both accepted the cycle comparison. Alex judged it supportive. Riley judged it inconclusive for the general case. |
| `hypothesis_decisions` for `fifo-capacity` | Alex chose four frames for the prototype after the first review. |
| `uncited_findings` for `fifo-capacity` | Both mixed readings were available on May 3. No recorded claim cites either one. |

For the [counterexample exercise](AGENTS.md#propose-a-counterexample),
cite both mixed readings in a separate claim. The cycle claim and reviews
should stay intact. On the proposal, the uncited list should be empty
and the new claim should have no verdict. A later review or decision
requires its own record.

## Other reads on a fresh load

| Read | Input | Expected answer |
|---|---|---|
| `hypotheses` | none | One prediction, `fifo-capacity` |
| `experiments` | none | `cycle` and `mixed` |
| `contributors` | `cycle` | Alex Roy |
| `artifact_by_uri` | `archive/cycle.csv` | `cycle-v1`, available May 1 |
| `observations`, `uncorrected_observations` | `cycle` | Two findings, neither replaced |
| `measurements` | `mixed` | 9 and 10 page faults |
| `findings` | none | All four observations with their experiment and source row |
| `citations` | none | Two links from `cycle-improvement` |
| `experiment_results` | `cycle` | The claim `cycle-improvement` |
| `affected_claims` | `cycle-4` | The same claim |
| `source_impact` | `cycle-v1` | Both observations the claim cites |
| `reviews`, `judgments` | `cycle-improvement` for `reviews`, otherwise none | Both reviews of the cycle comparison |
| `decisions`, `affected_decisions` | `cycle-4` for `affected_decisions`, otherwise none | `prototype-default` |
| `corrections`, `revisions`, `review_checks` | none | No corrections, claim revisions or checklist answers |
| `citations_with_corrections` | `cycle` | No citations to corrected observations |
| `claim_revisions` | `cycle-improvement` | No successor |
