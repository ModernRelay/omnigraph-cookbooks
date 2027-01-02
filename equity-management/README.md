# Equity management

Private companies can use Omnigraph for cap table management and employee
equity administration. Finance and people teams can plan grants, track
vesting and record option exercises. Founders can compare how financing
terms dilute existing holders. At closing, an agent can match each
investor’s commitment to the cash received and the shares issued.

The CFO needs an accurate account of what the company has issued and
what it can still promise. For stock option management, an agent can
check which approved grants still need to come out of the option pool
before the team budgets for new hires. For a financing, it can flag
missing payments. Counsel checks the documents and any exceptions.
The board or its delegate makes the decisions that require approval.

This cookbook can replace an internal stock ledger, grant tracker and
closing spreadsheet. If a provider maintains the official register,
use the same model to check its records and prepare corrections. Keep
signatures, payments and private delivery in the systems that perform
them. The [agent guide](AGENTS.md) gives the checks and handoffs for
each job. For the investor’s side of a financing, from sourcing a deal
to monitoring the portfolio, see [Venture firm](../vc-os/).

## The data model

```mermaid
flowchart LR
  SourceRevision -- Decides --> Proposal
  Proposal -- Offers --> ExerciseTerms
  ExerciseTerms -- ExerciseRight --> Account
  Proposal -- Prices --> ShareClass
  Obligation -- SubscribesTo --> Proposal
  Obligation -- Exercises --> ExerciseTerms
  Receipt -- AppliedTo --> Obligation
  Entry -- Fulfills --> Obligation
  Entry -- PostsTo --> Account
  Account -- RegisteredTo --> Holder
  Account -- ForClass --> ShareClass
```

**Ownership.** Use one graph per issuer. Each certificate, award, warrant
or plan pool has its own `Account`. A transfer has one `Entry` with
signed changes to all the affected accounts. Sum active postings for
the closing day using the evidence known at the chosen time. This lets
finance reproduce an earlier close after a correction. Keep the graph
commit for the exact version the reviewer saw.

**Employee equity.** A `Proposal` records the exact option terms being
considered. Approval can commit part of the plan before the grant posts.
Service records, vesting installments and exercise terms determine which
rights need review when someone leaves. A provider’s reported vesting is
an independent observation. The team still needs to check performance
conditions, amendments and exceptions.

**Financing and settlement.** Each alternative preserves its assumptions,
proposed pool increase and investor allocations. A signed purchase or
exercise creates an `Obligation`. A `Receipt` can fund several obligations,
and several receipts can fund one obligation. Only register postings
change share counts. This makes a short payment and a missing certificate
separately visible.

**Economic rights.** A `Convertible` keeps SAFE or note principal separate
from stock. `ClassTerms` and `ConversionTerms` preserve dated prices,
priority, preferences and conversion rules. For a sale, an agent can
supply the analyst with conversion groups, cash priorities and carve-outs.
The team supplies the model that calculates proceeds. See the
[schema](schema.pg) for units and constraints.

## Branching and merging

An agent can propose an award on an unprotected branch. A writer checks
the exact letter, decision, signature and plan capacity. The reviewer
combines pending work before publication. Two grants can fit individually
and together exceed the budget, even when the branches merge cleanly.

The [sample policy](policies/graph.policy.yaml) allows writers and
administrators to change `main`. The agent cannot merge or delete
branches. Review of the evidence and [business checks](queries/review.gq)
is a team responsibility. They flag a term added after approval, a strike
below the current valuation and an election beyond vested units. The
guide lists [what they leave open](AGENTS.md#what-empty-checks-leave-open).
Publishing a graph revision updates the
internal record. Corporate approval, execution and payment each need
their own evidence.

## Agents and workflows

| Kind | Job | Assignment | Stored queries |
|---|---|---|---|
| Capture | Establish the register | Match one class and its certificates to the provider’s permanent IDs. Reconcile opening balances and isolate unmapped rows. | `set_share_class`, `open_position`, `record_balance`, `reconcile` |
| Maintain | Budget hiring | Subtract approved grants awaiting issue from each plan’s unused reserve. Show which proposed hires would exceed it. | `available_pool`, `pending_grants`, `grant_offers`, `decisions` |
| Act | Issue an option grant | Prepare the terms. Record the authorized decision, acceptance and evidenced pool draw against the same revision. | `propose_grant`, `record_decision`, `record_acceptance`, `issue_grant` |
| Maintain | Review a departure | Match the HR evidence to each award. Find the applicable exercise window and any elections affected by a correction. | `service_vesting`, `exercise_terms`, `departure_windows`, `service_changes` |
| Act | Settle an exercise | Verify the election and funds, post the exchange and confirm the resulting certificate. | `record_election`, `funding`, `settle_exercise`, `deliveries` |
| Maintain | Compare financing terms | Rebuild each pricing denominator, check proposed shares and calculate dilution using the cited model. | `capitalization`, `financing_plans`, `proposed_reserves`, `planned_purchases` |
| Capture | Track a close | Enter each signed tranche and bank receipt. Allocate cash only where the payer and obligation match. | `record_subscription`, `record_receipt`, `apply_receipt`, `receipt_usage` |
| Act | Complete a closing | Identify missing or partial payments. Verify the stock records and post the shares actually issued. | `unpaid`, `funding`, `issue_purchase`, `undelivered` |
| Maintain | Reconcile SAFEs and notes | Separate issued principal from agreements, cash repayments and claims with missing stock. | `outstanding_instruments`, `instrument_endings`, `unmatched_conversions`, `conversions` |
| Act | Correct a statement | Replace the complete event, find affected recipients and check delivery of the corrected revision through the authorized channel. | `replace_entry`, `statement_impact`, `restate_statement`, `statement_deliveries` |

For a departure, the agent first reads the current award and the service
record the issuer relied on. It compares scheduled units with actual
exercises and cancellations. It applies the matching exercise period and
checks any earlier contractual deadline. If HR corrects the departure
date after an exercise settled, the agent brings the affected election,
receipt and stock entry to the administrator. The administrator decides
whether a correction is needed. After a writer accepts it, another agent
can identify affected statements and prepare replacements from the
accepted register.

## Data sources

| Record | Where a correction takes effect |
|---|---|
| Issuer register and internal plans | When Omnigraph is primary, a writer publishes the reviewed changes here. If Carta, Pulley or another administrator owns the register, the administrator corrects it there and verifies a fresh comparison. |
| HR and bank records | HR owns service dates and reasons. Treasury verifies bank transactions. Their teams can synchronize dated revisions into Omnigraph and resolve corrections, deletions and replay. The sample demonstrates explicit entries. It ships no connector. |
| Charter, approvals, agreements and models | Counsel and finance keep the originals. The graph indexes source revisions and clause or row IDs so a reviewer can recover the basis of a decision. |
| Stakeholder statements | The issuer records the reviewed revision and delivery receipt. Use a separate authorized channel. All sample graph readers can inspect every holder, export and draft. |

For comparison, see [Carta’s financing scenarios](https://carta.com/equity-management/cap-table/scenario-modeling/),
[HR integration](https://carta.com/product-updates/hris-integration/) and
[Pulley’s exercise process](https://help.pulley.com/en/articles/9722438-exercise-your-options-on-pulley).
Keep specialist tools for valuation, accounting, tax, payroll and filings.
The cookbook assumes whole units, day-end balances, one continuous service
period and full convertible dispositions. Complex vesting, tender offers,
beneficial ownership, shareholder voting and exit waterfalls need
additional evidence and rules.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which approved grants still count against the hiring budget? | `pending_grants` |
| How many shares, options and warrants are outstanding in each class? | `capitalization` |
| How many scheduled options does the service record support? | `service_vesting` |
| How many shares would each financing proposal give the investor? | `planned_purchases` |
| Which balances disagree with the provider statement? | `reconcile` |

## Sample data

The [fictional issuer](seed.md) has five registered holders, two share
classes, ten accounts, twelve entries, four proposals and two completed
settlements. The June close shows 1,015,000 common shares, 375,000
preferred shares, 30,000 options and 10,000 warrants.

One approved grant commits 60,000 of the 90,000 units left in the plan.
An independent statement reports 100,000. A late return resolves the
only discrepancy and raises the hiring budget from 30,000 to 40,000.
A departing employee’s service supports 50,000 scheduled units, of
which 20,000 were already exercised.

A $500,000 investment buys 250,000 shares in the approved proposal and
275,000 with a larger pool. Only the first purchase closed. Compare the
[public financing cases](seed.md#public-checks), including a
[pool increase](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/edge-14a-pool-top-up/inputs.json)
and the [same investment without one](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/edge-14b-no-top-up/inputs.json).

## Run it

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Equity management cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/equity-management
```

Use graph `equity` in the [local setup](../docs/local-setup.md).
Follow the [agent guide](AGENTS.md) to reconcile the plan and have a
second reader check how much equity the company can still offer.
