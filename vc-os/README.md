# Venture firm

Venture firms use Omnigraph for deal flow management and portfolio
monitoring. An agent can find a colleague who knows a founder and prepare
an investment committee brief. Partners can check the evidence behind an
investment thesis, review updates from portfolio companies and follow up on
commitments to founders.

A venture capital CRM can tell the team who met a founder. Preparing
for a decision also requires the assumptions in the last memo and the
evidence gathered since then. Keep both with the deal. For the company
issuing shares and maintaining its cap table, see
[Equity management](../equity-management/).

- **Source a deal.** Find a path to the founder through the team’s
  recorded relationships.
- **Prepare a brief.** Trace a contrary signal to the assumption it
  challenges and the deals that depend on it.
- **Review the portfolio.** Bring recent updates and open commitments to
  a board meeting. An agent can propose a lesson for a partner to review.

> Agents should read [AGENTS.md](AGENTS.md) before proposing changes.

## The data model

```mermaid
graph LR
  Deal -- for --> Organization
  Deal -- from --> Fund
  Deal -- led by --> Person
  Deal -- relevant to --> Thesis
  Person -- works at --> Organization
  Person -- founder of --> Organization
  Person -- knows --> Person
  Organization -- would acquire --> Organization
  Organization -- in --> Market
  Thesis -- relies on --> Assumption
  Signal -- supports or contradicts --> Assumption
  Signal -- supports or contradicts --> Thesis
  Signal -- informs --> Question
  Signal -- sourced from --> Artifact
  Artifact -- published by --> Organization
  Artifact -- derived from --> Artifact
  Insight -- relies on --> Signal
  Decision -- regarding --> Deal
  Decision -- based on --> Assumption
  Decision -- needs answer --> Question
  Commitment -- assigned to --> Person
  Meeting -- about --> Deal
  Meeting -- attended by --> Person
  Decision -- from --> Meeting
  Pattern -- across --> Decision
  Lesson -- distilled from --> Pattern
```

| Area | Types | Holds |
|---|---|---|
| Firm and network | `Organization`, `Person`, `Fund`, `Market` | Startups, LPs, acquirers, peer firms and the sources the firm reads; the people and how they know each other; the firm's funds; sectors |
| Engagement | `Deal`, `Meeting` | A funding round with its stage and outcome; IC meetings, board meetings and calls, with attendees and what they produced |
| Beliefs | `Thesis`, `Assumption`, `Question` | What the firm has bet on, the falsifiable beliefs under each bet, and what is still open |
| Evidence | `Signal`, `Insight`, `Artifact`, `Chunk` | Dated outside facts, the firm's memos and bull and bear cases, raw transcripts, decks and emails, and indexed slices of them for search |
| Action | `Decision`, `Commitment` | One-off decisions such as invest, pass or follow on; promises with an owner and a due date |
| Learning | `Pattern`, `Lesson` | Shapes that recur across decisions and signals; the rules and protocols the firm distils from them |

- **One entity for every organization.** Startups, LPs, acquirers, peer firms
  and customers are all organizations told apart by kind, so one company can be
  a portfolio company and an acquirer's target without a second record.
- **Sources are scored.** A publisher, database or expert network is an
  organization with a reliability rating. When a source's rating drops, the
  signals that came from its articles can be listed for a second look.
- **Roles live on links.** A person is a founder, a team member, an LP contact
  or an expert through links to organizations and deals, not a fixed label.
- **A decision keeps its provenance.** It links to the deal, the assumptions it
  rests on, the questions it still depends on and the person who made it.
- **Promises are not decisions.** An intro, a follow-up or "flag at the next
  board" is a commitment with an owner and a due date.
- **Source files.** An artifact can hold a deck or recording. The sample
  includes no files. Check permissions and retention requirements before
  moving content out of the firm’s drive.
- **Yours to change.** The model is one file, [`schema.pg`](schema.pg), with 17
  node types and 67 edge types. Add what your firm tracks.

## Branching and merging

Have agents propose changes on branches. A partner compares each proposal
with the source material and decides what to merge.

- **Tentative lessons.** An agent that spots a recurring pattern drafts a
  lesson on a branch. A partner reads the branch diff and merges it or deletes
  it.
- **One branch per call.** An agent that captures a call writes the meeting,
  transcript, signals and commitments on one branch. Check for omissions
  before merging.
- **Debate branches.** Bull, bear and neutral agents write their cases on a
  shared branch before an IC, and the partner compares them.
- **Revisit an assumption.** Branch from the revision used for the
  decision, change one assumption and rerun the brief. Compare the
  evidence shown to the committee. The committee decides whether that
  difference changes its view.

Nothing here enforces that review. The access policy gives writers (`act-admin`
and `act-writer`) write and merge on every branch, `main` included, and gives
readers read only. There is no agent role limited to branches, so an agent run
as a writer can change the baseline. Review of its work is a practice, not a
rule the record enforces.

## Agents and workflows

Agents capture what happens, keep the beliefs consistent with the evidence and
prepare briefs. Partners decide.

| Kind | Workflow | What it does | Stored queries |
|---|---|---|---|
| Capture | Call intake | After a call or meeting, records the meeting, its transcript and the commitments made, with their owners | `add_meeting`, `add_artifact`, `link_artifact_from_meeting`, `add_commitment` |
| Capture | Signal intake | Records a funding round, launch, hire or regulatory move, and links it to the organizations and the assumptions it supports or contradicts | `add_signal`, `link_signal_about_organization`, `link_contradicts_assumption`, `link_supports_assumption` |
| Capture | Scout triage | Checks a new startup against the firm's records, then adds it with its sector and the discovery signal | `search_organizations`, `add_organization`, `link_organization_in_market`, `add_signal` |
| Maintain | Evidence check | After a signal lands, lists the assumptions it contradicts and the decisions that rest on them | `recent_contradictions`, `signal_portfolio_impact`, `assumption_decisions` |
| Maintain | Thesis review | Finds active theses with contradicting evidence and shows which assumptions carry it | `contradicted_active_theses`, `thesis_contradictions_via_assumptions`, `thesis_assumptions` |
| Maintain | Source review | When a source is rated low, lists the signals that came from its articles | `sources_by_reliability`, `source_downstream_signals` |
| Maintain | Bull and bear cases | Writes a bull, a bear and a neutral memo on a deal, each citing the signals it relies on | `add_insight_with_stance`, `link_insight_relies_on_signal`, `link_insight_about_deal`, `debate_stances` |
| Maintain | Learning sweep | Finds patterns that recur across decisions and proposes a lesson where no active lesson covers them | `patterns_all`, `pattern_decisions`, `lessons_active`, `add_lesson` |
| Act | Pre-IC brief | Before an IC on the calendar, drafts for the partners the thesis, the contradicting evidence, the open questions and what is still owed | `pre_ic_brief_thesis`, `pre_ic_brief_evidence`, `pre_ic_brief_questions`, `ic_prep_open_commitments` |
| Act | Board prep | Before a board meeting, prepares for the lead partner a portfolio company's recent signals, open questions and commitments | `board_prep_pack`, `board_prep_open_questions`, `board_prep_commitments`, `board_meetings_for_organization` |
| Act | Founder call brief | Before a founder call, gives the partner the founder's profile, the firm's closest path to them and past conversations | `person_insights`, `intro_path_to_founder`, `direct_team_knowers`, `meetings_with_deal` |
| Act | Commitment reminders | Reminds each owner of the commitments that are open, with what they were for | `commitments_open`, `person_open_commitments` |

To prepare for investment committee, give an agent a deal ID and the
date of the meeting. Have it compare `pre_ic_brief_thesis` with
`pre_ic_brief_evidence`. For each conflicting signal, identify the
assumption at stake, the source and the question a partner should ask.
An empty list can also mean the deal has no linked thesis. Check the
links before drawing a conclusion. The partner decides whether to
revise the investment case and who should receive the brief.

- **Agents should not write `main`.** The policy allows it for writers, so
  point agents at a branch and keep merging with partners.
- **Outside actions are not held back by the record.** A brief or a reminder
  goes out through the agent's own tools, and nothing here reviews it first.
  Keep these workflows to telling and drafting, and give the agent only the
  access it needs. The cookbook includes no integrations for them.
- **Repeats are not tracked.** The record has no place to note that a brief or
  reminder was sent, and no stored write changes a commitment's status or a
  thesis's status or a source's rating. The agent has to keep track of what it
  sent, and a person changes those fields.
- **Bring your own agent.** It connects through Omnigraph's MCP server from
  Claude Code, Codex, Cursor or another MCP client. The cookbook has no skill
  of its own, so [AGENTS.md](AGENTS.md) is the brief.

## Data sources

A firm can keep its CRM for contacts and deal stages while agents
record thesis reviews and lessons directly in Omnigraph. Identify who
maintains each field before importing another copy.

| Source | Examples | Feeds |
|---|---|---|
| CRM and relationship intelligence | Affinity, Attio, Airtable, HubSpot | `Organization`, `Person`, `Deal` |
| Email and calendar | Gmail, Outlook, Google Calendar | `Meeting`, `Artifact`, `Commitment` |
| Chat | Slack, Microsoft Teams | `Artifact`, `Signal` |
| Call recording | Granola, Fireflies, Otter | `Meeting`, `Artifact` |
| Wiki and drive | Notion, Google Drive, GitHub | `Artifact`, `Thesis`, `Lesson` |
| Market data and enrichment | PitchBook, Preqin, Harmonic, Crunchbase | `Organization`, `Deal`, `Person`, `Signal` |
| Expert networks and news | Tegus, TechCrunch | `Organization`, `Artifact`, `Signal` |
| Portfolio modelling and outreach | Tactyc, Carta, Lemlist | `Fund`, `Signal`, `Artifact` |

The firm supplies its connectors. If a CRM entry changes, match the
original ID, compare the fields the CRM owns and review the proposed
correction. A fresh export can omit a contact without deleting it.

## Questions you can ask

Nobody keeps a thesis tracker or an evidence spreadsheet up to date for these.

| Question | Stored query |
|---|---|
| Which active theses has new evidence contradicted? | `contradicted_active_theses` |
| Before investment committee, what contradicts the assumptions behind this deal? | `pre_ic_brief_evidence` |
| Who on the team can get an introduction to this founder through someone they know? | `intro_path_to_founder` |
| What have the portfolio companies reported recently? | `portfolio_updates_recent` |

The cookbook has 204 stored reads and 87 stored writes. AGENTS.md has the
command for each question and workflow.

## Sample data

The cookbook comes with Quito Capital, a made-up Berlin AI-infrastructure fund
with two funds, 34 organizations, 28 people, 16 deals, 8 theses, 12
assumptions, 29 signals and 8 meetings. On a fresh load, the questions above
return:

- Two active theses are contradicted. AWS launching an on-prem Bedrock appliance
  (March 2026) weakens the on-prem inference thesis, and PulseRate's
  undersubscribed Series A weakens the agentic CRM thesis.
- For the Helix Series A, three rows contradict its assumptions. The AWS
  appliance contradicts both the margin and the cost-parity assumption, and
  Microsoft's on-prem GPU offer contradicts the margin assumption.
- CJ Müller can reach Helix's founder Yuki through Jens Mueller, a founder CJ
  knows.
- Four portfolio companies reported recently, Bramble Data most recently with
  $2.8M ARR for the first quarter.

[seed.md](seed.md) describes the firm and its records.

## Run it

Paste this prompt into a coding agent such as Claude Code or Codex:

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the Venture firm cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/vc-os
```

To do it by hand, follow the shared [local setup](../docs/local-setup.md)
using folder `vc-os` and Graph ID `vcos`. [AGENTS.md](AGENTS.md) has the exact
command for each question and workflow on this page.
