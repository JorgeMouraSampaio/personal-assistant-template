---
name: obsidian-process-meeting
description: >-
  Process a raw Granola/meeting note from this Obsidian vault's Meetings/ inbox
  into a clean, crosslinked meeting note (in Meetings/Processed Meetings/) plus
  actionable tasks. Use whenever the user says "process this meeting", "process my
  Granola notes", "turn this transcript into tasks", "what are my action items /
  CTAs from this meeting", or points at a note in Meetings/. Files a crosslinked note
  into Meetings/Processed Meetings/ (Date, Attendees, Company, Project as wikilinks),
  files the raw transcript into Meetings/Transcripts/ tagged RawTranscript, auto-creates any missing
  People/Company/Project notes, extracts every action item / call-to-action, and
  STAGES the USER'S OWN action items as tasks for validation. Every run, whether
  interactive or unattended, writes them to Tasks/Pending/Proposed Tasks.md.
  "Staged task" and "proposed task" are one and the same thing; use "staged".
  the user approves them from the rundown, and only then is a Task note written.
  This is task-entry METHOD 2; METHOD 1 is obsidian-create-task.
---

# Process Meeting (Granola inbox → filed note + transcript + tasks)

Granola dumps raw meeting notes and transcripts into `Meetings/Inbox/` as
Markdown. Those raw files have useful content but no vault structure: no
`[[wikilinks]]`, Granola's own frontmatter, and action items as loose prose. This
skill turns one raw meeting into (a) a crosslinked meeting note filed in
`Meetings/Processed Meetings/`, (b) its raw transcript filed in
`Meetings/Transcripts/`, and (c) a set of **staged tasks** for the user's own
action items, which the user validates.

**Vocabulary.** A "staged task" and a "proposed task" are the same thing: an
extracted action item waiting in `Tasks/Pending/Proposed Tasks.md`. Never treat
them as two concepts, never keep a separate "proposal list" in chat, and never
present them any other way than the lettered Staged tasks list.

**Tasks are staged, never auto-created.** Filing the meeting (note, transcript,
entities, `## Action items`) happens straight away and needs no sign-off: the
record has to get out of the inbox before the next Granola sync. Writing Task
notes is gated: the user validates the staged tasks first. See
"The staging gate" below; it is the one hard rule of this skill.

**Granola's summary note is the canonical record — never write your own.**
Processing = relabel and file Granola's note, crosslink it, and mine **it** (not
the transcript) for tasks. Claude adds frontmatter, wikilinks, and an
`## Action items` section — nothing else.

**Wait for the summary note.** Granola generates its AI summary minutes-to-hours
after the meeting; the transcript often syncs first. A transcript alone
(`type: transcript`, no paired `type: note` file with the same `granola_id`) is
**not processable** — leave both files in the inbox untouched and skip the
meeting; a later sync/scan will pick it up once the summary lands. Never
reconstruct a summary from the transcript.

Read `obsidian-base-cleanup` (vault model, wikilink quoting, `People/<Company>/`
folders, entity creation) and `obsidian-create-task` (task schema, numbering,
Status handling) first — this skill composes both.

## Folder model — why we move things OUT of the inbox, and rename the id key

Everything meeting-related lives under `Meetings/`. The **Granola Sync** plugin
dumps raw notes and raw transcripts into `Meetings/Inbox/` (its `customBaseFolder`
and `customTranscriptBaseFolder` both point there) — a **quarantined** inbox, so
the plugin's re-sync churn stays out of the `Meetings/` root. Two sibling
subfolders are permanent, Claude-owned homes:

| Folder | Owner | Contents |
|---|---|---|
| `Meetings/Inbox/` | Granola sync | raw notes **and** raw transcripts — **inbox**, transient, re-dumped every sync (plus a `README.md` explaining it) |
| `Meetings/Processed Meetings/` | this skill | clean crosslinked meeting notes, bucketed into `<YYYY>-wk.<WW>/` week subfolders — **the Meetings base** |
| `Meetings/Transcripts/` | this skill | raw transcripts, tagged `RawTranscript`, bucketed into matching `<YYYY>-wk.<WW>/` week subfolders, kept forever |

Processing **moves** artifacts from `Meetings/Inbox/` into the two permanent
subfolders, and within each into an **ISO-week subfolder** named
`<YYYY>-wk.<WW>` (e.g. `2026-wk.29`, the week the meeting happened). The Meetings
base is folder-filtered on `file.inFolder("Meetings/Processed Meetings")` — a
recursive path match, so the week subfolders are still indexed. `Meetings/Inbox/`
is excluded from Templater folder-templates so the sync never triggers a template.

**Computing the week bucket.** From the meeting date (`YYYY-MM-DD`), the bucket is
`<YYYY>-wk.<WW>` where `<WW>` is the zero-padded ISO week number and `<YYYY>` is
the note's calendar year. Compute it, e.g.
`date -j -f "%Y-%m-%d" "2026-07-16" "+%V"` → `29` → `2026-wk.29`. Create the
subfolder if it doesn't exist. Both the processed note and its transcript go into
the **same** week bucket (they share the same `Date`).

**Why quarantine the inbox?** Granola keeps re-fetching any meeting still in its
sync window and re-dumps the raw copy on every sync (~every 30 min), so deleting a
raw file from the inbox is whack-a-mole — it comes back. Confining that churn to
`Meetings/Inbox/` keeps the `Meetings/` root tidy (just the two permanent folders
+ `Meetings.base`), and the Meetings base never shows a duplicate because it only
indexes `Processed Meetings/`.

### Why we rename `granola_id` → `granola_ref` (critical)

The plugin builds a **vault-wide** cache of every Markdown file that carries a
`granola_id` frontmatter key (`getMarkdownFiles()` → keyed by `granola_id`). On
each sync it looks up that id **anywhere in the vault** and relocates/overwrites
that file back into `Meetings/Inbox/` with fresh Granola content.
**Moving a file out of the inbox is not enough** — as long as it still carries
`granola_id`, the plugin owns it and will drag it back and clobber it, no matter
what folder it sits in.

The fix: on every filed copy (processed note **and** filed transcript), rename the
frontmatter key `granola_id` → `granola_ref`. The plugin's cache never indexes
`granola_ref`, so the filed copy becomes invisible to the sync and is permanently
safe. Keep the value unchanged — it is still our dedup key.

**Dedup key = `granola_ref`.** Before processing a raw note, look for a note
**anywhere under** `Meetings/Processed Meetings/` (search its week subfolders
recursively) whose `granola_ref` equals the raw note's `granola_id`. If one exists it is already done — delete the re-synced raw note
(and its raw transcript) from `Meetings/Inbox/` and skip. This is what makes
re-syncs idempotent: the plugin re-dumps the raw note (with `granola_id`) into
`Meetings/Inbox/`, and we recognize it as already-filed via the matching
`granola_ref`.

**Dates.** The source of truth is **when the meeting actually happened** — the
date portion of Granola's `created` field, NOT `updated` (which is just the last
edit). The processed note and its transcript must carry the **same `Date`**.

## Workflow

### 1. Read the raw meeting file — and gate on the summary note
Read the target note in `Meetings/Inbox/` (the user names it, or process the most
recently modified; the auto-scan does all not-yet-filed ones).
**Gate:** the processable unit is Granola's **summary note** (`type: note`). If
only the transcript exists for a meeting, stop — report "summary not yet
generated, will process on a later pass" and leave the inbox untouched. Note the
summary's `granola_id`, `created` (→ meeting date), and its paired transcript at
`Meetings/Inbox/<title>-transcript.md` (same inbox). Skip already-done ones via the
`granola_ref` dedup check above. Identify: **date**, **attendees** (names + org),
the **company/client**, the **project or initiative** if any, **URLs/docs**, and
**action items**.

### 2. Resolve & crosslink entities (auto-create missing)
**Include the user as an attendee whenever they took part.** Granola records from
the user's account and routinely omits the account owner from the attendee list — they
show up as **"You"** in the transcript. So by default add `- "[[Jane Doe]]"`
to the processed note's `Attendees` (listed **first**), even when Granola's list
doesn't name them. **Exception:** some notes are imports/shares of meetings the user did
**not** attend — the tell is a transcript with **no "You" segments** (all speakers
are named/"Guest"). In that case do **not** add them; instead note in the body that
the user was not an attendee (so their own action-item weighting in step 5 is skipped).

For each attendee, company, and project:
- If a note already exists, link it. Attendees come from the calendar invite, so
  their spelling is reliable and a basename match is enough. Names in the body
  are not: see "Resolving a name" below.
- If not, **create it** per `obsidian-base-cleanup`: people under
  `People/<Company>/` (your own colleagues → `People/<your company>/`; external → their
  own company, creating a `Company`-tagged note if needed; prospective hires or
  unaffiliated contacts → `Company: External`, `People/External/`), client projects
  under `Projects/Client projects/<Company>/` and your own company's projects flat in
  `Projects/Internal projects/`. Fill only what the meeting honestly tells you;
  leave the rest blank. **Never create an initiative** from a meeting: link one
  that exists, or leave `Initiative` blank.
- A person's `Company` is their employer, inferred from email domain or context
  (`@amazon.com` → AWS, your own domain → your own company). "Sales team" and other group labels
  are not people — don't link or create them.
- **Append the new meeting to its Company note's `Meetings` field.** Add
  `"[[<processed meeting note>]]"` to the top of that company's `Meetings` list
  (most recent first) once the note is filed in step 3. Every `Company`-tagged
  note carries a `Meetings` field (blank if none yet) alongside `Projects`.

### Resolving a name (read this before linking or creating anyone)

Granola's summary carries the transcription's spelling, so a name in the body is
a **sound**, never a spelling. An exact basename match proves nothing: the vault
can hold a real `[[Karen Field]]`, the bookkeeper, while a "Karen" in a
conversation about the client's till system is Kieran Walsh, who runs it.
Resolve every person, company, and product named in the body this way:

1. **Check `known-names.md`** (next to this file). If the heard form is listed,
   use the listed entity, picking by the "How to tell" column when one sound
   maps to several people.
2. **Collect every sound-alike.** List the `People/` and `Companies/` notes
   whose name sounds like the heard form: same first name in another spelling,
   one or two letters off, a different language's version (Karen, Kieran,
   Ciaran; Jon, John, Joan). Do this even when one
   note matches the spelling exactly.
3. **Pick by context, not by spelling.** Read each candidate's `Role`,
   `Division`, `Company`, `Notes`, and the meetings that link them. Choose the
   one whose job fits what the sentence says they do. Staffing, allocation,
   scoping, or SOW talk points to a PM. Infra cost points to an infra engineer.
   A client's tech lead belongs to that client. The attendees and the meeting's
   company narrow it further.
4. **One fit: link it** and correct the spelling in the summary body, as the
   Judgment & safety exception allows.
5. **No fit, or two fits: do not link and do not create.** Write the name as
   plain text in `## People mentioned`, as
   `- Joan (unresolved name: could be [[A]] or [[B]])`, and ask the user in
   the report. An unattended run leaves that bullet as is; the next interactive
   run asks.
6. **Create a new person note only when no sound-alike exists** and the
   summary places the person (employer, role, or project). A bare first name
   that sounds like someone already in the vault is that person or is
   unresolved. It is never a new note.

The same goes for companies and projects: "Title Wheel" with no matching note
is a reason to look for a sound-alike or ask, never to coin an entity.

**Report every resolution.** The run summary (step 8) lists each name that was
changed or matched by sound, as `heard "Karen" → [[Kieran Walsh]]
(till system context)`, and each name left unresolved. When the user confirms or
corrects one, add the row to `known-names.md` in the same turn.

**Also crosslink people named in the body, not just attendees.** Granola's
summaries mention colleagues and contacts in prose (e.g. "Alex will…", "per
Priya"). Scan the summary for every **person** named beyond the attendees and,
for each one you can confidently identify, resolve or **create** their note the
same way, following "Resolving a name" above. This is how new people enter the vault. They get
linked via the `## People mentioned` section (step 3), **not** by editing links
into Granola's verbatim body. Judgment: create a note for any clearly-real,
placeable person (especially internal colleagues); **skip** garbled/uncertain
names and fleeting one-off mentions you can't place. New *companies/projects*
named in passing are only worth creating when they're clearly a real, relevant
entity — otherwise leave them as prose.

### 3. File Granola's summary note into `Meetings/Processed Meetings/<YYYY>-wk.<WW>/`
Create `Meetings/Processed Meetings/<YYYY>-wk.<WW>/<YYYYMMDD> <title>.md` — file it
into the meeting's **ISO-week subfolder** (see "Computing the week bucket" above;
create it if missing) and **date-prefix the filename** with the meeting date
(Granola's `created`, digits only, e.g. `2026-wk.21/20260521 GTM session.md`) so the
Meetings base sorts and reads chronologically. The wikilink target is folder-
independent — still the prefixed basename (`[[20260521 GTM session]]`),
and the paired transcript's `Meeting:` back-link must use it. Give it clean,
vault-shaped frontmatter, then **Granola's note body verbatim** (this is a
move-and-relabel, never a rewrite — Granola's summary IS the meeting record), then
two appended sections: `## Action items` and `## People mentioned`:

```yaml
---
tags:
  - Meeting
Date: 2026-05-21            # date the meeting happened (from Granola `created`)
Attendees:
  - "[[Jane Doe]]"
  - "[[John Smith]]"
Company: "[[AWS]]"          # or blank
Project: "[[Widget]]"       # or plain blank; never wikilink "General task"
Initiative:                 # "[[Widget Launch]]" when the meeting belongs to an initiative, else blank
Links:                      # any doc/ticket URLs mentioned
  - https://notes.granola.ai/t/...
Transcript: "[[<title>-transcript]]"
granola_ref: 0f1e2d3c-...    # renamed from granola_id so the sync can't reclaim this note; our dedup key. Drop Granola's title/type/created/updated
---
```

Do **not** carry over an `updated`/`Updated` field — it is intentionally not part
of the Meetings base.

### 4. File the transcript into `Meetings/Transcripts/<YYYY>-wk.<WW>/`
Move the paired transcript from `Meetings/Inbox/` to
`Meetings/Transcripts/<YYYY>-wk.<WW>/<title>-transcript.md` — the **same** week
subfolder as its processed note (create it if missing). Transcript filenames are
**not** date-prefixed (only the processed note in the Meetings base is); the week
subfolder gives them the chronological grouping. Keep its body verbatim, with
frontmatter: `tags: [RawTranscript]`, `Date:` = the same meeting date as the note,
`Meeting: "[[<YYYYMMDD> <title>]]"` back-link (the date-prefixed note basename), and
its `granola_id` **renamed to `granola_ref`** (same reason as the note — otherwise
the sync reclaims it). The move deletes it from `Meetings/Inbox/`. The note's
`Transcript` field points back at this file: `Transcript: "[[<title>-transcript]]"`.

**Add the transcript to its initiatives.** Append it to the `Related Transcripts`
list of the meeting's `Initiative`, of the initiative its `Project` belongs to, and
of any other initiative that has a section of its own in the summary. Use the full
path and a dated alias, in date order:
`- "[[Meetings/Transcripts/<YYYY>-wk.<WW>/<title>-transcript|YYYY-MM-DD <title>]]"`.

### 5. Extract action items / CTAs — from the summary note ONLY
Scan **Granola's summary note** (especially its "Next Steps" / action bullets)
for every action item, follow-up, commitment, or CTA. Capture the **action**,
**owner**, any **due date**, and related **people/links**. List them **all** under
`## Action items` in the processed note so it stays a complete record.
The transcript is stored for reference only — **never mine it for tasks**
(auto-transcription is too noisy to be a reliable source of commitments; Granola's
summary is the curated record of what was actually agreed).

### 6. Stage the USER'S OWN action items as tasks (do NOT create them yet)
Only items **the user** owns are task candidates ("I'll…", "the user will…", assigned to
the user). The user is always an attendee (step 2), so always weigh the action items for
their own. **"Note-taker" (or "notetaker") in a Granola summary means the user** — they own
the recording account — so any action assigned to the note-taker is theirs. For each of
the user's items, work out the full task shape per `obsidian-create-task`
(title, `Project`/`Initiative`/`Company` inherited from the meeting — plain
`General task` when the meeting had neither container, `Stakeholders` = the other
people on the item, `Due Date` resolved against the
meeting date / today or blank, `Links`, and
`Notes: From [[<processed meeting basename>]]`), then **write the block to the
staging queue** (see "The staging gate"). Nothing is written to
`Tasks/Task Notes/` until step 6b.

In `## Action items`, render the user's candidates as **plain** unchecked bullets
suffixed `(staged task, pending validation)`, never as `[[wikilinks]]`, since the
task note doesn't exist yet and would be a broken link. Older notes carry the same
marker worded `(proposed task, pending validation)`; read it as identical. Others'
items stay plain bullets naming the owner.

### 6b. Validate, then create
Run the staging gate below. Only the staged tasks the user approves become Task notes:
- Assign the **next free `Task Number`** at creation time (re-scan `Tasks/**`;
  never reuse a number projected earlier if the vault moved on), `Status: Not Started`.
- File flat into `Tasks/Task Notes/` (no per-project subfolders). No kanban step —
  the boards are TaskNotes views over the `Status` property and pick the task up
  automatically.
- **Register each task on its container**: append
  `- "[[<task title>|#<Task Number>]]"` to the `Related Tasks` list of the linked
  project or initiative note (see `obsidian-create-task`). A `General task` or
  `Personal Task` has no container, so nothing is appended.
- Back-fill `## Action items` in the processed note: each created task's bullet
  becomes `- [ ] [[Task title]]`. A rejected staged task keeps a plain bullet with
  `(not tracked as a task)`; the action item stays in the record either way.
- Delete the task's block from the queue.

A meeting whose staged tasks are still waiting is fully filed, with its
`(staged task, pending validation)` bullets. That is a complete, valid end state.

### 7. Write the `## People mentioned` section
After `## Action items`, append `## People mentioned` — a bullet list of `[[Person]]`
wikilinks for everyone **named in the body who is not already an attendee** (attendees
are already linked in frontmatter, so don't repeat them). This backlinks the meeting
onto each person's note. (Correcting an obvious ASR name typo in the body — per the
Judgment & safety exception — is the only editing allowed; otherwise the body stays
verbatim.) It's the payoff of the step-2 crosslinking. One bullet per person; add a few words of context where it
helps (`- [[Alex Reed]] — keen to take the proposal-review role`). If nobody beyond
the attendees is named, write `- None.`

### 8. Clean the inbox & verify
Delete the raw note from `Meetings/Inbox/` (its content now lives in
`Meetings/Processed Meetings/`; this avoids a basename collision and keeps the inbox
to only unprocessed items). Run the broken-wikilink check from
`obsidian-base-cleanup`: note→attendees, note→company/project/initiative,
note↔transcript, note→mentioned-people, task↔note, and each container's new
`Related Tasks` entry must all resolve. Staged tasks are
plain text, not wikilinks, so they can't break the check; if you see a
`- [ ] [[Task title]]` bullet whose note doesn't exist, a task was approved but never
written. Then summarize: attendees linked, people/entities created, transcript filed,
and which action items were **staged** as tasks vs. left as context. Do not list the
staged tasks one by one here: they appear in the rundown's Staged tasks section. List every name resolved by sound and every name left
unresolved, per "Resolving a name". Report created tasks with their real numbers only once they exist.

## The staging gate

Meeting-derived tasks are **staged tasks until the user says otherwise**. Extraction from a
summary is a judgment call (an owner can be misread, a "we should maybe" can look like
a commitment, one item can split into three), so the user reviews the list before it
lands in the Tasks base. This gate applies to **METHOD 2 only**: tasks the user asks for
directly (`obsidian-create-task`, METHOD 1) are already validated by the asking.

**One path for every run.** Interactive or unattended, the extraction always goes to
the staging queue, and the rundown always shows the queue. There is no separate
"proposal" list in chat. Do not present extracted tasks as projected `#numbers`, do
not wait for an answer in the same turn, and do not skip the queue because the user is
present.

### Staging (every run)

After filing the meeting, append one block per meeting to
`Tasks/Pending/Proposed Tasks.md`:

```markdown
### From [[20260716 GTM session]] (staged 2026-07-29)
- **Send the launch outreach to Sarah Chen**
  - Project: · Initiative: [[Widget Launch]] · Company: [[AWS]]
  - Stakeholders: [[Sarah Chen]], [[John Smith]]
  - Due Date: 2026-08-04
  - Links:
  - Notes: From [[20260716 GTM session]]
```

Store no `Task Number` (it would go stale). Carry both `Project` and `Initiative`
so the container survives the wait, with the unused one blank. Omit or leave blank
any field the meeting didn't give you. A meeting that yielded no staged task gets no
block. The note is **untagged** so it stays out of the Tasks base and the kanban
boards. The rundown reads it and lists every staged task, lettered A, B, C…, in its
Staged tasks section (see `obsidian-daily-rundown`).

### Approval

The user answers by letter, from the rundown's Staged tasks list.

- Blanket yes ("approve", "all good", "go ahead", "yes") → create every staged task.
- Selective ("drop C", "not F", "just A and B") → create the rest, delete the dropped
  ones.
- Edits ("D is due Friday", "retitle G to X", "that one is General task") → apply, then
  create. Re-show the corrected list only if the edits were substantial.
- Silence or a topic change → nothing is created; the tasks stay staged.
- **Never infer approval** from a message that only discusses the meeting, and never
  treat approval of one meeting's block as covering another's.

On approval, create the task (next free `Task Number` at that moment) and **delete its
block** from the queue; on rejection, delete the block and mark the meeting's
action-item bullet `(not tracked as a task)`. An empty queue means the file ends
after its header comment.

## Automatic processing (the auto-scan)
A local scheduled task (`obsidian-process-meetings` in `~/.claude/scheduled-tasks/`)
runs periodically and processes new meetings unprompted. It scans `Meetings/Inbox/`
(`Meetings/Inbox/*.md`, skipping `README.md`), dedups against
`Meetings/Processed Meetings/` (recursively, across week subfolders) by matching
`granola_ref` to each raw note's `granola_id`, and runs this workflow on anything
not yet filed — moving finished notes/transcripts out of the inbox and into their
`<YYYY>-wk.<WW>/` buckets so the next Granola sync can't overwrite them.
Transcript-only meetings (no `type: note` file yet) are left alone; they get
picked up on a later pass once Granola's summary has synced.
It **never creates Task notes** (nobody is there to validate): it stages its tasks in
`Tasks/Pending/Proposed Tasks.md` per the staging gate above, exactly as an
interactive run does.

## Judgment & safety
- **Never rewrite a note or transcript body.** Copy it verbatim; only add
  vault-shaped frontmatter + an `## Action items` section. Never substitute your
  own summary for Granola's — if the summary hasn't synced yet, wait.
  - **One exception — obvious ASR typos in proper nouns.** You may correct clear
    transcription manglings of names — people, companies, projects, events,
    products — in the summary body to their known-correct spelling (e.g.
    a mis-heard company name, a colleague's name spelled phonetically, an
    acronym heard wrong). Only when
    the correct entity is unambiguous; never rephrase content, fix "regular" prose,
    or change meaning. If unsure, leave it and flag it. `known-names.md` lists the
    manglings seen so far; "Resolving a name" (step 2) is the procedure. The transcript stays fully
    verbatim — correct names only in the summary body.
- **Move, don't leave copies in the inbox** — a leftover raw note in
  `Meetings/Inbox/` with the same basename as the filed one breaks wikilink
  resolution.
- Distinguish a real **CTA/action item** from mere discussion — don't manufacture
  tasks from every sentence.
- **Never write a Task note from a meeting without the user's explicit sign-off.** Filing
  the meeting is unconditional; creating tasks is not. When in doubt, stage it.
  Over-staging is cheap (they drop a letter); a task they never agreed to pollutes the
  base, the kanban, and the rundown.
- Prefer a blank property over an invented value; don't guess a due date or owner.
- Task `Status` frontmatter is the single source of truth (new tasks start
  `Not Started`); the kanban boards are TaskNotes views and update themselves.
