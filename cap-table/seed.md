# Read the cap table sample

The [seed](seed.jsonl) is fictional. It contains 44 nodes and 63 edges.
Five registered holders use nine accounts in two share classes. The
remaining records are two convertibles, twelve entries and fourteen
source revisions. Sixteen signed postings include both versions of a
corrected transfer. The document IDs stand in for records a finance team
would keep in its restricted archive.

## Reproduce the June close

Use June 30, 2026 as `asOf` and July 2, 2026 at 23:00 UTC as `known`.
Quantities are whole units. A balance belongs to its account and class.
Prices and conversion ratios play no part in these sums.

| Read | Expected result |
|---|---|
| `capitalization` | 1,015,000 common shares, 375,000 preferred shares, 30,000 common options, 10,000 common warrants and 90,000 in the common plan pool. |
| `holdings` for `holder:02` | Two stock accounts with 395,000 and 20,000 common shares, plus 30,000 options. A different holder with the same display name has 580,000 shares. |
| `available_pool` | 150,000 reserved less 60,000 granted leaves 90,000. No return has been recorded yet. |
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
lines should agree. The earlier cutoff still shows the discrepancy.
A reader using the original commit still sees 90,000 at either cutoff.

## Public checks

The following checks used separate, disposable graphs. They establish
scope for the example. The repository checker runs a fictional case
offline and does not fetch these sources.

| Input | Independent check |
|---|---|
| Spillpoint [Quillfern ledger](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-01-quillfern/inputs.json) and [expected tables](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-01-quillfern/expected.json) | Replayed the quantity changes. All 17 day-end views matched by holder, class and instrument kind, along with open SAFE counts and pool balances. The closing reserve was 1,950,000. |
| Spillpoint [Millrace ledger](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-04-millrace-recorded/inputs.json) and [expected tables](https://github.com/spillpoint/spillpoint/blob/fcbd0fed41784c6ebbb0ca0e385dfbe6f7fffeaf/cases/ledger-04-millrace-recorded/expected.json) | The same comparison matched all nine closes. Retained the separate preferred series for SAFE conversions. The closing reserve was 5,101,136. |
| Open Cap Format [plan C](https://github.com/Open-Cap-Table-Coalition/OCF-Tools/blob/ac2dfef726e386b08ea62ed08046ebc364633741/testing_scripts/stockPlanPool/Transactions.ocf.json) and [starting reserve](https://github.com/Open-Cap-Table-Coalition/OCF-Tools/blob/ac2dfef726e386b08ea62ed08046ebc364633741/testing_scripts/stockPlanPool/StockPlans.ocf.json) | A 100-unit award left 400 available. In April, closing the award and reissuing 60 left the pool at 400. A separate May return raised it to 440. |
| Open Cap Format [SAFE conversion](https://github.com/Open-Cap-Table-Coalition/Open-Cap-Format-OCF/blob/48509ec79c27a4cf0b9f3da58e2535fbf1d9c6b6/docs/tutorials/convertibles/samples/Transactions.ocf.json) | Matched the conversion’s resulting security ID to the issued certificate. No stock at signing. Counted 250,000 shares once at conversion. |
| [Shoulder Innovations S-1/A](https://www.sec.gov/Archives/edgar/data/1699350/000162828025036019/shoulderinnovation-sx1a3.htm) and [ServiceTitan S-1/A](https://www.sec.gov/Archives/edgar/data/1638826/000119312524273906/d577298ds1a.htm) | Recorded only the actual preferred series disclosures. The six March 31, 2025 rows for Shoulder sum to 205,759,356 outstanding. The eleven January 31, 2024 rows for ServiceTitan sum to 42,465,855. The graphs had no holders or inferred positions. |

For each ledger use the last expected table on each date. Group option
positions across strikes and compare whole units only. Use the plan’s
stated return rule and the actual issued conversion quantities. For the
filings, read `class_reports` and sum the distinct series separately for
each issuer. These checks did not reconstruct private ownership, validate
vesting or price a financing.
