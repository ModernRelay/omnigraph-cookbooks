# Equity management sample

The [seed](seed.jsonl) describes one fictional issuer. Its 74 nodes and
122 edges include five registered holders, two share classes, ten accounts,
two convertibles, twelve journal entries and four proposals. Two signed
obligations have matching payments and stock deliveries. The IDs identify
fictional records and precise locations within them.

## Reproduce the June close

Use June 30, 2026 as `asOf` and July 2, 2026 at 23:00 UTC as `known`.
Quantities are whole units. A balance belongs to its account and class.
Prices and conversion ratios play no part in these sums.

| Read | Expected result |
|---|---|
| `capitalization` | 1,015,000 common shares, 375,000 preferred shares, 30,000 common options, 10,000 common warrants and 90,000 in the common plan pool. |
| `holdings` for `holder:02` | Two stock accounts with 395,000 and 20,000 common shares, plus 30,000 options. A different holder with the same display name has 580,000 shares. |
| `available_pool` | 150,000 reserved less 60,000 granted leaves 90,000. No return has been recorded yet. |
| `pending_grants` | `offer:8` commits 60,000 units. The sample policy leaves 30,000 to offer. |
| `service_vesting` | The service evidence for `option:7` supports 50,000 scheduled units before the exercise. |
| `planned_purchases` | `holder:04` would purchase 250,000 shares under `seed:base` or 275,000 under `seed:expanded`. |
| `reconcile` for `export:jun@2` | Eight matching balances. Row 5 reports 100,000 in the pool. The register shows 90,000. |
| `pending_conversions` | Only `note:4`, with $75,000 of principal recorded as 7,500,000 US cents. There is no evidence here of payment or repayment. |

Common stock started at 1,000,000 shares. A 20,000-share exercise and
a 5,000-share repurchase explain the net increase. The exercise and
a separate cancellation of 10,000 options reduced the grant to 30,000.
The two certificates for `holder:02` total 415,000 of 1,015,000
outstanding common shares, or 40.89%. This percentage describes one
class. It says nothing about votes or proceeds in a sale.
The preferred total includes 250,000 purchased shares and 125,000 issued
on conversion of `safe:3`. Never add the signed principal to share counts.

`reconcile_classes` compares the two issued totals with reported counts
and authorizations of 1,500,000 common and 500,000 preferred shares on
June 30. Neither reported limit was exceeded. This does not establish
what was authorized on a different date.

## Review an employee’s options

The two Taylor Reed registrations belong to different people.

- `holder:02` accepted `offer:7` on February 13. The issuer granted
  60,000 options on February 14 at $0.10 each. The letter schedules
  20,000 on March 14, 30,000 on May 1 and 10,000 on July 1. Each
  installment requires service through its due date.
- The April 12 election for 20,000 relied on `hr:apr@1`. The bank
  receipt `wire:apr` paid $2,000. `exercise:7` debited the option
  and issued 20,000 shares into `common:E`. The May HR record says
  service ended May 11 by resignation. The final 10,000 were cancelled.
  The 30,000 that remain agree with the service calculation.
- Under the fictional letter, add 90 calendar days to the last service
  day for resignation, or one day for cause. The resignation window ends
  August 9, 2026, earlier than the ordinary February 2036 expiry.
  A corrected last day of March 30 with reason `cause` would move
  the deadline to March 31. The April exercise then needs review.
  The corrected date and cause are a test, absent from the seed.
- `holder:01` has a different award. `offer:8` is approved for
  60,000 options. `option:8` has no issuance, no posting and no line
  in the nine-account June statement. There is no acceptance yet.
  The grant-pricing report expires on July 1. Confirm a current price
  basis before a proposed July 5 issue. Posting the grant would reduce
  the recorded pool and release the matching commitment together.

## Compare the seed financing

Both proposals used the May 19 close as known May 20 at 09:00 UTC.
The model counts 1,020,000 common shares, 30,000 options, 10,000 warrants,
90,000 unissued plan units and 125,000 expected SAFE conversion shares.
It excludes the open note. This gives 1,275,000 units before any increase.
The 125,000 are a modeled input on May 19. Their actual issuance on
May 28 replaces that assumption for later closes.

| Proposal | Pool increase | Pre-money units | Price per share | New shares for $500,000 |
|---|---:|---:|---:|---:|
| `seed:base` | 0 | 1,275,000 | $2 | 250,000 |
| `seed:expanded` | 127,500 | 1,402,500 | $20/11 | 275,000 |

Divide the $2,550,000 pre-money valuation by the pre-money units.
Divide the new cash by that price, keeping exact fractions. The purchase
alone accounts for 16.39% of the modeled post-money units either way.
The holder also owns the SAFE. Include those shares separately when
reporting total ownership. A larger pool reduces the existing holders’
percentages even though the new cash buys the same fraction.

The board approved the base proposal and declined the alternative on
May 25. For `subscription:F`, check 50,000,000 USD cents allocated from
`wire:may` and 250,000 shares delivered to `seed:F`. The additional
125,000 shares on `seed:S` came from `convert:3`. The rejected pool
increase never enters the register.

## Check the correction

An early transfer record moved 25,000 shares on June 18. The corrected
document, recorded July 2, moves 20,000 on June 23. Compare `common:A`
at the two knowledge cutoffs with `holdings` and follow `corrections`
to both entries in `journal`.

| Business close | Known June 30 at 23:00 UTC | Known July 2 at 23:00 UTC |
|---|---:|---:|
| June 20 | 575,000 | 600,000 |
| June 30 | 575,000 | 580,000 |

The correction moves the transaction past the earlier close. Selecting
the old version merely because its date falls before June 20 would give
the wrong revised balance. The total common stock stays the same.

## Return receipt

For the [agent exercise](AGENTS.md), assume the controller verified this
fictional record. The seed omits the credit so the agent can propose it.

| Field | Value |
|---|---|
| Evidence | `minutes:plan@2`, `item:4` |
| Decision | Restore 10,000 units from `cancel:7` to `pool:staff` effective June 20, 2026. |
| First recorded | July 3, 2026 at 10:00 UTC |
| Entry | `return:7` |

With the same June close and a July 4 midnight UTC knowledge cutoff,
`pool_returns` should link the credit to the May cancellation. All nine
lines should agree. The 100,000 recorded units now leave 40,000
available after the pending commitment. The earlier cutoff still shows
the discrepancy. A reader using the original commit still sees 90,000
at either cutoff.

## Public checks

The [repository checker](../scripts/check-cookbooks.py) runs fictional
journeys against a disposable server. The separate comparisons below used
pinned public records and local mappings. They test the representation,
reads and stated calculations. No importer or pricing engine ships here.

| Source | What to check |
|---|---|
| Spillpoint [Quillfern ledger](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-01-quillfern/inputs.json) and [expected tables](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-01-quillfern/expected.json) | Replayed the quantity changes. All 17 day-end views matched by holder, class and instrument kind, along with open SAFE counts and pool balances. The closing reserve was 1,950,000. |
| Spillpoint [Millrace ledger](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-04-millrace-recorded/inputs.json) and [expected tables](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-04-millrace-recorded/expected.json) | The same comparison matched all nine closes. Retained the separate preferred series for SAFE conversions. The closing reserve was 5,101,136. |
| Open Cap Format [plan C](https://github.com/Open-Cap-Table-Coalition/OCF-Tools/blob/ac2dfef726e386b08ea62ed08046ebc364633741/testing_scripts/stockPlanPool/Transactions.ocf.json) and [starting reserve](https://github.com/Open-Cap-Table-Coalition/OCF-Tools/blob/ac2dfef726e386b08ea62ed08046ebc364633741/testing_scripts/stockPlanPool/StockPlans.ocf.json) | A 100-unit award left 400 available. In April, closing the award and reissuing 60 left the pool at 400. A separate May return raised it to 440. |
| Open Cap Format [SAFE conversion](https://github.com/Open-Cap-Table-Coalition/Open-Cap-Format-OCF/blob/48509ec79c27a4cf0b9f3da58e2535fbf1d9c6b6/docs/tutorials/convertibles/samples/Transactions.ocf.json) | Matched the conversion’s resulting security ID to the issued certificate. No stock at signing. Counted 250,000 shares once at conversion. |
| [Shoulder Innovations S-1/A](https://www.sec.gov/Archives/edgar/data/1699350/000162828025036019/shoulderinnovation-sx1a3.htm) and [ServiceTitan S-1/A](https://www.sec.gov/Archives/edgar/data/1638826/000119312524273906/d577298ds1a.htm) | Recorded only the actual preferred series disclosures. The six March 31, 2025 rows for Shoulder sum to 205,759,356 outstanding. The eleven January 31, 2024 rows for ServiceTitan sum to 42,465,855. The graphs had no holders or inferred positions. |
| Spillpoint [pool increase](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/edge-14a-pool-top-up/expected.json) and [unchanged pool](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/edge-14b-no-top-up/expected.json) | For $5 million on $20 million pre-money, a 500,000-unit increase gives the investor 2 million shares at $2.50. With no increase the investor receives 1,875,000 at $8/3. Both purchases represent 20% fully diluted. Founder ownership changes from 64% to 60%. |
| Spillpoint [preferred warrants](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/edge-27-safes-and-note-convert-on-an-imported-table/DERIVATION.md) | The 100,000 warrants deliver seed preferred stock. At 1.25 common per preferred, include 125,000 common equivalents on the published basis. |
| OCF Tools [marked securities](https://github.com/Open-Cap-Table-Coalition/ocf-tools/blob/ac2dfef726e386b08ea62ed08046ebc364633741/testing_scripts/markedSecurities/Transactions.ocf.json) | The file claims a conversion and names a non-existent security. `unmatched_conversions` keeps the exception visible. Verify it before relying on outstanding principal. |

For each ledger compare the last expected table per date, grouped by
holder, class and instrument kind. Check strikes separately. The ledger
replay uses the actual issued quantities. In the
[worked cases](https://github.com/spillpoint/spillpoint/tree/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases),
45 exit inputs round-tripped through the register and rights reads.
A separate comparison used 191 published tables as static inputs and
recomputed the diluted totals from the resulting positions and exact
prices. Two of those stages have no date. These exercises leave
financing, exit and tax calculations with the analyst.

In the [ledger rejection cases](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-02-refused/expected.json),
the local intake checks stopped 25 inputs and the register caught four
negative balances. Without source checks, eleven cases passed the
register checks after mapping. One split left out adjustments to options.
Verify the population and the issuer's rules before accepting a result.

For filings, sum the disclosed series independently for each issuer.
A separate comparison of preferences, reported shares, conversions and
other terms used anonymous class totals and the issuers’ charters
([Shoulder](https://www.sec.gov/Archives/edgar/data/1699350/000162828025034437/exhibit31-sx1.htm)
and [ServiceTitan](https://www.sec.gov/Archives/edgar/data/1638826/000119312524260611/d577298dex31.htm)).
Some issuance quantities came directly from the filings. These examples
provide no evidence of individual registrations.
