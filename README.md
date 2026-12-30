# Omnigraph Cookbooks

Each cookbook shows how people and AI agents can do a particular job
together in Omnigraph. Load the sample, give an agent an assignment and
check what the next person or agent can do with the result.

Omnigraph can **index evidence** across tools, **keep records in sync**
with another system or **hold the primary record** that people and agents
update directly. A team can do all three at once. Engineers can connect
changes to deployments, synchronize membership from a team directory
and manage the backlog in Omnigraph. Each cookbook explains what it
supplies and which connections you need to build.

| Cookbook | What it keeps | A question it answers |
|---|---|---|
| [Company brain](company-brain/) | A company's people, projects, claims, decisions and commitments, each tied to the exact words it rests on, shared by its people and agents. | Which decisions are current, project by project? |
| [Engineering Context Graph](engineering-context-graph/) | Connect teams and services to design decisions, code changes, deployments and incidents so engineers and agents can assess impact and verify rollouts. | Which teams own the services and how do I reach them? |
| [Agent work queue](beads/) | A dependency-aware issue queue for coding agents, in the style of beads: file work, link what waits on what, claim what is ready, close it. | What can an agent claim now? |
| [Hardware program](hardware-program/) | Requirements, budgets, interfaces and verification for a hardware program, with "verified" and "over budget" worked out from the evidence on every read. | Does each budget still close? |
| [Industry intelligence](industry-intel/) | Signals, patterns and insights about an industry, linked to the products and technologies they concern, with hybrid search over the sources. | Which patterns does new evidence contradict? |
| [Pharma intelligence](pharma-intel/) | Competitive intelligence for a biotech program: the compounds, trials and deals around it, the program's own assumptions, and which signals contradict them. | Which signals contradict an assumption the program relies on? |
| [Venture firm](vc-os/) | A venture firm's deals, portfolio, people and investment theses, with every signal tied to the beliefs it supports or contradicts. | Which active theses has new evidence contradicted? |
| [Second brain](second-brain/) | One person's people, projects, notes, tasks, habits and reading, with where each piece came from. | What do I still owe this person? |
| [Personal health record](health-record/) | One person's lab results, readings, targets, hypotheses, medication and vaccine doses, with "off target", "overdue" and "incomplete" worked out on every read. | Which results are outside my own targets? |
| [Code graph](code-graph/) | A repository's definitions and the references between them, resolved by the TypeScript compiler, with one graph state per commit for reviewing pull requests. | Who calls this function? |
| [Agent operations](agent-ops/) | A control plane for production agents: each run with its prompt revision, trace, outputs and judgments, so you can see whether a prompt change helped. | Did the last change to its instructions make a workflow better? |
| [Biology R&D](biology-rd/) | A biology R&D system of record for scientists and AI agents. Maintain a registry, track inventory, document experiments and run computational analyses. | Which projects used this finding in a report? |
| [Research](research/) | A shared record of hypotheses, experiments, findings and reviews. Researchers and agents can check a conclusion against results from every recorded test. | Which results from testing this hypothesis are still uncited? |
| [Project and issue tracking](project-tracking/) | Plan projects across teams, triage requests, schedule issues in cycles and delegate work to agents while a person stays accountable. | Which issues are holding up this project? |
| [Cap table management](cap-table/) | Track shares, grants and conversions in a private company. Reconcile the register with provider statements and explain corrections to a prior close. | How many shares, options and warrants are outstanding in each class? |

> Agents working in this repository should read [AGENTS.md](AGENTS.md)
> and the selected cookbook’s `AGENTS.md` before making changes.

## What is in a cookbook

- **A data model.** Each `schema.pg` defines the records, links and
  constraints for the work.
- **Stored queries.** The questions the record answers and the changes people
  and agents make to it, each with a name.
- **Agent workflows.** Assignments to try with your own agent, the
  sources it needs and the results to check.
- **Review on branches.** An agent can propose a change for a person to
  review. Where provided, the [`act-agent` role](AGENTS.md#operational-rules)
  can write only on unprotected branches and cannot merge. Check each
  cookbook’s policy for other roles and where review relies on team practice.
- **Sample data.** Each `seed.md` explains the example and the answers to
  expect on a fresh graph.

## Try one

Replace `<name>` and `<folder>` with the cookbook you picked. Paste the
prompt into a coding agent such as Claude Code or Codex.

```text
Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the <name> cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/<folder>
```

The agent installs Omnigraph, loads the cookbook into a graph on your machine
and runs its questions. Then it asks what you want your own record to hold and
trims the cookbook to that.
[omnigraph.dev/onboarding.md](https://www.omnigraph.dev/onboarding.md) is the
guide it follows, and the place to read what each step does.

To serve a cookbook the way a team or several agents would share it, follow
[local setup](docs/local-setup.md).

## Version

The cookbooks are checked against Omnigraph **0.18.1** on every pull request.
For a graph made with an earlier release, see
[upgrading](docs/local-setup.md#upgrading).

## Contributing

[AGENTS.md](AGENTS.md) explains how to choose a cookbook’s scope, write
its README and agent instructions, and verify its promises. The
[use case directory](https://www.omnigraph.dev/use-cases) draws its
content from this collection.
