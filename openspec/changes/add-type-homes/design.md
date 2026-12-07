# Design

## Context

See `proposal.md` for the reasons. The scope comes from the maintainer's brief for PL-997
(2026-12-07). It fixed the direction: one declared place for "type → template → folder
inside a topic → required fields", read by ingest, compile, import, lint and onboarding,
and a soft gate (a warning, never a blocked commit). It left three decisions to this
design: which file holds the declaration (D1), how lint warns without flooding the report
(D6), and what counts as one correction of the ingest plan (D8). Facts checked on
2026-12-07 at `acf53bc` (0.5.1):

- **`schema.yml`** (owned class) maps each type to its `required` fields. Its header says
  that deleting it makes lint fall back to the built-in type list with no required-field
  enforcement. It has changed once since the first commit (a comment).
- **`lint_scan.py`** allows the keys of `schema.yml`, or `DEFAULT_TYPES` without it, plus
  `NOTE_TYPES` from `.kb-onboard.json` (no required fields for those). It reads YAML with
  PyYAML: without PyYAML it treats `schema.yml` as absent; invalid YAML makes it fail, and
  the pre-commit hook then blocks the commit and shows the error. Its output keeps
  `issues`, `counts` and the list of advisory classes in `warnings`; the hook blocks only
  on `missing_frontmatter` and `schema_violation`, and the weekly `kb-maintain` workflow
  lists the `warnings` classes apart.
- **Onboarding** writes `NOTE_TYPES` (`a | b | c`) into `.kb-onboard.json`, which fills
  `type: {{NOTE_TYPES}}` in `AGENTS.template.md`, and prunes `content/templates/` to the
  chosen types. The add-review-loop design (bug 11) rejected writing those types into
  `schema.yml`: an owned file the owner edits turns every later template change to it into
  a conflict at upgrade.
- **The template's own types break 1:1.** `knowledge-note` has two templates
  (`knowledge_note_info.md`, `knowledge_note_how_to.md`) and two subfolders
  (`KNOWLEDGE/INFO/`, `KNOWLEDGE/HOWTO/`). Every template file carries its type in its
  frontmatter.
- **The ingest plan** shows, per source, `Claims`, `Create`, `Add to` and `Contradicts`.
  It names no folder and no type, so today the owner cannot correct a place there.
- **`/b:upgrade`.** Seeded files (`content/**`, `README.md`) are never created, changed
  or deleted; the dry run lists their upstream changes as information. Nothing under
  `content/` is ever written. An owned path that has a baseline in the stamp but is no
  longer shipped as owned is proposed for deletion, selected when the local file is
  pristine (`planner.py`, `plan_upgrade`). After the upgrade commit, the skill may offer
  a commit of its own on the owner's yes (the `.gitignore` follow-up).
- **`oplog.py`** accepts any `--count key=N` with a lowercase key; `review_data.py` sums
  the counts per operation without knowing the keys.
- **The starter notes** (`content/REFERENCE/`, two `knowledge-note`s) sit in the topic
  folder itself.

**Parallel change.** `add-gap-research` (PL-996) modifies the `operation-log` requirement
"Skills that write or move notes append one row per run", the `ingest-plan` requirement
"The batch flag is a valid argument" and the `ingest-backlog` requirement "Batch mode
keeps its meaning", and changes `brain-ingest/SKILL.md`. Its D7 (inbox paths as
arguments) and D11 (an ingest started by gap research appends its usual row) do not
conflict with this design (D14).

## Goals / Non-Goals

**Goals:**

- One file says, per type, which fields a note needs, which template a new note starts
  from and where its notes live inside a topic. Every reader takes it from there.
- The owner's own types fit in the same file, and the file is the owner's: an upgrade
  never overwrites it.
- An existing base gets a declaration that describes it as it is, so its first lint after
  the change shows the real outliers, not its whole layout.
- A misplaced note is reported, never blocked, and never moved by lint or upgrade.
- The owner's corrections of placement in the ingest plan are counted, as the one measure
  of placement quality from now on.

**Non-Goals:**

- A hard gate: no new blocking class, no change to `.githooks/pre-commit`.
- Moving existing notes. Lint states, the owner moves (`/b:refactor`).
- Collections as a new mechanism (a separate store or database). The declaration only
  has to leave room for a table view generated from note fields later: it is plain YAML
  with one entry per type.
- Declaring topics. Topics stay in the `AGENTS.md` topic table; a folder in the
  declaration is relative to whichever topic a note belongs to.
- Renaming the types that skills rely on by name (`compiled-note` in compile,
  `answer-note` in Q&A, `tool` in watch). Those name what a skill writes or reads; the
  declaration says where such notes live.
- A report of the correction rate. The count goes into the log now; `/b:review` already
  sums it per operation; a rate is a later change, once there are data.

## Decisions

### D1. The declaration is `schema.yml`, and `schema.yml` becomes the base's own file *(brief point 1)*

The brief's conditions: the owner's own types fit in the same place; a base without the
file has a named fallback; the file's class keeps `/b:upgrade` from overwriting the
owner's changes, and an existing base still gets a declaration with rows for the types it
uses. The options:

| Option | Owner's types in it | Upgrade keeps owner's edits | Existing base gets one | Verdict |
|---|---|---|---|---|
| A. `schema.yml` grows, stays **owned** | only by editing an owned file | no: every later template change to it is a conflict (bug 11) | yes for pristine copies, without the owner's types | rejected |
| B. `schema.yml` grows, moves to **seeded** | yes | yes: the upgrade plan never writes it | generated from the base after the upgrade (D5) | **chosen** |
| C. a new seeded root file (`note-types.yml`), `schema.yml` retired | yes | yes | generated, but the upgrade deletes a pristine `schema.yml` first, so the generator has to recover the old required fields from history or a backup | rejected |
| D. a file under `content/` (next to the templates, like `_privacy.md`) | yes | yes | no: an upgrade never writes under `content/`; it would need an exception to "Notes are never touched" | rejected |
| E. a key in `.kb-onboard.json` | yes | yes | adoption can create the file, but not the rows | rejected: a render-values file, JSON without comments, not a place an owner opens |
| F. a table in `AGENTS.md` | yes | only while `AGENTS.md` is untouched | re-render only | rejected: instructions, not data; lint would parse prose |

**B, because** `schema.yml` already is "the frontmatter contract per note type": lint
and the hook read it, owners know it, and every base has one. Growing it keeps one name
and one file. Moving it to the seeded class does for this file what bug 11 wanted for
`NOTE_TYPES`: the owner edits it freely and no upgrade asks about it again. And unlike C,
every base keeps its own `schema.yml` (pristine, edited or deleted) through the upgrade,
so the generator (D5) starts from the base as it was.

**What B costs.** The planner would propose deleting `schema.yml` in every base, because
the path has a baseline in the stamp and the new source no longer ships it as owned. The
planner gets a general rule (it is also what any later owned-to-seeded move needs): a
path the source ships in the seeded class is neither changed nor deleted, leaves the
stamp's owned files, and the dry run lists it as handed over to the base. Template
changes to the default declaration no longer reach existing bases by themselves; the dry
run lists them as information (seeded), and `CHANGELOG.md` says what to add, as it does
for the note templates today.

*Alternative for the maintainer to pick instead:* C, if a new name is worth a migration
step that reads the pre-upgrade `schema.yml` from git (`HEAD~1`) or the backup folder.

### D2. The shape of the declaration

`format: 2` marks the new shape; a file without it is the `0.5.1` shape (format 1). The
template ships:

```yaml
# The note types of this base. For each type: the fields every note of that type must
# have, the templates a new note starts from, and where its notes live inside a topic
# folder. /b:ingest, /b:compile, /b:import, /b:lint and /b:onboard read this file; no
# skill keeps a list of its own. It belongs to your base: /b:upgrade never overwrites it.
#
# required:  fields /b:lint checks; the optional pre-commit hook blocks a note without one.
# templates: files in content/templates/, each with the folder inside a topic where a
#            note made from it goes. The first template is the default.
# folders:   more folders inside a topic where notes of this type may also live.
#
# A folder covers everything below it, "." is the topic folder itself, and an empty value
# means no folder. A type with no folder at all may live anywhere, and lint never warns
# about where it is.
format: 2
types:
  basic-note:
    required: [title, date, type]
    templates:
      basic_notes.md: NOTES
  knowledge-note:
    required: [title, date, type, tags, summary]
    templates:
      knowledge_note_info.md: KNOWLEDGE/INFO
      knowledge_note_how_to.md: KNOWLEDGE/HOWTO
  tool:
    required: [title, date, type, tags, summary]
    templates:
      tool.md: TOOLS
  book-note:
    # (the existing comment on source: / sources: stays)
    required: [title, date, type, tags]
    templates:
      book.md: BOOKS
  answer-note:
    required: [title, date, type, summary]    # saved in _outputs/answers/, which lint does not scan
  compiled-note:
    required: [title, date, type, tags, summary]
```

A type of the owner's own, with no template and its own folder, reads:

```yaml
  recipe-note:
    required: [title, date, type]
    folders: [RECIPES]
```

Rules every reader applies (and `note_types.py` implements, D4):

- **Accepted folders of a type** = the folders of its templates plus `folders:`. Empty →
  the type may live anywhere.
- **Where a new note goes:** its template's folder; with no template folder, the first of
  `folders:`; with none, the topic folder.
- **Matching:** a note's folder is its path below `content/<TOPIC>/`, `.` for the topic
  folder itself. It is inside an accepted folder `F` when it equals `F` or lies below it,
  compared segment by segment and case-insensitively (Windows and macOS treat the two
  spellings as one folder). `.` matches only the topic folder itself. A note directly
  under `content/`, outside any topic, is never checked.
- **Templates** are file names in `content/templates/`. A name that does not exist there
  is a problem `note_types.py show` reports; readers then write without that template.

*Rejected:* parallel lists (`templates: [...]`, `folders: [...]`, paired by position):
pairing by position breaks silently when an owner edits one list. A list of objects
(`- {file: …, folder: …}`): unambiguous but twice as long for the same content.

### D3. The fallback, named

`note_types.py` reports where its answer came from, in `source`:

1. `schema.yml` with `format: 2` → the declaration alone. `NOTE_TYPES` is not read.
2. `schema.yml` without `format` (the `0.5.1` shape) → its types and required fields, plus
   `NOTE_TYPES` without fields, no templates, no folders.
3. No `schema.yml`, or PyYAML missing → `DEFAULT_TYPES` plus `NOTE_TYPES`, no fields, no
   templates, no folders.

Case 2, and case 3 in a base that has `NOTE_TYPES`, give lint exactly the types and
fields of `0.5.1`, and with no folders lint never warns about a place. A base onboarded
after this change has no `NOTE_TYPES` (D11), so in case 3 its own types are unknown
(Risks). Ingest and compile then choose the folder by judgment within the topic and say in
their plan that the base has no declaration. The lint report says that placement is not
checked and names the command that writes a declaration (D5). What else an upgraded base
sees before it has a declaration is listed in the proposal; it is more than lint.

A `schema.yml` that is not valid YAML makes `note_types.py` and `lint_scan.py` fail with
the file and line, as `lint_scan.py` does today; the hook then blocks with that error. A
broken contract file should stop commits loudly rather than switch enforcement off.

### D4. One reader: `note_types.py`

A new script, `.claude/skills/brain-lint/scripts/note_types.py` (standard library plus
PyYAML, like `lint_scan.py`, which imports it):

- `show` prints JSON: `source` (D3), `types` (per type: `required`, `templates` with their
  folders, `folders`, and the computed `accepted` and `new_note_folder`), and `problems`
  (a template file that does not exist, a folder value that is not a relative path).
- `init` builds a declaration from the base (D5). `--write` writes it; without it, it
  prints the declaration and what lint would warn about after it.

The skills (ingest, compile, import, onboarding, upgrade) run `show` and use its answer.
The matching rules of D2 live only in this script. `lint_scan.py` keeps `DEFAULT_TYPES`
and `load_onboard_types()` as the fallback D3 names, now called from `note_types.py`.

*Rejected:* each skill reading `schema.yml` itself. Four prose copies of D2 and D3, and
the fallback would drift between them.

### D5. An existing base gets a declaration built from its own notes

`/b:upgrade` delivers the new `schema.yml` to fresh clones only (seeded). An existing base
keeps its file; placement checks start when it has a format-2 declaration. So, once per
run, after the commit of the last cycle (Phase 7: the upgrade, or an adoption that no
upgrade follows, as when the base is adopted onto the newest release or the owner
declines the upgrade cycle), when the base then has `note_types.py` and `schema.yml` is
missing or has no `format: 2`, the skill runs `note_types.py init`, shows the declaration
and the number of notes lint would then warn about, and on the owner's yes runs
`init --write` and commits `schema.yml` alone (`chore: declare note types`). Without git,
`init --write` first copies the previous `schema.yml` to
`.kb-upgrade-backup/schema-<UTC timestamp>.yml`. A base adopted onto an older release has
no `note_types.py` yet and gets the offer after its upgrade. An owner who declines keeps
the fallback; `init` can be run any time later.

This write is the one exception to "the upgrade never writes a seeded file": it is not
part of the plan, it is built from the base rather than copied from the template, it
needs the owner's yes, and it has a commit of its own, as the `.gitignore` follow-up of
Phase 7 has today. The `template-manifest` delta names it.

`init` describes the base, it imposes nothing:

- **Types:** every type the base accepts today. With a format-1 `schema.yml`: its keys
  and `NOTE_TYPES`. Without `schema.yml`: `NOTE_TYPES` and the built-in types at least one
  note uses. A type that is `bad_type` today stays undeclared. When this gives no type
  at all, `init` refuses and writes nothing. A declaration without types would make
  every new note's type unknown, and the fallback keeps the built-in list.
- **Required fields:** from the format-1 `schema.yml`; none for a type it does not list.
  Without `schema.yml` none at all: that owner switched enforcement off, and `init` keeps
  it off and says so.
- **Templates:** every file in `content/templates/` whose frontmatter `type:` is a
  declared type. A template of an undeclared type is listed and left out.
- **Folders, from where the notes already are:** a folder is declared for a type when it
  holds at least two of its notes and, unless it is the topic folder itself (`.`), no
  other type has more notes there. A single note in an odd folder stays an outlier, and a
  type that dominates no folder gets none (so nothing warns about it).
- **Template ↔ folder:** a template gets its default folder from the template release
  (`basic_notes.md` → `NOTES`, `knowledge_note_info.md` → `KNOWLEDGE/INFO`, …: a constant
  in `note_types.py`, which a test keeps equal to the template's `schema.yml`) when that
  folder is among the type's declared folders; otherwise the type's folder with the most
  notes. Declared folders that no template got go to `folders:`.
- `init` writes a fixed layout with the header of D2. Comments the owner added to a
  format-1 file are not carried over; the preview says so.

The guarantee this gives (and the trial checks): **every note that passed the pre-commit
hook before passes it after the declaration is written**. No type it used becomes unknown,
no field becomes required that was not.

*Rejected:* writing the template's defaults into existing bases. In the bases made from
the template every note sits in the topic folder itself; default folders would turn the
whole base into warnings on the first lint.

### D6. The soft gate in lint *(brief point 3)*

`lint_scan.py` gets one warning class, `outside_type_folder`, added to `WARNINGS`:

```
content/AI/BOOKS/Some Tool.md (type=tool, folder=BOOKS, accepted=TOOLS)
```

for a note of a declared type that has accepted folders (D2) and lies in a topic outside
all of them. A type without folders, an unknown type and a note outside any topic are
never in it. Being a warning, it never blocks: the hook reads only `missing_frontmatter`
and `schema_violation`, and stays as it is. The scanner's output also gains a `types`
field (`source` and `problems` from D4); every existing class and field keeps its name,
and under a fallback source every finding reads as in `0.5.1`.

**How the owner's own subfolders stay out of the way:**

1. `init` declares every folder the base already uses for a type (D5), so an existing
   base starts with its outliers only.
2. The report groups `outside_type_folder` by type and folder: one line per group, with
   the count, the topics and at most three notes, and two next steps: move them with
   `/b:refactor`, or add the folder to `folders:` of that type in `schema.yml`. A folder
   of the owner's own is one line and one edit, however many notes it holds.
3. A type the owner leaves without folders is never checked.

*Rejected:* warning only when a note sits in a folder that is another type's home. It
misses a note in the topic folder and in any folder nobody declared, which is where most
misplaced notes land. A per-folder ignore list: a second list next to `folders:` that says
the same thing.

**The closest type.** With a format-2 declaration, a `bad_type` finding gets
`, closest=<type>` inside its parentheses (`… (type=recipe-notes, closest=recipe-note)`):
the declared type whose name is closest, or, when no name is close, the one declared type
whose non-root accepted folder holds the note. Names are compared without a trailing
`-note` or `-notes` (`difflib.get_close_matches`, cutoff 0.75), so `mystery-note` is not
taken for `answer-note`. Under a fallback source (D3) the finding stays as in `0.5.1`, so
the existing tests, which use no format-2 file, keep their exact strings; two tests that
compare the whole list of warning classes or output keys gain the new entries. The report says "unknown
type `recipe-notes`: did you mean `recipe-note`?" and the existing next step (declare it
in `schema.yml`). Two declared types used for one kind of note (the drift the brief
mentions) are not unknown; the `outside_type_folder` line shows them when one type's notes
sit in the other's folder.

### D7. Ingest takes template and folder from the declaration, and its plan shows them

After PL-996 is merged (D14):

- Phase 2 step 1 chooses the topic as today and takes the type's template and folder from
  `note_types.py show`. The hard-coded subfolder list goes (it held a folder from one
  base). YouTube sources keep `type: knowledge-note` when the declaration has that type,
  with its default template and folder; otherwise they are classified like any source.
- Phase 2 step 4 and "See also" point to `schema.yml` instead of the missing table.
- The plan names the folder and the type of every note it creates:

  ```
  Create:      [[<Main note>]] (main) → <TOPIC>/<folder>/, <type>; [[<New note>]] → <TOPIC>/<folder>/, <type>
  ```

  so a wrong place is corrected in the one reply the plan already asks for. An existing
  note keeps its place and is not annotated.
- In the fallback (D3) the plan says the base has no declaration and the folder is
  ingest's choice.

### D8. One correction, and the `corrected=N` count *(brief point 5)*

After the owner's reply, ingest compares the notes the plan proposed to create with the
notes the run creates. **One correction is one note** that the reply:

- puts in another folder, or gives another type (both at once: one);
- adds to the plan (a note split off, a subject the plan missed) or removes from it (a
  note dropped, a note merged into another planned note: the one merged away).

Not counted: a corrected reading of a source (`Claims`), a new title, changes to
`Add to` or `Contradicts`, a cluster option chosen from the ones offered, a skip
confirmed or reversed. Those are about what a source says or about a choice offered, not
about where a note lands. Notes the run only updates are left out because their place was
settled when they were created.

Counting by note keeps the number comparable with `created=` in the same row: a reply
that moves five planned notes to another folder means five notes would have landed
wrong. The row:

```bash
python .claude/skills/brain-reindex/scripts/oplog.py append --op ingest --count sources=3 --count created=2 --count updated=5 --count corrected=1 …
```

- `corrected=0`: the owner confirmed the plan as it was.
- **No `corrected` key** in batch mode: nobody reviewed a plan, and `0` would claim they
  did. Readers treat a missing key as unknown.
- A cancelled plan appends no row (as today).
- The ingest started by gap research (PL-996 D7, D11) shows the plan and appends its
  usual row, so it carries `corrected=` like any interactive ingest.

`oplog.py` already accepts the key, and `review_data.py` sums it per operation, so no
code changes for the count itself. The rate (corrections over created notes, over rows
that carry the key) is left to a later change (Non-Goals).

*Alternative for the maintainer:* also count reading corrections, as a second key
(`reread=N`). Not proposed: the brief asks for a measure of placement.

### D9. `/b:compile` shows its target before writing *(brief point 4)*

After it has read the notes and before it writes, compile sends one message and waits:

```
Compile: [[<Title>]]
  Type:      compiled-note
  Folder:    <TOPIC>/<folder>/     (from schema.yml; the topic folder when the type declares none)
  Draws on:  [[<Note>]], [[<Note>]], … (<n> notes)
  Contradictions: <k> | none
Reply OK to write it, or correct the title, type or folder. Reply "cancel" to stop.
```

The topic is the one most of the drawn-on notes share. It writes as confirmed or
corrected; on "cancel" it writes no article, changes no note and appends no log row. A
run where nobody can reply stops after this message the same way: compile has no batch
mode. Indexes it found out of date and rebuilt before the message, as the navigation
protocol asks of every operation, stay rebuilt (Paweł's decision of 2026-12-07, after
the trial).

This holds from the upgrade on, declaration or not, and it changes one use: a scripted,
unattended compile (`claude -p "/b:compile …"`) used to write and now stops before
writing. The proposal lists it under `Changed`, not **BREAKING**, because no file or
commit an owner keeps is affected; the entry says the effect in one sentence. Paweł
chose `Changed` on 2026-12-07 (the alternative was **BREAKING**, with the migration step
"run `/b:compile` in a session where you can reply").

### D10. Import proposes folders from the declaration

Prompt B proposes, for an incoming note whose folder does not exist here, the closest
topic of this base plus the folder its type declares here. A note whose folder exists
here but is outside its type's accepted folders becomes a Prompt B row as well, so an
import does not create warnings the owner never saw. The limit of two prompts per run
holds: both cases go into the one Prompt B table. An incoming type that this base does
not declare is written as it is, and the import report names it (lint then reports it as
unknown, with the closest type).

### D11. Onboarding writes the declaration; `NOTE_TYPES` and `{{NOTE_TYPES}}` go

- Interview question 4 shows the template's declaration as a table (type, templates with
  their folders, required fields). The owner removes or adds types and may change or
  clear a type's folders. For a type of their own they name an existing template or none,
  and a folder or none; such a type gets `required: [title, date, type]`, fields every
  note ingest writes already has.
- Phase 3 edits the clone's `schema.yml` to the answers, runs `note_types.py show` and
  fixes any `problems` before going on, and prunes `content/templates/` (step 7) so that
  the declaration names no deleted template.
- `NOTE_TYPES` is no longer written. `AGENTS.template.md` loses `{{NOTE_TYPES}}` (its
  frontmatter example says `type: <a type declared in schema.yml>`) and the "Sub-patterns
  within topics" sentence, which becomes a pointer that holds in both cases: the types and
  their folders are what `note_types.py show` prints (it lists the fallback types too);
  a type with no folder, or a base with no declaration, keeps its notes in the topic
  folder or a subfolder chosen within the topic. An existing base keeps
  `NOTE_TYPES` in its `.kb-onboard.json`; only the fallback reads it. An untouched
  `AGENTS.md` is re-rendered by the upgrade as usual (an extra value in `.kb-onboard.json`
  is harmless to `render.py`).
- Reconfigure re-renders from `.kb-onboard.json` and leaves `schema.yml` alone; types are
  edited in `schema.yml`.

### D12. The starter notes move into their type's folder

The two `knowledge-note`s in `content/REFERENCE/` move to
`content/REFERENCE/KNOWLEDGE/INFO/`, and the starter indexes are rebuilt, so a fresh clone
shows the layout the declaration describes and lints without warnings. Wikilinks resolve
by name, so nothing else changes. Existing bases keep their copies (seeded).

### D13. Descriptions follow the pattern

`skill-descriptions` requires the pattern for a skill whose behaviour the owner sees
change: `brain-lint` (new warning, closest type), `brain-compile` (asks before writing),
`brain-import` (proposals), `brain-onboard` (the declaration) and `brain-upgrade` (the
offer after the commit) adopt it: a single-quoted "Use when …" description of at most 500
characters, a `## Calibration` section and a fixed output shape. `brain-ingest` already
follows it; its description stays as PL-996 leaves it.

### D14. Living next to PL-996

- **Specs.** This change modifies none of the requirements PL-996 modifies. In
  `operation-log` and `ingest-plan` it only adds requirements, so the two changes can be
  archived in either order without one overwriting the other.
- **Code.** Everything except `brain-ingest/SKILL.md` can be implemented before PL-996 is
  merged. The ingest part (D7, D8) waits for the merge and a rebase onto the new
  `origin/main`, because PL-996 rewrites the same steps (arguments, plan block, batch
  mode). The plan line of D7 and PL-996's `Origin:` line are separate lines of the same
  block.
- **`CHANGELOG.md`.** Both changes add to `[Unreleased]`; the later one rebases.

## Risks / Trade-offs

- [The planner rule touches the riskiest code of the template] → one general rule with
  tests in `test_planner.py` and `test_adopt.py` (pristine, edited and deleted
  `schema.yml`), and an upgrade of an older copy in the trial.
- [A folder holding two misplaced notes is declared by `init`] → the owner sees the
  declaration before it is written, and the threshold keeps singletons as warnings.
- [Template improvements to the default declaration stop reaching existing bases] → the
  dry run lists them as seeded information, and `CHANGELOG.md` says what to add.
- [An owner breaks the YAML] → the scanner fails with the line and the hook blocks, as
  today with `schema.yml`.
- [Comments in a format-1 `schema.yml` are lost when `init` rewrites it] → the preview
  says so; the old file stays in git history or the backup folder.
- [`corrected` is counted by the agent, not by a script] → a concrete definition (D8),
  and the trial corrects one plan on purpose and checks the row.
- [Case-insensitive matching on a case-sensitive file system] → two folders that differ
  only in case are taken as one; rare, and only a warning depends on it.
- [Compile now waits for a reply] → one more message per compile; the plan is where a
  wrong folder is cheapest to fix, as in ingest. An unattended compile writes no article
  and no log row (D9).
- [PyYAML missing in a base onboarded after this change] → its own types live only in
  `schema.yml`, which the fallback cannot read, so lint reports their notes as
  `bad_type` (a warning; the hook does not block on it). `show` names the source as the
  built-in list for lack of PyYAML, and the lint report says to install it
  (`requirements.txt`). Bases onboarded before keep `NOTE_TYPES` and behave as in
  `0.5.1`.

## Migration Plan

- **Fresh clones** get the format-2 `schema.yml`; onboarding edits it.
- **Existing bases:** `/b:upgrade` brings the scripts and skills, keeps `schema.yml` as it
  is, and offers the declaration (D5) in a commit of its own. Until the owner accepts,
  lint keeps the types and fields of `0.5.1` and checks no placement; compile already
  asks before writing (the proposal lists what changes at once). To do it later:
  `python .claude/skills/brain-lint/scripts/note_types.py init`, then `--write`.
  The upgrade *to* this release runs the base's own `0.5.1` skill, which has no offer;
  its Phase 7 runs what the changelog entries ask for, so the `Added` entry asks for
  `init` and, on the owner's yes, `--write` and the commit. The skill's own offer starts
  with the upgrade after it.
- **`CHANGELOG.md`** under `[Unreleased]`: `Added` (the declaration in `schema.yml`, the
  `outside_type_folder` warning and the closest-type hint, the `corrected` count),
  `Changed` (`schema.yml` belongs to the base and the upgrade plan no longer changes it;
  onboarding writes types there; `AGENTS.md` no longer lists types; the ingest plan shows
  folder and type; `/b:compile` asks before writing, so an unattended compile writes
  no article and no log row (D9)), each with what an existing base does: run
  `/b:upgrade` and accept the declaration, then `/b:lint` to see the outliers.
- **Rollback:** revert the commits. A format-2 `schema.yml` read by the `0.5.1` lint
  still gives its types and required fields (the extra keys are ignored), so a rollback
  breaks no commit.
