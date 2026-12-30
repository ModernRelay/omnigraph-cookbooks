# Working on a cap table

Use graph `equity` for one issuer. Verify the target, issuer, authority
for each fact, branch and [permissions](policies/graph.policy.yaml)
before writing. See [local setup](../docs/local-setup.md) and the
[operations](queries/). Anyone with the reader role can see all holders
and drafts. Keep signed files and personal contact details in the
approved source system. Use opaque revision IDs without access tokens.

```sh
omnigraph access --target local-agent --graph equity --branch main
omnigraph queries list --target local-reader --graph equity
```

## Start a register

Ask the controller for the issuer, closing date, knowledge cutoff,
previous accepted commit and the system that owns corrections. Work on
a fresh branch as `act-agent`. Use the same graph throughout the review.

- **New work.** Use `set_share_class` and `set_holder` with permanent
  issuer IDs. Both can change display names. Read `share_classes` and
  `holders` first. Start with `open_position` for stock or a warrant.
  For a plan use `open_pool`, document the reserve with `record_change`
  and use `open_option` for each award. Verify the class, holder and
  plan with `accounts`, `registrations` and `grant_pools`. Opening an
  account alone creates no balance.
- **Existing records.** Start with one closing package, one class and
  an independent statement. Namespace IDs with the issuer, provider
  and permanent registration, security or plan ID. Carry the same
  account through partial activity only if the source does. Open a
  new account for a replacement certificate or balance award. Never
  merge by name or match a conversion by principal alone.
- **Statements.** Preserve the immutable revision and row locator.
  Use `record_balance` for each mapped account and `record_class_totals`
  for a disclosure or dated authorization. Distinguish zero from an
  absent number. Flag unmapped lines outside the register until resolved.
  Reconcile the same population with the source owner before expanding.

## Record the event

Use an immutable transaction ID with its revision as the entry ID.
For a package with several events, use each transaction’s own locator.
For externally sourced work, agree on one authoritative event feed.
Treat a second report of the same transaction as corroboration. Two
different sources can otherwise post the same economic change twice.

| Event | Evidence and posting |
|---|---|
| Issue or reserve | Verify the certificate, warrant or plan authorization. Use `record_change` with the signed change. A stated pool total needs the difference from the prior authorized total. |
| Transfer, grant or exercise | Use `record_exchange` with equal and opposite legs. Debit the original stock, pool or right. Credit the recipient, grant or resulting stock. Match the account IDs and class. |
| Cancellation or repurchase | Debit the affected account. If the provider retires the entire ID, credit any remainder to its replacement in the same entry. Recheck the holder. |
| Plan return | Verify the plan terms and effective date independently. Use `record_pool_return` only with a supported cancellation and explicit authority to return units. |
| SAFE or note | Use `record_convertible` with the investor ID, signed principal in cents and two-decimal currency. On full conversion use `record_conversion` with confirmed shares. Never post the resulting issuance again. Verify payment or repayment separately. |

For more legs, append a complete new `Entry`, its `Cites` link and all
`PostsTo` links in one `--mode append` batch on the branch. Reference
existing accounts and include the source revision if new. See the
[seed format](seed.jsonl). Each account occurs once per entry. Keep
separate events for independent transfers. Divide large imports between
events. If one event exceeds the load limit, stop and review the limit
with the operator. A partial entry can look valid.

For a split, obtain the affected account list and expected closing
balances independently. Check the list against the prior `holdings` and
`available_pool`. Record the documented changes in one entry per class.
Use `reconcile` to find missed or incorrect adjustments. Have a specialist
verify the ratios, rounding and amendments to award terms.

Before writing or after a timeout, read `journal` by entry ID and by
source revision. Compare the locator, dates, kind and every posting.
Check `conversions` and `pool_returns` for associated links. An exact
match is a replay. Keep one copy. Two branches can fail to merge even
when they recorded identical entries. Review any other changes on the
duplicate branch separately. Stop on conflicting evidence.
For an actual correction, record a complete replacement with a new ID
and a later `recorded` time. On that same branch use `replace_entry`
against the current revision. Review the pair together. Never edit a
published posting or change an account’s holder in place.

## Reconcile the sample

Use the [simulated receipt](seed.md#return-receipt) only on a fresh
sample. Check that the cancellation is still pending and the proposed
return is absent from `journal`. Stop if either condition fails.

```sh
omnigraph query pending_returns --target local-reader --graph equity --branch main --params '{"asOf":"2026-06-30","known":"2026-07-02T23:00:00Z"}'
omnigraph query journal --target local-reader --graph equity --branch main --params '{"entry":"return:7"}'
omnigraph branch create review/return --from main --target local-agent --graph equity
omnigraph mutate record_pool_return --target local-agent --graph equity --branch review/return --params '{"entry":"return:7","effective":"2026-06-20","recorded":"2026-07-03T10:00:00Z","pool":"pool:staff","units":10000,"cancellation":"cancel:7","source":"minutes:plan@2","locator":"item:4"}'
omnigraph query reconcile --target local-reader --graph equity --branch review/return --params '{"source":"export:jun@2","known":"2026-07-04T00:00:00Z"}'
omnigraph query available_pool --target local-reader --graph equity --branch main --params '{"asOf":"2026-06-30","known":"2026-07-04T00:00:00Z"}'
```

Hand off the branch and commit. A second reader should find nine
matching lines on the branch and 90,000 units still available on `main`.

## Review a close

1. Fix the graph commit and two cutoffs. `asOf` is the inclusive business
   day. `known` includes journal revisions and instruments recorded by
   that UTC instant. Use the date the register first had the evidence.
   Never backdate knowledge to a signature. For the exact published
   report, also preserve the commit ID and read it with `--snapshot`.
   Display names otherwise reflect the selected graph state.
   For a class ownership percentage, group the holder’s stock accounts
   from `holdings` by class and divide by the matching stock row in
   `capitalization`. Stop if coverage is incomplete or the denominator
   is zero. Show the counts alongside the percentage.
2. Check `reported_balances` against `reconcile`, and `class_reports`
   against `reconcile_classes`. The source revision selects the evidence
   being compared. The knowledge cutoff applies to the journal. Check
   missing rows in both directions. No eligible posting yields no
   computed row. A mapped, fully closed account can have a zero balance.
3. Run every [integrity check](queries/checks.gq) on the combined
   candidate. For `deficits`, get `debit_days` first. Run it once per
   returned day at the same commit and knowledge cutoff. Only a debit
   can introduce a shortfall. Repeat at the latest knowledge cutoff.
   Hold any violation, unexplained difference or missing evidence.
   Confirm approval, the applicable class limit, plan terms, conversion
   amounts and return eligibility with the owner.
4. A writer reviews the diff and merge preview. If either head moves,
   combine the latest changes on a review branch and repeat the checks.
   Reject edits to earlier evidence, reused IDs and unsupported reassignments.
   Only a writer or administrator can merge. Verify the receipt and rerun
   the same reads on `main`. Save the commit, cutoffs and outstanding
   exceptions. Corrections to an external register require its own receipt.

The register uses whole units and closing days. Stop for fractional or
intraday positions, unclear ordering, partial conversions or allocations
that require a payout model. Integer sums are returned as floating-point
numbers. For totals or reported amounts above 9,007,199,254,740,991 in
magnitude, verify the signed postings with exact arithmetic separately.
