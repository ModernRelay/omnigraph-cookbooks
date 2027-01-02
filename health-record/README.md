# Personal health record

A personal health record brings lab results, medications and vaccinations
together for your next visit. For biomarker tracking, an agent can organize
readings by date and unit, flag results outside your own targets and draft
questions for your clinician. You can check each entry against the original
report before accepting it.

A report, a wearable and a patient portal may use different names or units
for the same measurement. Keep the original documents and values. The
graph connects them to the relevant marker, target and dates so you can
review the history together.

- **Review a new report.** Compare the proposed values and units with the
  lines in the original document. An agent can propose changes on a
  branch. A writer approves them.
- **Compare measurements.** See results before and after a recorded
  change. Timing alone cannot tell you what caused a difference.
- **Prepare for a visit.** Gather open follow-ups, incomplete vaccination
  records and questions about conflicting evidence. You and your
  clinician decide what to do next.

> Agents should read [AGENTS.md](AGENTS.md) before proposing changes.

## The data model

```mermaid
graph LR
  Measurement -- of --> Measurable
  Measurement -- read from --> HealthRecord
  Measurement -- corrects --> Measurement
  Target -- range for --> Measurable
  Hypothesis -- supported or contradicted by --> Measurement
  Intervention -- motivated by --> Hypothesis
  Intervention -- meant to move --> Measurable
  InterventionEpisode -- dose period of --> Intervention
  Immunization -- counts towards --> Condition
  Immunization -- shown in --> HealthRecord
  ConditionOccurrence -- case of --> Condition
  ConditionOccurrence -- reaction to --> Immunization
  ConditionOccurrence -- reaction to --> Intervention
  Recommendation -- asks to measure --> Measurable
  Recommendation -- asks for a dose against --> Condition
  Notification -- about --> Recommendation
  HealthRecord -- came out of --> Visit
```

| Area | Types | Holds |
|---|---|---|
| Who and where | `Person`, `Organization`, `Visit` | The person the record is about, their clinicians, the laboratories and clinics, and each appointment |
| Evidence | `HealthRecord`, `Measurable`, `Measurement`, `ExternalCode` | The documents received, the markers that can be measured, each value as reported, and standard codes such as LOINC |
| Judgement | `Target`, `Hypothesis`, `Condition`, `ConditionOccurrence` | The range you want a marker in, possible explanations with the results for and against them, diseases as concepts, and your own cases and reactions |
| Action | `Intervention`, `InterventionEpisode`, `Immunization`, `Recommendation`, `Notification` | What you take or do and each dose period of it, each vaccine dose, what is due by when and who said so, and what you were told |

- **Status is computed, never stored.** "Latest", "out of range", "off
  target", "overdue", "met" and "incomplete" are worked out on every read, so
  they cannot drift from the results.
- **A record is written once.** Filing a result, a dose or a document under
  an identifier that already exists is refused, so reading the same report
  twice cannot change a value.
- **A correction keeps what it corrects.** A laboratory's correction is a new
  result that replaces the old one, and the old one stays. A result filed by
  mistake is marked as entered in error and stops counting: what it had
  corrected counts again, and a retest it had met is due again.
- **A result at a detection limit is not a number.** "<0.3" is judged against
  a range or a target only where the limit settles the answer.
- **Each value keeps the line it was read from.** The name, the unit, the
  range and the whole printed line are kept as the document gave them, so a
  reviewer can check a value without guessing.
- **A dose counts per disease.** One combined vaccine can be the sixth
  tetanus dose and the fifth pertussis dose. The dose number sits on the link
  between the dose and each disease.
- **A recommendation names its authority.** The record stores what a
  clinician or a schedule said is due. It does not work a schedule out:
  schedules differ by country, age and history.
- **A hypothesis is a person's.** Its verdict is yours or your clinician's.
  One an agent proposes is marked as such until you review it.
- **A change of dose is a new period, not a new intervention.** The
  intervention keeps the markers it is meant to move and the hypothesis
  behind it; each dose and its dates are a period of it.
- **Daily summaries, not raw samples.** A wearable contributes one value a
  night or a day per marker, with the period it covers. The raw samples stay
  in its app.
- **The files stay with the record.** A document's file is stored in the
  graph, on your own disk or your own bucket. The schema has no embeddings,
  so no health text is sent to a provider.
- **Yours to change.** The model is one file, [`schema.pg`](schema.pg), with
  16 node types and 39 edge types.

## Branching and merging

A change is made on a branch, which is a version of the whole record. The
record moves only when the branch is merged.

- **Report intake.** An agent reads a lab report on a branch. You see each
  value beside its printed line, compare it with the file and merge.
- **Trying a target.** Change a target on a branch and read what would be off
  target before you adopt it.
- **Corrections.** An amended report goes in on a branch like any other. The
  merge keeps both the old value and the new one.
- **What the clinician saw.** Record the commit at a visit, and ask any
  question of the record as it stood that day.

## Agents and workflows

Agents bring documents and readings into the record, keep it consistent and
tell you what needs you. You and your clinician make the decisions.

| Kind | Workflow | What it does | Stored queries |
|---|---|---|---|
| Capture | Report intake | Files a lab report and records each result as printed, with the line it was read from | `file_record`, `record_result`, `mark_extracted` |
| Capture | Reading sync | Writes one daily summary per marker from a wearable or a home monitor | `record_reading` |
| Capture | Vaccination record intake | Records each dose from a card or a registry extract, with the diseases it counts towards | `record_dose`, `add_dose_disease`, `link_dose_record` |
| Capture | Visit follow-up | After a visit, records the targets, the changes and the retests the clinician set | `set_target`, `start_intervention`, `recommend_retest`, `complete_visit` |
| Maintain | Corrections and units | Records a laboratory's corrected result, and converts values printed in another unit | `correct_result`, `unconverted_results`, `set_canonical_value`, `preliminary_results` |
| Maintain | Evidence linking | Links each new result to the hypotheses it supports or contradicts, and lists the ones now in doubt | `link_support`, `link_contradiction`, `contested_hypotheses`, `hypotheses_without_evidence` |
| Maintain | Follow-up check | Finds changes with no result since they started and targets with no retest planned, and proposes the retest | `interventions_without_followup`, `targets_without_retest`, `recommend_retest` |
| Maintain | Vaccination audit | Finds series left unfinished and doses that no document shows | `incomplete_series`, `undocumented_doses`, `doses_by_disease` |
| Act | Overdue reminder | Drafts a reminder for an overdue retest or dose with no recorded notice | `overdue_not_notified`, `raise_notification`, `mark_sent` |
| Act | Off-target notice | Flags a new result outside your own target for review | `off_target`, `notification`, `raise_result_notification` |
| Act | Visit preparation | Before a visit, drafts your questions from what is off target, overdue and in doubt, and what you take | `upcoming_visits`, `off_target`, `overdue_recommendations`, `active_interventions` |
| Act | Lot recall check | Given a recalled vaccine lot, lists the doses you had from it | `doses_by_lot` |

For a visit, give an agent the report and the date you want to review.
Have it match the document, dates and units to the existing record.
Check each proposed result against the report before merging. If a
corrected result replaces an earlier one, verify both the current value
and what the record showed at the previous visit.

- **Review.** The agent role can read the record and write to unprotected
  branches. A writer or admin must merge the proposal.
- **Reminders.** Reuse the same notification ID for the same reminder.
  A pending notice does not prove delivery. Check the delivery tool
  before retrying, get authorization to send and record a confirmed
  send with `mark_sent`. The cookbook has no messaging integration.
- **It does not diagnose.** An agent records what a document or you state. It
  may propose a hypothesis for your review; it does not set a condition or a
  verdict.
- **Bring your own agent.** It connects through Omnigraph's MCP server from
  Claude Code, Codex, Cursor or another MCP client.

## Data sources

The record holds the values and links that connect your sources. Each source
stays the authority for its own data.

| Source | Examples | Feeds |
|---|---|---|
| Lab reports | Quest Diagnostics, Labcorp, Function Health, InsideTracker, Synlab | `HealthRecord`, `Measurement` |
| Patient portals | Epic MyChart, Oracle Health, the NHS App | `HealthRecord`, `Measurement`, `ConditionOccurrence`, `Immunization` |
| Wearables | Apple Health, Oura, Whoop, Garmin, Fitbit | `Measurement` as daily summaries |
| Home devices | Withings scales, Omron blood pressure monitors | `Measurement` |
| Body composition | BodySpec and DexaFit DEXA scans | `HealthRecord`, `Measurement` |
| Vaccination records | Paper cards, national immunization registries, travel clinic printouts | `Immunization`, `Recommendation` |
| Medication lists | Pharmacy apps, Medisafe | `Intervention` |
| Calendars | Google Calendar, Apple Calendar | `Visit` |

The cookbook does not include connectors for these. Most arrive as a PDF or an
export file. A sync is an agent, or a script, that reads the file and writes
to the record through the stored mutations on a branch.

## Questions you can ask

| Question | Stored query |
|---|---|
| Which results are outside my own targets? | `off_target` |
| How do the recorded measurements compare before and after a change? | `intervention_effect` |
| Which vaccine series did I never finish? | `incomplete_series` |
| What is overdue? | `overdue_recommendations` |
| Which of my hypotheses does a result contradict? | `contested_hypotheses` |

See the [query files](queries/) for the complete set of reads and writes.

## Sample data

The cookbook comes with Noa Brandt, an invented person: 122 results of 26
markers from two years of blood panels, a body composition scan, home readings
and fourteen nights from a wrist tracker, with 12 documents, 19 vaccine doses
and 5 interventions. On a fresh load, the questions above return:

- Two results are off target: LDL cholesterol at 2.1 mmol/L against a target
  of 1.8 or less, and vitamin D at 71 nmol/L against 75 to 125.
- In the fictional record, ApoB was 1.15, 1.08 and 1.02 g/L before the
  recorded start of rosuvastatin and 0.72 g/L afterward. The last LDL
  result before the start was 3.4 mmol/L and the next was 2.1 mmol/L.
- Hepatitis B was never finished: two of three doses.
- Three things are overdue: the third hepatitis B dose, a TSH retest and the
  2026 influenza dose.
- Two hypotheses are contradicted. ApoB was still 1.02 after a year of diet
  change, and tiredness barely changed after ferritin recovered to 61.

[seed.md](seed.md) describes the person and lists what every stored read
returns.

## Run it

Paste this prompt into a coding agent such as Claude Code or Codex:

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Personal health record cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/health-record
```

The agent installs Omnigraph if needed, creates the graph, loads Noa Brandt
and runs the questions above.

To do it by hand, follow the shared [local setup](../docs/local-setup.md)
using folder `health-record` and Graph ID `health`. [AGENTS.md](AGENTS.md)
has the exact command for each question and workflow on this page.
