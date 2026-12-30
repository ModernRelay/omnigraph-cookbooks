# Research across experiments, findings and decisions

A shared research record for teams testing a hypothesis across experiments.
Ask an AI agent to find results that earlier claims left out and show the
exact source for each one. Researchers review what the evidence means and
record which decisions they made on that basis.

An experiment tracker holds the runs. A project report usually cites a few
of them. When a team repeats a test under different conditions, the next
reviewer needs to know whether the conclusion still holds. This cookbook
sets Omnigraph up to keep the question, the results and the reviewers'
reasoning together across studies.

- **Study coverage.** Start from the hypothesis to find every recorded
  test, including experiments that have yet to report a result.
- **Independent review.** Two reviewers can agree that a result is
  accurate and disagree about how far it generalizes.
- **Corrections.** Follow an earlier value to the claims that cite it
  and the decisions that followed. Check the replacement separately.

> If you are an agent, read [AGENTS.md](AGENTS.md) for the evidence rules,
> sample tasks, permissions and review procedure.

## The data model

```mermaid
graph LR
  Experiment -- tests --> Hypothesis
  Experiment -- performed by --> Person
  Observation -- recorded in --> Experiment
  Observation -- located in --> Artifact
  Reading -- quantifies --> Observation
  Observation -- corrects --> Observation
  Claim -- cites --> Observation
  Claim -- revises --> Claim
  Review -- assesses --> Claim
  Review -- written by --> Person
  Review -- interprets evidence for --> Hypothesis
  Review -- checked against --> Artifact
  Decision -- follows --> Review
  Decision -- made by --> Person
```

| Area | Types | Holds |
|---|---|---|
| Investigation | `Hypothesis`, `Experiment` | A proposed explanation and the questions each test addresses |
| Evidence | `Artifact`, `Observation`, `Reading` | A source revision, the finding at a particular location and any numeric value with its unit |
| Interpretation | `Claim`, `Review` | A conclusion with its citations, each verdict and the reviewer's reasoning |
| Responsibility | `Person`, `Decision` | Who conducted a test, assessed a claim or acted on a review |

A hypothesis can exist before the first test. A finding can exist before
anyone cites it. Each claim needs at least one finding, and a claim can
draw on several experiments. A reviewer can assess the claim without
taking a position on a broader hypothesis.

For lab work, [Biology R&D](../biology-rd/) includes this research model
and its queries. Choose it when you also need a biological registry,
sample inventory, lab notebooks or a record of computational runs.

## Branching and merging

Give each agent its own branch from the same baseline. One can draft a
conclusion while another checks the source files independently. A writer
compares both proposals with the baseline before a three-way merge.

Merging a claim records the proposal. A reviewer gives it a verdict in a
separate step. If the wording or citations change after review, the author
creates a revision. Earlier reviews stay attached to the original claim.
The writer checks this rule in the diff. The branch policy alone cannot
enforce it. Keep the
[review receipt](AGENTS.md#record-the-review-and-brief-the-owner) to
recover the exact citations at that point, even after another merge.

## Agents and workflows

A researcher sets the scope of the investigation and decides what to do
with the results. An agent can assemble the evidence, challenge a draft and
prepare a proposal for review.

| Kind | Workflow | What the agent does | Stored queries |
|---|---|---|---|
| Capture | Register a test | When a study starts, match the proposed explanation to an existing hypothesis or record a new one. Link the question the study addresses. | `hypotheses`, `record_hypothesis`, `record_experiment`, `test_hypothesis` |
| Capture | Import findings | When results arrive, identify the exact export, cite each row and preserve the reported quantity and unit. | `artifact_by_uri`, `record_artifact`, `record_observation`, `record_measurement` |
| Maintain | Check coverage | Before drafting, compare the study list with the recorded tests, including those with no findings. Look for results that no claim cites. | `hypothesis_tests`, `observations`, `uncited_findings` |
| Capture | Propose a conclusion | Draft a claim that states the conditions under which it holds. Attach all the findings it relies on. | `measurements`, `record_claim`, `cite_observation`, `evidence` |
| Maintain | Compare interpretations | When reviewers disagree, separate objections to the reported result from doubts about the broader explanation. | `reviews`, `hypothesis_evidence` |
| Capture | Record a review | With the reviewer's confirmation, record their verdict, their interpretation and any subsequent decision by its owner. | `record_review`, `interpret_evidence`, `record_decision` |
| Maintain | Recheck a correction | When an export changes, link the replacement to the original finding. Propose a new claim if the old wording or citations need to change. | `correct_observation`, `citations_with_corrections`, `revise_claim`, `claim_revisions` |
| Act | Brief the decision maker | When a new test challenges a conclusion, draft a review request listing the evidence, the prior decision and who made it. | `hypothesis_decisions`, `affected_decisions`, `evidence` |

1. Give the agent the hypothesis, the expected studies and the versions of
   the files it may read. Have it list missing or inaccessible sources.
2. Ask it to compare findings before reading the last report. Ask a second
   reader to identify the strongest counterexample.
3. Review the proposed wording and citations against the source rows.
   Resolve differences in scope before a writer merges the branch.
4. Record each person's judgment separately. A new result may justify
   revisiting a decision even if both the earlier claim and review stand.

The agent role can read all studies and write on any unprotected branch.
Only writers and admins can merge. An agent uses its own tools to prepare
messages. Check the destination for an earlier message and get approval
before sending. Graph permissions cannot prevent a send or track delivery.

## Data sources

Keep original files and run logs in the tools that produced them. Use a
versioned location so a reader can open the exact evidence years later.

| Source | Examples | Feeds |
|---|---|---|
| Study plans | A preregistration on OSF, a protocol in Git | `Hypothesis`, `Experiment` |
| Results | MLflow run exports, Jupyter outputs, CSV tables | `Artifact`, `Observation`, `Reading` |
| Reports and review notes | A versioned manuscript, GitHub review comments | `Claim`, `Review`, `Person`, `Decision` |

The cookbook ships no connectors. A person or an agent with access to the
sources uses the stored writes to propose changes. A reference to a file
does not grant permission to read it.

## Questions you can ask

Start from the tests to check coverage. Starting from a report alone
would miss results that no claim cites.

| Question | Stored query |
|---|---|
| Which results from testing this hypothesis are still uncited? | `uncited_findings` |
| Which experiments tested the hypothesis? | `hypothesis_tests` |
| Which source rows did the author cite for this claim? | `evidence` |
| How did reviewers interpret the findings? | `hypothesis_evidence` |
| Which decisions followed those reviews? | `hypothesis_decisions` |

## Sample data

The sample has 19 records and 26 links. A fictional systems team predicts
that adding a fourth page frame can never increase page faults under
first-in, first-out replacement (FIFO). Each test replays the same page
requests with three frames and then with four, starting empty both times.

Give an agent the [two traces](archive/) and the graph. Ask whether the
team should keep its default and which part of the first review still
holds. You can [check the evidence](AGENTS.md#check-the-evidence) offline.

| Question | Answer on a fresh graph |
|---|---|
| Which results are uncited? | Both rows of the [mixed trace](archive/mixed.csv). Adding a frame increased faults from 9 to 10. |
| What was tested? | A repeating four-page cycle and a mixed sequence of five pages. |
| What did the claim cite? | Rows 2 and 3 of the [cycle trace](archive/cycle.csv). Faults fell from 12 to 4. |
| Did the reviewers agree? | Both accepted the cycle result. Alex saw support for the prediction. Riley considered the evidence inconclusive. |
| Which decision followed? | Alex chose four frames for the prototype before the mixed trace arrived. |

The mixed trace is a counterexample to the prediction. The result for
the cycle remains correct. [seed.md](seed.md) gives the published source
for the counterexample and shows how to reproduce all four counts.

## Run it

Paste this prompt into a coding agent such as Claude Code or Codex.

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Research cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/research
```

For a shared graph, follow [local setup](../docs/local-setup.md) with
folder `research` and graph ID `research`. [AGENTS.md](AGENTS.md) explains
how to check the evidence, propose a claim and record a review.
