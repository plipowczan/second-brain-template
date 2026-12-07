# Proposal

## Why

Where a new note goes, and what it starts from, is decided by a contract with holes in it:

- `/b:ingest` takes a note's template "per CLAUDE.md «Templates» table" (Phase 2 step 4
  and "See also") and its folder "per CLAUDE.md rules". `AGENTS.template.md` has no such
  table, and neither does an `AGENTS.md` rendered from it. A base made from the template
  guesses.
- Note types live in two places: `schema.yml` (types and their required fields; owned by
  the template) and `NOTE_TYPES` in `.kb-onboard.json` (the types chosen at onboarding,
  the owner's own included). Onboarding knows which template belongs to which type (it
  prunes `content/templates/`) but writes that down nowhere.
- The subfolders inside a topic are one sentence in `AGENTS.template.md`, and ingest
  lists one more of its own. Topics differ in every base, so a subfolder only means
  something relative to its topic.
- `/b:compile` puts its article "in the appropriate topic folder" without showing where.
- Nothing checks a note's type against its folder, and nobody counts how often the owner
  corrects the ingest plan, so the quality of placement cannot be measured.

In the maintainer's base, which grew before the template and keeps a hand-made table, the
contract holds anyway: about 98 % of some 500 notes sit in the subfolder their type
suggests, and in half a year of ingests no note had to be moved for being in the wrong
place. One kind of note carries two different types. Bases made from the template are too
small to measure (3 and 6 notes, all in the topic folder itself), and they do not have
what the maintainer's base has. (PL-997, maintainer's decision of 2026-12-07: one declared
place, a soft gate.)

## What Changes

- **One declared place per note type.** `schema.yml` grows from "required fields per
  type" into the declaration: for each type, its required fields, the templates a new note
  starts from, and the folders inside a topic where its notes live. The owner's own types
  go into the same file. Ingest, compile, import, lint and onboarding read it through one
  script (`note_types.py show`); no skill keeps its own list.
- **`schema.yml` becomes the base's own file.** It moves from the owned to the seeded
  class: a fresh clone gets the template's declaration, onboarding edits it, and the
  upgrade plan never writes it again. An upgrade keeps an existing `schema.yml` as it is,
  edited, pristine or deleted. The one write left is the declaration of the next point,
  on the owner's yes.
- **An existing base gets a declaration built from its own notes.** After the last commit
  of the run (the upgrade, or an adoption no upgrade follows), `/b:upgrade` offers to
  write the declaration: the types the base uses and accepts today, their required fields
  as the base has them, their templates, and the folders where their notes already live.
  One commit of its own, on the owner's yes.
- **A named fallback.** A base without a declaration (no `schema.yml`, or one in the old
  shape) keeps the types and required fields of `0.5.1`, and nobody warns about folders.
- **The dead reference goes.** Ingest and `AGENTS.template.md` point to the declaration;
  the `«Templates» table` reference, the hard-coded subfolder lists and the
  `{{NOTE_TYPES}}` placeholder go.
- **A soft gate in lint.** A new warning class, `outside_type_folder`: a note whose type
  declares folders and that lies outside all of them. It never blocks a commit; the
  pre-commit hook is unchanged. The report groups these warnings by type and folder, so
  one folder of the owner's own is one line and one edit. An unknown type names the
  closest declared type.
- **The ingest plan says where each new note goes** (folder and type), so the owner can
  correct it there.
- **`/b:compile` shows its target before writing** (title, type, folder, the notes it
  draws on) and waits for the owner, as the ingest plan does.
- **The ingest log row counts plan corrections:** `corrected=N`, the number of notes whose
  folder, type or existence the owner's reply changed.

**What an upgraded base sees before it has a declaration.** Lint accepts the same types,
enforces the same fields and blocks the same commits as in `0.5.1`. These change at once:

- `/b:compile` shows its target and waits for a reply. A run nobody can answer (a
  scripted `claude -p "/b:compile …"`) now stops before it writes the article or a log
  row.
- The ingest plan names folder and type and says that the base has no declaration.
- An untouched `AGENTS.md`, re-rendered by the upgrade, points to `schema.yml` and
  `note_types.py show` instead of listing types and subfolders.
- The lint report says that placement is not checked and how to declare it.

Folders and the `outside_type_folder` warning start only once the owner accepts a
declaration. No entry is marked **BREAKING**: no file the owner keeps changes and no
commit is blocked that passed before. The unattended compile is the exception the
maintainer may want marked (D9).

## Capabilities

### New Capabilities

- `note-types`: the declaration in `schema.yml` (shape, fallback, who reads it, who
  writes it, how an existing base gets one).
- `compile-plan`: `/b:compile` presents its target and waits before writing.

### Modified Capabilities

- `onboarding-note-types`: onboarding writes the chosen types, their templates and folders
  into the declaration; `NOTE_TYPES` is read only by the fallback.
- `lint-report`: the `outside_type_folder` warning and the closest-type hint for an
  unknown type.
- `ingest-plan`: the plan names the folder and type of each note it creates.
- `operation-log`: the ingest row carries `corrected=N`.
- `template-manifest`: `schema.yml` joins the seeded class.
- `template-upgrade`: a file that moves from the owned to the seeded class stays in the
  base, untouched.
- `instance-stamp`: one scenario no longer uses `schema.yml` as its example of an owned
  file.

## Impact

- **Skills and scripts (owned, reach instances through `/b:upgrade`):** a new
  `brain-lint/scripts/note_types.py` with tests; `lint_scan.py` reads types through it;
  `brain-lint`, `brain-ingest`, `brain-compile`, `brain-import`, `brain-onboard` and
  `brain-upgrade` (`SKILL.md`); the upgrade planner (`brain-upgrade/scripts/planner.py`)
  for the owned-to-seeded rule. Skills whose behaviour changes adopt the description
  pattern from `CONTRIBUTING.md`.
- **Template files:** `schema.yml` (new shape, seeded), `.kb-manifest.json`,
  `AGENTS.template.md`, `CONTRIBUTING.md` (class table), `CHANGELOG.md`, the Codex stubs
  in `.agents/skills/`. The two starter notes in `content/REFERENCE/` move into the
  folder their type declares.
- **Not changed:** `.githooks/pre-commit`, `oplog.py`, the note templates, the indexes.
- **Parallel change `add-gap-research` (PL-996):** it changes `brain-ingest` and the
  `operation-log` and `ingest-plan` specs. This change adds requirements there and
  modifies none of the requirements that one modifies. The `brain-ingest` part of the
  implementation waits until PL-996 is merged.
- **Dependencies:** none new (PyYAML, as today).
- **Instances:** nothing until their owner upgrades; then the changes listed under "What
  an upgraded base sees before it has a declaration", and placement checks only after
  the owner accepts the declaration.
