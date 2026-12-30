# Cap table management

Finance teams can use Omnigraph to manage a private company’s cap table
with AI agents. Track who holds shares and options, check how much
remains in each equity plan and reconcile the register before a financing
or board meeting. An agent can investigate a discrepancy, propose a
correction and show how it changes the numbers. The controller decides
which entries to accept.

A board report can be accurate given the records available at the time
and still need a correction later. Ask for the same closing date twice,
once with the evidence available at the meeting and once with what the
team knows now. Follow the difference to the certificate, grant or
closing document that explains it.

The [agent guide](AGENTS.md) walks through a reconciliation. The register
can replace a spreadsheet used to track transactions and prepare ownership
reports. Keep the systems you rely on for approvals, signatures, payments
and communications with shareholders.

## The data model

```mermaid
flowchart LR
  Entry -- PostsTo --> Account
  Entry -- Cites --> SourceRevision
  Entry -- Replaces --> Entry
  Account -- RegisteredTo --> Holder
  Account -- ForClass --> ShareClass
  Account -- DrawsFrom --> Account
  Entry -- Converts --> Convertible
  Convertible -- Investor --> Holder
  SourceRevision -- ReportsBalance --> Account
  SourceRevision -- ReportsClassTotals --> ShareClass
```

**Identify the holdings.** Use one graph per issuer. A `Holder` is a
registered stakeholder. Two holders can have the same name. An `Account`
represents one stock certificate, option grant, warrant or plan pool in
one `ShareClass`. A pool has no holder. A signed `Convertible` records
a SAFE or note separately. Count shares only once a closing record
identifies the stock actually issued.

**Reconstruct a balance.** An `Entry` contains all the signed changes
for one event. A grant reduces a pool and creates options. An exercise
uses rights and increases stock. A cancellation reduces rights. A
separate entry records whether and when units returned to the pool.
Look at the postings together when a transfer has several recipients.

**Explain what changed.** Each entry cites a `SourceRevision` and a
locator within it. A correction replaces the whole entry. The original
remains available. A statement can report balances or class totals
without causing any movement. This makes it possible to find differences
even when the issuer and the provider agree on the total number of shares.

## Branching and merging

The [graph policy](policies/graph.policy.yaml) lets `act-agent` read the
register and propose changes on an unprotected branch. Only a writer or
administrator can merge into `main`. All four roles have access to the
entire register, including drafts. Give that access only to people and
agents who can see every holder.

Before accepting a change, the controller checks the source, the diff
and the combined balances. Two proposed grants can each fit the
remaining pool and together exceed it. A clean merge preview checks
graph conflicts. Run `deficits` on the combined proposal for each date
in `debit_days`. This catches shortfalls that a later increase can hide.

The reviewer runs the [checks](queries/checks.gq) and decides whether
the evidence is sufficient. The policy does not run those checks. When
Omnigraph owns the register, a merge accepts the accounting record.
Issuing a security or sending money requires separate authority and
evidence from the system that carried out the action.

## Agents and workflows

| Kind | Workflow | Assignment | Stored queries |
|---|---|---|---|
| Capture | Start a register | Match permanent stakeholder and class IDs to the issuer’s records. Open the accounts for the certificates and plans. | `set_holder`, `set_share_class`, `open_position`, `open_pool` |
| Capture | Record stock activity | Check an issuance, transfer or repurchase against the source. Record its legs together and verify the new holdings. | `journal`, `record_change`, `record_exchange`, `holdings` |
| Capture | Track employee equity | Match a grant to its plan. Record the draw and any later exercise. Check the recipient and remaining reserve. | `open_option`, `record_exchange`, `wrong_recipient`, `available_pool` |
| Maintain | Prepare an ownership report | Add each holder’s stock certificates within a class. Divide by outstanding stock of that same class at the same close. Show the quantities behind each percentage. | `registrations`, `holdings`, `capitalization` |
| Maintain | Prepare a financing | Match signed notes and SAFEs to closing records. Identify missing dispositions before counting the resulting shares. | `record_convertible`, `pending_conversions`, `record_conversion`, `conversions` |
| Maintain | Reconcile a statement | Compare each row with the register at the same close. Escalate missing accounts and differences in quantity. | `record_balance`, `reported_balances`, `reconcile`, `journal` |
| Maintain | Check a stock split | Compare the affected certificates, awards and reserves with the prior close. Verify the new balances against the approved schedule. | `holdings`, `available_pool`, `journal`, `reconcile` |
| Maintain | Review a class | Check outstanding shares against an external total and the authorization documented for that date. | `record_class_totals`, `class_reports`, `reconcile_classes`, `capitalization` |
| Act | Restore plan capacity | Verify the plan allows a return and find its effective date. Propose the credit and check for a duplicate or excess. | `pending_returns`, `record_pool_return`, `pool_returns`, `excess_returns` |
| Act | Correct a prior close | Record the replacement in full. Link the prior entry, compare the old and new views and tell the controller which reports changed. | `replace_entry`, `corrections`, `deficits`, `holdings` |

For a plan reconciliation, give an agent the provider statement and the
approved plan records. If the provider shows more units available, the
agent can check for cancelled options. It needs evidence of a return
before crediting the pool. Another reviewer can follow the proposed
entry to the cancellation, check the quantity and effective date and
verify the result against the same statement. After a writer merges,
the next agent can use the accepted reserve to review a proposed grant.

## Data sources

| Source | What the team keeps and who connects it |
|---|---|
| Issuer register and board records | Finance maintains account IDs and the accepted journal. Counsel verifies governing documents and retains signed originals. Store a stable revision ID and line or clause reference. |
| [Carta](https://carta.com/equity-management/cap-table/) or another equity platform | If the platform is authoritative, the administrator corrects it there first. Import the new record for comparison. Keep its execution and shareholder workflows wherever the team uses them. |
| [HR system](https://support.carta.com/kb/guide/en/how-to-review-hris-updates-to-stakeholder-information-on-carta-2LR96HKOHq/Steps/3724564) | People operations supplies changes to employment status. An administrator checks the award terms and the resulting transactions before changing balances. |
| [Open Cap Format](https://github.com/Open-Cap-Table-Coalition/Open-Cap-Format-OCF) and filings | The importer matches security IDs and resulting certificates. A filing can supply totals by series even when individual positions are unavailable. |

The cookbook supplies no connectors, ongoing synchronization, investor
portal or execution service. It covers whole units and one-for-one
exercises. Teams still need their own vesting, valuation, tax, payment
and legal review processes. The register does not price a conversion,
compute fully diluted ownership or model exit proceeds.

## Questions you can ask

| Question | Stored query |
|---|---|
| How many shares, options and warrants are outstanding in each class? | `capitalization` |
| What does a particular registered holder own? | `holdings` |
| How much remains available for new grants? | `available_pool` |
| Which balances disagree with the provider statement? | `reconcile` |
| Which signed SAFEs and notes have no recorded conversion? | `pending_conversions` |

## Sample data

The [fictional sample](seed.md) has five holders, two share classes,
nine accounts, two convertible instruments and twelve journal entries.
At the June close, using evidence through July 2, the register shows
1,015,000 common shares, 375,000 preferred shares, 30,000 options and
10,000 warrants. One of two holders with the same name has 415,000
common shares across two certificates, or 40.89% of outstanding common
stock. The same holder also has 30,000 options.

Eight of nine statement lines agree. The plan has 90,000 units
available. The provider reports 100,000. A late return record explains
the difference. A SAFE converted into 125,000 of the preferred shares.
A $75,000 note has no recorded conversion.

The [public examples](seed.md#public-checks) cover two multiyear
ledgers, two Open Cap Format examples and two issuers’ filings.
They are separate checks on the design. The seed contains only fiction.

## Run it

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Cap table management cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/cap-table
```

Use graph `equity` in the [local setup](../docs/local-setup.md).
Follow the [agent guide](AGENTS.md) to reconcile the plan. Have a
second reader verify the earlier close.
