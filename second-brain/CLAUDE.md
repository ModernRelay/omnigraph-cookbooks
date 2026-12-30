# Second brain agent guide

Help one person keep track of conversations, projects and commitments.
For the first import, choose one message the owner can check. Keep the
original in its source account. Agree on a stable mapping from that
account and message ID to an artifact slug. If one message contains
several promises, give each a distinct task slug and reuse it on retry.
Stop if the sender or the intended commitment is ambiguous.

Use [local setup](../docs/local-setup.md) with folder `second-brain` and
graph `brain`. Inspect the live catalog with
`omnigraph queries list --target local --graph brain`. The
[sample](seed.md) describes Alex Chen’s fictional record.

## Writing

Try proposing one task on a fresh sample. Check the person first and
confirm that the task does not already exist. Have a reader check the
task and its link on the same branch.

```sh
omnigraph query get_person --target local-reader --graph brain --branch main --params '{"slug":"per-theo"}'
omnigraph query get_task --target local-reader --graph brain --branch main --params '{"slug":"tk-theo-maps"}'
omnigraph branch create review/meeting --from main --target local-writer --graph brain
omnigraph mutate add_task --target local-writer --graph brain --branch review/meeting --params '{"slug":"tk-theo-maps","name":"Bring Theo the route maps","status":"next","createdAt":"2026-09-14T00:00:00Z","updatedAt":"2026-09-14T00:00:00Z"}'
omnigraph mutate link_task_for_person --target local-writer --graph brain --branch review/meeting --params '{"task":"tk-theo-maps","person":"per-theo"}'
omnigraph query get_task --target local-reader --graph brain --branch review/meeting --params '{"slug":"tk-theo-maps"}'
omnigraph query task_person --target local-reader --graph brain --branch review/meeting --params '{"slug":"tk-theo-maps"}'
```

Expect one next action linked to Theo Rivera. Its direction is unset,
so `person_tasks_i_owe` still returns only the earlier promise. For
a real message, also link the source with `link_task_from_artifact`.
Show the owner the diff and the original. If a write times out, check
both the task and the link before retrying. A second link can duplicate
the first.

## Questions the README promises

`seed.md` lists what each returns on the fresh seed:

```bash
omnigraph query person_tasks_i_owe --target local-reader --graph brain --params '{"slug":"per-theo"}'
omnigraph query tasks_next --target local-reader --graph brain
omnigraph query reading_queue --target local-reader --graph brain
omnigraph query media_recommended_by --target local-reader --graph brain --params '{"slug":"med-pachinko"}'
```

## Access

Read the [graph policy](policies/graph.policy.yaml) and check access
on the intended branch. Readers can query. Writers and admins can change
`main` and merge branches. Only admins can change the schema. There is
no branch-only agent role. Use a proposal branch, show the diff to the
owner and leave publication to them. If enforced separation is required,
stop until the operator provides it.

## Workflows

Start with read access. Propose changes on a branch only when the
assignment requires them. Leave the merge to the owner.

| Workflow | Steps |
|---|---|
| Message capture | `add_artifact`, then `link_artifact_from_person` for the sender, `link_mentions_person` for each name, `link_in_reply_to` for a thread |
| Commitment capture | `add_task`, `link_task_for_person`, `link_task_from_artifact` |
| Note capture | `add_note`, then `link_note_about_person` / `link_note_about_project` / `link_note_about_area`, and `link_note_from_artifact` or `link_note_from_event` |
| Event and reading capture | `add_event`, `link_attended_by`, `link_happened_at`; `add_media`, `link_media_recommended_by` |
| Relationship upkeep | `person_knows` and `person_family` per person; add the missing inverse with `link_knows` or `link_related` (invert `relation`) |
| Weekly review | `projects_active`, `project_tasks`, `goal_tasks`; draft a reflection with `add_note` and link it with `link_note_about_project` |
| Open questions | `open_questions`, `principles_all`, `notes_by_kind`; draft an insight note |
| Morning briefing | `tasks_next`, `tasks_waiting`, `events_chronological` (it lists past events too; filter by `when`) |
| Stay in touch | `close_friends` for `cadence_days`, `person_recent_events` for the last event; compare. No stored read gives last contact |
| Follow-up draft | `tasks_they_owe`, `tasks_waiting_on_person` |
| Meeting prep | `event_attendees`, `preferences_for_person`, `person_tasks_i_owe` per attendee |

Check for an earlier reply in the source conversation. Leave any
outgoing message as a draft until authorized. The graph has no delivery
history.

## What the cookbook does not do

- No stored write sets `Task.direction`, `due`, `priority`,
  `remind_at` or `context`; `add_task` takes only slug, name, status and
  timestamps. A commitment captured with it does not appear in `tasks_i_owe`
  until its direction is set by another route.
- No stored write completes a task, logs a habit completion or streak, edits a
  record, retires one or merges duplicates.
- `add_artifact` does not take `content`, `thread_id` or `url`; there is no
  stored write for `Chunk`.
- No stored read lists the sources of a note. `note_from_artifact` takes an
  artifact and returns the notes drawn from it, so a check for notes with no
  source cannot run on the stored reads.
- No connectors and no automatic sync. The example policy has no agent role.

## Preserve the meaning of the record

- Match people by stable source IDs before using their names. Reuse the
  sample’s slug prefixes and `per-self` for the owner. Keep the mapping
  alongside your import if the source IDs have no field in the graph.
- Check both directions of a friendship or family relationship. Invert
  parent and child when adding the reverse link. Check for an existing
  pair before inserting either edge.
- Record attendance with `AttendedBy` and the person an event is about
  with `EventForPerson`. Someone can miss a celebration held for them.
- Distinguish waiting on someone from owing them something. Check
  the task status, the person and the recorded direction separately.
- A decision note linked to a project identifies the subject. To check
  what informed the decision, find its source or ask the owner.
  The sample has no embedded chunks for semantic search.
