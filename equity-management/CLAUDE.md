# Operating the equity register

Work in graph `equity` for **one issuer**. Confirm the issuer, target,
branch, assigned role and whether this team owns the register. Use the
[setup guide](../docs/local-setup.md), [policy](policies/graph.policy.yaml)
and [stored operations](queries/). Check the live grants and signatures.

```sh
omnigraph access --target local-agent --graph equity --branch main
omnigraph queries list --target local-reader --graph equity
```

The agent can propose changes on unprotected branches. A writer or
administrator merges. Everyone with reader access can see and export
the entire issuer, including draft statements. Never give holders this
role to serve their statements. Keep names, account details and private
documents in approved systems where possible. Use opaque references.
No graph role grants signing, payment, delivery or corporate authority.

## Establish identity and evidence

1. Ask for the permanent issuer IDs, the authoritative source for each
   fact, the closing day, knowledge cutoff and accepted graph commit.
   Read `holders`, `share_classes`, `accounts`, `registrations` and
   `grant_pools`. An unknown ID needs resolution. A known account can
   have no posting yet. Never join registrations by name.
2. Use an assigned permanent ID verbatim. If there is none, agree on a
   namespace before work starts. For imported events use
   `<provider>/<revision>/<transaction>`. Use the immutable file or
   feed revision as `source` and the upstream row ID as `locator`.
   For a bank payment use its permanent transaction ID as `receipt`,
   even when the bank includes it in another export. Keep one ID per
   election, purchase tranche, receipt and resulting certificate.
3. Before a write and after an uncertain outcome, read by ID and source.
   Compare the complete record, endpoints, amounts, units, dates and
   locator. On an exact match keep the existing record. If another
   branch has the same change, compare both and publish one. Duplicate
   inserts or merges can fail. Stop on a mismatch. A different import
   of the same economic event is supporting evidence, never a second
   transaction. Ask the source owner to resolve competing matches.
4. Start new work with `set_holder`, `set_share_class`, `open_position`
   for stock or a warrant, `open_pool` for a plan and `open_award`
   for a right or stock granted under that plan. Opening an account
   creates no balance. A reissued certificate gets a new ID. Keep old
   IDs when only the label changes.
5. For a migration, start with one class, a plan, a statement and the
   movements behind them. Check the incorporation date, event ordering,
   authority, currencies, plan rules, strike and date conventions,
   security references and every resulting ID against the originals.
   Keep a source inventory of mapped, excluded and disputed rows.
   Compare it and the first close with the controller before scaling up.
   Missing source data can pass every structural check.

Check changes against the source's own rules before importing. If a
provider reports a new plan total, subtract the previous total to find
the change. Hold a claimed increase that lowers the total. Verify the
authority for any repricing. For a split, list the affected certificates,
reserve, outstanding awards, warrant strikes and conversion terms. Obtain
the adjustments or evidence that each is unaffected. The register can
balance even when an entire group of adjustments is missing.

Use whole shares or underlying units, integer cents in a two-decimal
currency, trillionths of a currency unit for strikes and valuations,
and 10,000 basis points for 100% or 1×. For a class price use the reduced
fraction in currency units, including the denominator for a whole price
(`2/1`). Reduce and compare exactly before writing. Regex checks the
shape only. Use the issuer's documented rounding rule once, at the step
where it applies. Stop on unsupported fractional postings or intraday
ordering. Check large sums separately from the individual integer rows
when intermediate or final totals can exceed 9,007,199,254,740,991.

## Decide what is available to grant

Read `available_pool` and `pending_grants` at the same `asOf` day,
`known` UTC instant and graph commit. The sample reserves every approved,
unissued option grant. Subtract the commitments once per pool. Check
`decisions` and `implementations` before counting them. Compare with
the applicable class authorization and plan. Escalate competing approvals
on one award, a shortfall or an unknown limit. Recheck after combining
branches and at all relevant approval, withdrawal and posting dates.

For a new option use `propose_grant` with a new proposal and terms ID.
Record each installment with `add_vesting_step` and the relevant clauses
with `set_exercise_period`. Check `grant_offers`, `vesting_schedule` and
`schedule_totals` against the actual letter. Confirm the class, purpose
and validity of a valuation before using it. Use `record_valuation` to
index a dated report. Use the exact purpose `grant pricing` for the value
behind option strikes, or `unsupported_strikes` will not find it. Review
ties and missing expiry dates with its owner.

Bind `record_decision` to the exact proposal reviewed by the authorized
party. Require a new proposal and decision if any approved fact changes,
including an installment or financing allocation. Never add terms to an
approved version. Record when each term was first known. `late_terms`
finds additions after an approval. Check `acceptances` before using
`record_acceptance`. With evidence of issuance, `issue_grant` credits the
award and debits the plan together. The pending commitment then
disappears. Verify both sides in `journal` and recompute capacity.
A decline or withdrawal cannot reverse an earlier issuance.

## Review a departure or exercise

- Get the award ID, election date and both cutoffs. Compare the current
  `exercise_terms` with the signed award and amendments. For a repricing
  or deadline change, use `record_exercise_terms` for a complete new
  version. Carry forward applicable windows. Stop on tied revisions.
- Use `record_service` for a complete HR statement about one continuous
  spell. A corrected statement has a new source revision and a later
  recording time. Use `service_records`, `service_vesting` and
  `vesting_schedule`. Compare provider observations from `report_vesting`
  and `reported_vesting` separately. A due date alone does not establish
  service, a milestone, liquidity or acceleration. Escalate rehires,
  leaves, disputed dates and unsupported conditions.
- Reconcile scheduled units through confirmed service with exercises,
  cancellations, amendments, remaining units and early exercise rights.
  A missing row can mean missing evidence. Use `departure_windows` with
  the selected terms ID. Apply the documented calendar convention to the
  matching reason, then take the earliest applicable deadline including
  expiry and any absolute last exercise date. Ask the administrator about
  uncovered days, price, withholding and notice requirements.
- After a correction run `service_changes` and inspect `elections` and
  `deliveries` for the award. Reassess affected deadlines and terms.
  Leave settled payments and issued shares intact pending a decision.
- On a verified election, open the intended stock account and use
  `record_election` with the terms and service revision relied on. Check
  funding as below. For each row of `elected_units` run
  `unvested_elections` with its `obligation` and `elected` total as an
  integer. Settle only when it is empty or an authorized exception applies.
  Use `settle_exercise` for documented one-for-one issuance. Reread both
  balances. A cancellation and an authorized pool return are separate
  events. Check `pending_returns` and `pool_returns`.

## Compare proposals and close a financing

Freeze the opening register with both cutoffs and a commit. Reconstruct
the denominator from `capitalization`, `class_terms`, `conversion_targets`,
`exercise_terms` and `conversion_terms`. Verify the source population,
rounding, voting groups, discounts, caps, interest, priority and treatment
of the pool. Record the selected share counts and method in a versioned
model. Never count one right as both converted and outstanding.

- Give each alternative a separate `proposal` with the same `round`.
  Use `propose_financing` for the basis before any increase,
  `propose_reserve` for an explicit zero or increase and `plan_purchase`
  for each investor. Compare `financing_plans`, `proposed_reserves` and
  `planned_purchases`. Check the arithmetic against the cited model.
  Approval alone changes no shares.
- Check the selected proposal, approval, documents and conditions.
  For each signed purchase tranche open the intended certificate and
  use `record_subscription`. Point to the controlling agreement or
  side-letter clause. Compare `subscriptions` and `subscribed_totals`
  with every planned investor, including those with no signature yet.
- Start from `receipts`, `obligations` and `allocations`. A bank receipt
  needs a verified payer, amount, currency and date. Use `record_receipt`
  once and `apply_receipt` once per documented receipt and obligation
  pair. Never infer allocation from an amount. Check `unpaid` for
  missing funds and `funding` for short or excess payments. Compare
  `receipt_usage` with all receipts for unused or overallocated cash.
  Stop on mismatched currency, payer, disputed allocation or reversal.
- Post an evidenced plan change with `increase_reserve` and issued
  purchases with `issue_purchase`. Confirm stock and payment separately
  with `deliveries`, `undelivered`, `holdings` and the closing receipts.
  Partial closes stay open. Missing cash or a signature is a reason to
  hold the next action. Report an actual discrepant issuance to the
  controller even if payment is missing.
- Resolve a SAFE or note in `instruments` before using `record_convertible`.
  Leave `signed` absent unless supported. An unsigned record stays
  discoverable. Use `issue_instrument` for actual issuance.
  `pending_conversions` lists signed instruments lacking stock conversion,
  including those with cash dispositions. `outstanding_instruments`
  requires issued principal and excludes known endings. Investigate
  `invalid_issuance` before relying on a balance. Cross-check
  `instrument_endings`, `conversions` and `unmatched_conversions`.
  `report_conversion` preserves a provider claim. Use `record_conversion`
  only for an evidenced full conversion. Do not post the resulting shares
  again. Use `end_instrument` for a full non-stock disposition.

## Reconcile and publish

Use `record_change` for a single change and `record_exchange` for two
legs. A debit is negative. A transfer moves stock, an exercise exchanges
a right for stock and a release settles restricted units. For more legs,
load the complete entry and all postings together. Combine changes to the
same account within that event. A batch transfer gives no pairing between
individual debit and credit legs. Use the [schema](schema.pg) for
multi-leg loads, complete class and conversion terms, voting groups and
carve-outs. These have no dedicated stored writes. Keep one entry per
economic event and one split per class. Verify completeness against
the independent pre-split account list, ratio and closing statement.

1. Compare `reported_balances` with `reconcile` and `class_reports` with
   `reconcile_classes`. Check coverage in both directions. An observation
   without a posting can have no computed row. Zero is a known quantity.
   For a correction use `replace_entry` to link a new, complete entry
   recorded later to its predecessor on the same branch. Retain every
   applicable obligation, approval, return and conversion link. Use
   `void_entry` only for an entry that should never have existed, such as
   a second import. Keep its effective date. A close read at a later
   knowledge cutoff then leaves it out. Review anything that relied on the original.
2. Run the [register checks](queries/checks.gq) on the combined candidate.
   For `deficits` check each `debit_days` result at the same knowledge
   cutoff and commit. Repeat at the latest cutoff. Run the
   [review checks](queries/review.gq). Compare both totals queries with
   their source populations. Run `unvested_elections` for each row of
   `elected_units`. Investigate every other returned row.
   These reads never veto a merge themselves.
3. A writer or administrator checks the diff, governing evidence and merge
   preview. If either head moves, combine the new changes on a review
   branch and repeat the checks. Verify the merge receipt and rerun the
   decision reads on `main`. Save the graph commit, both cutoffs, basis
   and exceptions. A change to an outside register needs its own receipt.
4. Use `prepare_statement` to index the reviewed statement revision,
   holder, earlier register commit and cutoffs. Record its lines with
   `record_balance`. Keep issued statements separate from independent
   provider evidence. Following a correction use `statement_impact` from
   the earlier of the effective dates and `statements` for the affected
   holders. Check for missing lines as well. Use `--snapshot` to recover
   what the reviewer saw. Link a new version with `restate_statement`.
   Check `statement_deliveries` before any handoff. Only an authorized
   channel can deliver a statement. Verify the exact revision, recipient
   and external receipt before `confirm_delivery`.

### What empty checks leave open

Empty results show that the records agree with each other. Before you
report a candidate as ready, work through these by hand and record
the result of each one.

| Question | How to answer it |
|---|---|
| Was an exercise in time? | Add the days in `departure_windows` to the last service day. Compare the earliest applicable deadline with the election date. |
| Did the holder owe the right amount? | Multiply elected shares by the strike in `exercise_terms` and compare with the cents on the election. `funding` only compares cash with the recorded amount. |
| Do all approved grants fit the pool? | Subtract `pending_grants` from `available_pool`. `deficits` counts posted grants only. |
| Do new exercise terms keep their departure windows? | Compare the clauses on the old and new terms. An empty `departure_windows` can mean nobody copied them. |
| Was a repricing supported? | Compare the new strike with the valuation in force that day. `unsupported_strikes` covers grants only. |
| Do older awards have their paperwork? | `unlinked_exercises` needs exercise terms on file and `unvested_elections` needs an offer. List awards without them. |

The register cannot record a bounced or refunded payment, or a rescinded
election or subscription. Stop and take these to the controller.

## Try the sample

Use the [simulated return receipt](seed.md#return-receipt) only on a
fresh sample. Stop if the cancellation is no longer pending or its credit
already appears in the journal.

```sh
omnigraph query pending_returns --target local-reader --graph equity --branch main --params '{"asOf":"2026-06-30","known":"2026-07-02T23:00:00Z"}'
omnigraph query journal --target local-reader --graph equity --branch main --params '{"entry":"return:7"}'
omnigraph branch create review/return --from main --target local-agent --graph equity
omnigraph mutate record_pool_return --target local-agent --graph equity --branch review/return --params '{"entry":"return:7","effective":"2026-06-20","recorded":"2026-07-03T10:00:00Z","pool":"pool:staff","units":10000,"cancellation":"cancel:7","source":"minutes:plan@2","locator":"item:4"}'
omnigraph query reconcile --target local-reader --graph equity --branch review/return --params '{"source":"export:jun@2","known":"2026-07-04T00:00:00Z"}'
omnigraph query available_pool --target local-reader --graph equity --branch main --params '{"asOf":"2026-06-30","known":"2026-07-04T00:00:00Z"}'
```

Hand off the branch and commit. Have a second reader check all nine
statement lines and calculate how much can be committed after the pending
award. Then ask for the last exercise date on `option:7` or compare both
`seed-round` proposals. Check the [worked answers](seed.md).
