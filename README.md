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
| [Company brain](company-brain/) | Track decisions and commitments across teams. Agents can link each one to its source and flag decisions that depend on a disputed claim. | Which decisions are current, project by project? |
| [Engineering Context Graph](engineering-context-graph/) | Connect teams and services to design decisions, code changes, deployments and incidents so engineers and agents can assess impact and verify rollouts. | Which teams own the services and how do I reach them? |
| [Agent work queue](beads/) | Coordinate coding agents with a shared task queue modeled on Beads. Agents can find unblocked issues, claim work and record what they finish. | What can an agent claim now? |
| [Hardware program](hardware-program/) | Link hardware requirements to designs, budgets and test runs. When a design changes, find the tests to repeat and the budgets at risk. | Does each budget still close? |
| [Industry intelligence](industry-intel/) | Track companies, products and technologies across an industry. Review new evidence with an agent and decide whether to revise your market outlook. | Which patterns does new evidence contradict? |
| [Pharma intelligence](pharma-intel/) | Follow competitors’ drug pipelines and check which trial results, regulatory decisions or deals challenge the assumptions behind your program. | Which signals contradict an assumption the program relies on? |
| [Venture firm](vc-os/) | Track deals, find introductions to founders and check the evidence behind an investment thesis. Bring recent portfolio updates to the next board meeting. | Which active theses has new evidence contradicted? |
| [Second brain](second-brain/) | Keep notes, projects and commitments in a personal knowledge graph. Ask an agent to prepare a meeting brief or find the people you owe a reply. | What do I still owe this person? |
| [Personal health record](health-record/) | Keep lab results, medication history and vaccination records together. Compare readings with your own targets and prepare questions for a visit. | Which results are outside my own targets? |
| [Code graph](code-graph/) | A repository's definitions and the references between them, resolved by the TypeScript compiler, with one graph state per commit for reviewing pull requests. | Who calls this function? |
| [Agent operations](agent-ops/) | A control plane for production agents: each run with its prompt revision, trace, outputs and judgments, so you can see whether a prompt change helped. | Did the last change to its instructions make a workflow better? |
| [Biology R&D](biology-rd/) | A biology R&D system of record for scientists and AI agents. Maintain a registry, track inventory, document experiments and run computational analyses. | Which projects used this finding in a report? |
| [Research](research/) | A shared record of hypotheses, experiments, findings and reviews. Researchers and agents can check a conclusion against results from every recorded test. | Which results from testing this hypothesis are still uncited? |
| [Project and issue tracking](project-tracking/) | Plan projects across teams, triage requests, schedule issues in cycles and delegate work to agents while a person stays accountable. | Which issues are holding up this project? |
| [Equity management](equity-management/) | Manage a private company’s cap table, budget employee grants, track exercises and reconcile financing commitments with payments and issued shares. | Which approved grants still count against the hiring budget? |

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
