# Omnigraph ontology evaluations — implementation handoff

## Start here

Build a repeatable way to compare **any ontology** against the work people and
agents need it to do. Start with Omnigraph as the execution backend. The
evaluation contract should make sense independently of a particular graph
language, domain, or candidate design.

The user's central question is whether independent agents and models given
the same information will write it the same way, understand each other's
writes and leave a coherent record when their work is combined. Treat this
as a first-class property called **consistency**. Multi-agent convergence
is one way to measure it.

Your assignment is to challenge the framework below, implement a small
working comparison, run it and use its failures to refine the design.
Preserve a reproducible counterexample for each recommendation. A useful
outcome can be a tie or a result that overturns our current preference.

This is a design brief. The 12 evaluations, workload format and runner are
proposals. The earlier experiments at the end of this document are narrower
and already ran. No general-purpose evaluator or new CLI command is implied.

## What makes a design better?

For a specified workload, prefer the simplest representation that preserves
every required distinction, enforces the applicable rules and remains
economical through the next five changes of the same kind. Correctness comes
first, then simplicity, then performance within required budgets.

Make illegal states unrepresentable where possible. Keep one authority for a
fact and derive cheap alternative views. Name concepts by what they mean.
Let independent properties vary independently. Treat cases as data. Before
generalizing, compare the specific and general forms, list what each gives up
and identify real cases the general form serves. A reusable abstraction must
reduce ongoing liability across those cases. Count work moved into adapter
code, prompts, migrations and human reconciliation.

There is no workload-independent best ontology. A current directory and an
auditable history can legitimately have different requirements. Freeze the
decisions, readers, permissions, observable evidence and budgets first.

## Derivation and limits of the six dimensions

Let W be possible domain histories, R representable states, E_a an encoder
used by actor a and D_b an interpretation by actor b. Let Q specify the
questions and the distinctions that matter. A history can include incomplete,
contradictory or inaccessible reports. An assertion that someone said X
can be valid even if X is false.

| Dimension | Required property | Minimal failure witness |
|---|---|---|
| Fidelity | Reading E_a(w) recovers the answers justified by w under Q. | Two histories need different answers but collapse into one state. |
| Integrity | Every accepted write and transition respects the declared invariants. | A prohibited state is reachable, or a valid boundary case is refused. |
| Consistency | Equivalent inputs across actors yield compatible canonical facts. Another actor can interpret them correctly. | Two agents use incompatible paths for the same fact. |
| Composability | Combining compatible parts preserves their meaning and supports new joint questions. | Each module works alone but integration duplicates the authority for identity. |
| Evolvability | Changing requirements or representations preserves all obligations still in force. | A migration loses evidence needed to explain an old decision. |
| Economy | Minimize resources needed over the workload's lifetime. | A primitive can be removed without loss or compensating complexity. |

For compatible inputs, encoding their combination should agree with combining
their encodings. For evolution, migrating an old encoding should agree with
encoding the transformed history under the new contract, restricted to what
can actually be known. Never invent missing historical data.

These six are an operational hypothesis. Preservation under changes of actor,
decomposition and time is a common idea behind several dimensions. A smaller
formal account might use coverage, validity, invariance and cost, or simply
correctness under a workload and cost. The six are useful only if they
isolate different failures and remedies.

Test the framework itself. Try to fail one dimension while passing the other
five under fixed definitions. Seek an unacceptable design that passes all
six. Check if a dimension follows from the others. Document any overlap,
missing scope or counterexample before changing the definitions. Examples
alone cannot prove minimality or exhaustiveness. Keep applicability explicit.
For example, restrict confidential facts to authorized readers when that is
a workload requirement. Test for leakage as a hard failure.

## Define the answer before implementing the candidate

Keep these four artifacts separate.

1. **Workload.** Domain facts and events, source IDs, uncertainty, reader
   roles, clocks, legal operations, equivalent inputs, meaningful differences,
   invariants and a sequence of future requirements.
2. **Oracle.** Independently authored expected answers, acceptable evidence,
   required rejection behavior and permitted equivalences. Include cardinality,
   units, ordering when meaningful and the distinction between unknown, absent,
   disputed, inaccessible and explicitly false.
3. **Candidate.** Schema, ingestion and resolution rules, queries, constraints,
   policies, documentation, migration code and any supporting application logic.
4. **Runner.** Execute a scenario on a disposable graph, collect changes and
   answers, evaluate them independently, then report the smallest failing case.

An agent sees its task, authorized facts and assigned guidance. Keep answers,
other branches and hidden cases out of its context. Do not let candidates
decode expected results from fixture IDs or special-case scenario names.
Use independent reviewers for ambiguous labels. Preserve unresolved cases
separately. An implementation bug, unavailable service, wrong oracle and
ontology limitation need different diagnoses.

### First fixture to implement

This illustrative JSON is intentionally independent of node and edge names.
Use integer basis points for one share class in this example. The limit is a
fixture rule, not a universal ownership rule.

```json
{
  "case": "two-holders",
  "scope": "one fully allocated class of voting shares",
  "facts": [
    {"id":"f1","holder":"p1","company":"o1","bps":6000,"effective":"2025-01-01","source":"s1"},
    {"id":"f2","holder":"p2","company":"o1","bps":4000,"effective":"2025-01-01","source":"s1"}
  ],
  "question": {"operation":"holders","company":"o1","as_of":"2025-01-02"},
  "oracle": {
    "unordered_rows":[["p1",6000],["p2",4000]],
    "witnesses":{"p1":["f1"],"p2":["f2"]}
  },
  "attempt":{"operation":"allocate_additional","company":"o1","holder":"p3","bps":1,"effective":"2025-01-02"},
  "expected_effect":"reject_without_change"
}
```

Use separate fixtures for a permitted allocation up to exactly 10,000,
a repeated report, a second source reporting the same holding and a disputed
report. A conflicting report can be admitted as evidence without changing
accepted allocations. A partial date must retain its precision. If the first
model cannot do this, record the gap rather than silently enriching the input.

## The twelve evaluations

| ID | Test | Procedure and primary observations |
|---|---|---|
| E01 | Competency questions | Query the graph for independently specified answers and witnesses. Score exact answers, precision, recall, required unknowns and avoidable abstentions. |
| E02 | Distinction preservation | Vary one meaningful fact in paired worlds. Test one identity with aliases versus two namesakes, ownership versus custody, repeated event versus duplicate report. Require both correct answers. |
| E03 | Invalid states | Generate invalid mutations and valid boundary controls for each invariant. Try all supported entry points including bulk writes. Record acceptance, rejection reason, enforcement layer and partial effects. |
| E04 | Transitions | Exercise transfer, deletion, retry, reassignment, split, merge and concurrent edits. Check every committed state and whether conflicts are resolved or surfaced according to contract. |
| E05 | Multi-agent agreement | Run independent writers and blind readers. Compare canonical correctness, structure, identity, merge results, instruction dependence and cross-model retrieval. See protocol below. |
| E06 | Transformation invariance | Paraphrase, change serialization, partition batches, reorder independent events, replay and add irrelevant context. Check equivalent final answers and preserved evidence multiplicity. Preserve causal ordering. |
| E07 | Primitive combination | Compose legitimate combinations, including repeated and nested relationships. Check closure and invalid combinations. Count special cases and new definitions. |
| E08 | Module integration | Exercise A and B separately, then A+B and B+A where applicable. Recheck existing answers under unchanged assumptions and require new cross-module queries. Count identity collisions, bridges and regressions. |
| E09 | Unseen requirements | Freeze the candidate and reveal changes one at a time. Record which requirements work unchanged, modified definitions, adapter edits, migrations and total effort. |
| E10 | Historical preservation | Reconstruct earlier answers after corrections, schema changes and source replays. Separate effective time from time learned. Record lost facts, future leakage and intentional changes. |
| E11 | Ablation | Remove or merge one primitive, property, constraint, materialized view or instruction. Rerun the suite including negative controls. Account for replacement work and interacting removals. |
| E12 | Total cost | Measure schema and query complexity, write amplification, adapter code, human intervention, tokens, retries, bytes, latency and maintenance effort under comparable conditions. |

For E08 try Beads + Agent Ops + Code Graph. Can one work item be linked to
several attempts and their code changes without losing the individual runs?
For E09 start with a single owner, then reveal multiple holders, fractional
interests, temporal changes, disputed sources and indirect interests. This
published sequence is for development. Reserve different sequences for
unseen tests.

## E05 protocol — agents sharing a graph

1. Freeze a starting graph, policy, task and reference time. Give independent
   writers isolated branches or fresh copies. No shared conversation,
   generated examples from peers or access to scoring code.
2. Vary model family, capacity, reasoning effort, sampling, paraphrase,
   ingestion order and context. Repeat conditions independently. Hold other
   variables constant when attributing an effect. Record model versions,
   prompts, tool budgets, trial counts, seeds where supported and failures.
3. Compare guidance levels cumulatively. L0 schema, L1 descriptions, L2
   stored operations, L3 visible examples from the graph, L4 full cookbook
   and agent guidance. Keep the underlying state fixed. Report confounds
   when schema annotations or mandatory permissions cannot be separated.
4. Evaluate the committed changes. Check identity reuse, type choice, keys,
   relationships and direction, property normalization, decomposition,
   precision, evidence, mutation selection and update semantics. Distinguish
   equivalent views from duplicate independent authorities.
5. Give a different reader the same question against each writer's graph.
   Hide the writer's reasoning. Test a fixed reference query separately.
6. Merge independent writes in both orders where applicable. Compare with
   a single correct write, then repeat with genuinely distinct sources and
   conflicting facts. Preserve distinct evidence. Record conflicts, silent
   overwrites and retries. Never auto-resolve legitimate disagreement.

Report semantic correctness, canonical structural agreement and operational
merge behavior separately. Normalize incidental internal IDs and unordered
rows only under predeclared rules. Preserve meaningful identity and duplicate
multiplicity. Pairwise agreement is agreeing unordered writer pairs divided
by all eligible pairs for that task. Report failed attempts separately and
include them in end-to-end success denominators. Zero eligible pairs means
unmeasured. All writers making the same mistake yields high agreement and
low accuracy. A canonical representation is justified by the contract,
not by the most popular model output.

Use deterministic adapters to test the harness first. Label them as such.
They provide no evidence about actual model agreement. Obtain authorization
for any new paid runs or external data transfer as required by the environment.

## Decision rule and evaluator validation

Declare hard requirements and budgets before running. Fail a candidate on a
critical violation such as silent identity loss or unauthorized disclosure.
Treat an unexecuted requirement as unverified. Measure coverage as well as
accuracy so a model cannot win by abstaining. Report per-task denominators,
per-domain scores, worst domain and uncertainty. Avoid counting correlated
pairs of writers as independent trials. Hold out whole domains, sources and
later requirements. Never reuse development examples as blind evidence.

Among passing candidates compare costs and change locality. Keep a Pareto
front when trade-offs are unresolved. Do not average a critical failure away.
Use the same resources, inference budget, engine and permitted operations.
Separate observed maintenance costs from forecasts. A domain-specific type,
a constrained generic relation and a reified relationship are all legitimate
candidates. Test each on its merits. Our preference for composable typed
primitives is a hypothesis.

Deliberately break the candidates. Hide an answer for E01, collapse aliases
for E02, drop uniqueness for E03, permit a forbidden transition for E04,
create competing write paths for E05, remove replay keys for E06, forbid
a valid combination for E07, duplicate identity across modules for E08,
hardcode a limit for E09, overwrite history for E10, add a redundant field
for E11 and shift complexity into an adapter for E12. Verify the intended
test detects each defect. Include unchanged controls. Report missed defects
and exclude provably equivalent mutations with a reason.

## Implementation sequence and acceptance criteria

1. **Orient.** The research checkout was ModernRelay/omnigraph-cookbooks
   at 821468a on lab-notebook-cookbook. Verify the current branch and
   instructions. Read AGENTS.md, relevant cookbook guides, the pinned CLI's
   Omnigraph skill and its references, especially schema design. Inspect
   .omnigraph-version, docs/local-setup.md, scripts/check-cookbooks.py,
   its qualify and journey functions and check_archive_identity. Preserve
   the existing cookbook qualification flow. Reuse its isolated environments
   and fixture conventions. Decide whether the long-lived runner belongs
   with the engine or the cookbooks before adding permanent infrastructure.
   A standalone evaluation contract does not require a new service.
2. **Build a thin deterministic comparison.** Start with the ownership case
   above and a second unrelated workload such as work-item assignment.
   Compare at least two actual encodings on the same facts and questions.
   Separate case files, candidate adapters, execution and scoring. Keep
   expected results out of the adapter inputs. Use temporary local roots,
   isolated operator homes and explicit targets. Never run destructive
   negative cases on shared graphs. Inspect uncertain writes before retry.
3. **First usable slice.** Implement E01, E02, E03, E05, E08 and E09.
   Cover the full path from input through persisted state to readback.
   Add E06 replay controls immediately. Include one independently composed
   module, a held-back change and an intentionally defective candidate.
   If multi-model access is unavailable, ship the trial interface, report
   E05 as pending and still complete the deterministic work.
4. **Expand.** Add stateful E04, remaining E06 transformations, E07, E10,
   E11 and E12. Include concurrent branch tests separately from batch
   permutations. Test multiple cookbooks across engineering, personal
   knowledge, operations, research and commercial domains. Keep the core
   runner free of domain-specific conditionals.
5. **Deliver.** Supply one documented local command, tests, a human-readable
   comparison and machine-readable results. Record candidate and engine
   revisions, workload ID, transformation, role, seed, expected and observed
   answers, evidence, status, costs and a replayable minimal failure. Separate
   pass, fail, unsupported, not applicable, unrun and execution error.
   Check that a clean checkout reproduces the deterministic results and
   fails for known defects. Include the design alternatives and limitations.
   Only after the runner earns its keep propose CLI or schema-design skill
   integration. The exported local skill is generated by the pinned CLI.

Before declaring a winner, explain what result would reverse the choice.
Keep the test data, runner and domain adapters small enough to review.

## Prior evidence and its limits

The work began with a lab notebook cookbook and a comparison to existing
lab tools. Its useful general lesson is that interfaces can be rebuilt over
a shared graph, while ambiguous identity and lost evidence are expensive to
repair. Keep general knowledge separate from specialized domain records.
The following are development cases, not universal results.

| Experiment | Observed | What remains unproven |
|---|---|---|
| Published notebook replay | 30 notebooks indexed, seven fully executed, three reduced smoke tests, 20 indexed only. Two additional dev-box replays. Input CSVs yielded no claims via direct lookup. Curated dependency paths recovered four and two. | Private discovery history, complete replication and automatic extraction |
| Six Zenodo families | 12 releases, 78 visible file occurrences and three restricted records. A repeated path with changed checksum overwrote the prior report under an endpoint-only key. A checksum-qualified key preserved both. | Which report is correct, immutable bytes and who knew what when |
| Five discovery cases | Three dev boxes compared the baseline and two artifact relation variants. Both variants recovered ten curated dependency paths using a Python join. A local typo test accepted a free-text role and rejected it with either a typed edge or an enum. | General architectural superiority, query-only performance and independent LLM agreement |
| Identity collision | In 392 session references both cohorts reused 16 labels. Scoping by cohort preserved 32 subject references at the individual level. | General identity resolution across unrelated sources |

The other cases included six myoglobin revisions, 36 atlas notebook paths,
publication metadata for a replication and a correction that the publisher
later disavowed. These were inventory and targeted checks. Synthetic reviews
and reassignment tested missing cases. Do not claim full end-to-end replay.
Earlier packages include a 16-pair test specification, not 16 scored passes.

Sources and baseline
- [Cookbook snapshot](https://github.com/ModernRelay/omnigraph-cookbooks/tree/821468a/lab-notebook)
  and [PR 67](https://github.com/ModernRelay/omnigraph-cookbooks/pull/67)
- [Levy notebooks](https://github.com/dattalab/spontaneous-behavior-reflects-individuality-not-estrous/tree/3579dcbb267f871b7d2dc50f112d4e129eb389cd)
  and [data](https://doi.org/10.5281/zenodo.7622958)
- [Versioned archive example](https://zenodo.org/records/7992926)
  and [publisher notice](https://www.nature.com/articles/s43587-023-00543-6)

The optional portable handoff contains Discovery-benchmark.zip (start with
README.md, EVALUATION.md and pairs.tsv), Release-audit.zip (release identity
tests) and Discovery.zip (notebooks, data, replay instructions and attribution).
Extract them into separate directories. Read the included licenses and review
code before execution. No package is required to start the general evaluator.

## Questions for the next agent

- Which distinctions are semantic, which need canonical storage and which
  should remain free implementation choices?
- Can the consistency test expose a high-agreement wrong answer and a
  low-structural-agreement correct one without treating them as equivalent?
- Can the runner distinguish a bad schema from bad guidance or an adapter
  doing all the real work?
- Does three-way composition expose failures missed by pairwise tests?
- Which proposed dimensions or evaluations can be removed without losing
  a distinct failure witness? What unacceptable design passes the suite?
