# note-types Specification

## Purpose
Gives every note type one declared place in the base's own `schema.yml`: its required
fields, the templates a new note starts from and the folders inside a topic where its
notes live, read by every skill through one script and offered to a base that has none.

## Requirements

### Requirement: Note types are declared in schema.yml

A base SHALL declare its note types in `schema.yml` at its root, marked `format: 2`. Per
type the declaration SHALL be able to give its required frontmatter fields (`required`),
the templates in `content/templates/` a new note starts from, each with its folder inside
a topic (`templates`, file name to folder, the first being the default), and further
folders where its notes may live (`folders`).

#### Scenario: A built-in type with two templates
- **WHEN** a contributor reads the template's `schema.yml`
- **THEN** `knowledge-note` names `knowledge_note_info.md` with the folder `KNOWLEDGE/INFO` and `knowledge_note_how_to.md` with the folder `KNOWLEDGE/HOWTO`

### Requirement: The owner's types live in the same file

The owner's own types SHALL be declared in the same `schema.yml`, each with or without a
template and with or without folders. The template SHALL ship a declaration of its
built-in types with their templates and folders, which the owner may change.

#### Scenario: A type of the owner's own
- **WHEN** the owner declares `recipe-note` with `required: [title, date, type]` and `folders: [RECIPES]` and no template
- **THEN** `note_types.py show` lists `recipe-note` with those fields, no template and `RECIPES` as its accepted folder

### Requirement: One script answers for the declaration

`brain-lint/scripts/note_types.py show` SHALL print, as JSON, the source of its answer,
every type with its required fields, its templates and their folders, its further
folders, the folders it accepts and the folder a new note of it goes to, and the
problems it found in the declaration.

#### Scenario: A declared template that does not exist
- **WHEN** the declaration names `recipe.md` and `content/templates/recipe.md` does not exist
- **THEN** `note_types.py show` lists the missing file under `problems`

### Requirement: No skill keeps its own list of types

`lint_scan.py` SHALL take types and required fields from `note_types.py`. brain-ingest,
brain-compile, brain-import and brain-onboard SHALL take templates and folders from the
output of `note_types.py show`. No skill SHALL keep a list of types, templates or
subfolders of its own. A reader whose template is missing SHALL write without it and
say so.

#### Scenario: Ingest creates a tool note
- **WHEN** ingest creates a `tool` note in a base whose declaration maps `tool.md` to `TOOLS`
- **THEN** the note starts from `content/templates/tool.md` and is written to `content/<TOPIC>/TOOLS/`

### Requirement: A type's accepted folders

The folders a type accepts SHALL be the folders of its templates plus its `folders`. A
type that accepts no folder SHALL be accepted anywhere. A new note SHALL go to its
template's folder, else to the first of `folders`, else to the topic folder.

#### Scenario: A type without folders
- **WHEN** `compiled-note` declares no template folder and no `folders`
- **THEN** a compiled note is accepted in any folder of any topic

#### Scenario: A type of the owner's own without a template
- **WHEN** `recipe-note` has no template and `folders: [RECIPES]`
- **THEN** a new recipe note goes to `content/<TOPIC>/RECIPES/`

### Requirement: A note's folder is matched against them

A note's folder SHALL be its path below `content/<TOPIC>/`, written `.` when the note
sits in the topic folder itself. It SHALL be inside an accepted folder when it equals it
or lies below it, compared segment by segment and case-insensitively; `.` SHALL match only
the topic folder itself. A note directly under `content/` SHALL never be checked.

#### Scenario: A note below an accepted folder
- **WHEN** `tool` accepts `TOOLS` and a tool note lies in `content/AI/TOOLS/cli/`
- **THEN** the note is inside an accepted folder

#### Scenario: The topic folder itself
- **WHEN** `knowledge-note` accepts only `.` and a knowledge note lies in `content/AI/KNOWLEDGE/`
- **THEN** the note is outside its accepted folders

### Requirement: Without a declaration, types come from the 0.5.1 sources

When `schema.yml` has no `format: 2`, the types SHALL be its keys with their required
fields plus `NOTE_TYPES` of `.kb-onboard.json`, without templates or folders. Without
`schema.yml`, or without PyYAML, they SHALL be the built-in list plus `NOTE_TYPES`, with
no required fields. `show` SHALL name which source it used, and with a format-2
declaration it SHALL NOT read `NOTE_TYPES`.

#### Scenario: Base upgraded from 0.5.1 that declined the declaration
- **WHEN** a base has the `0.5.1` `schema.yml` and `NOTE_TYPES` lists `recipe-note`
- **THEN** lint accepts the same types and enforces the same fields as in `0.5.1`, reports no `outside_type_folder` finding, and `show` names the old-format source

### Requirement: A broken declaration stops the lint

A `schema.yml` that is not valid YAML SHALL make `note_types.py` and `lint_scan.py` exit
with an error that names the file and the line.

#### Scenario: Unclosed bracket
- **WHEN** the owner leaves an unclosed bracket in `schema.yml` and commits with the pre-commit hook enabled
- **THEN** the lint exits with an error naming `schema.yml` and the line, and the hook blocks the commit as it does today

### Requirement: An upgraded base is offered a declaration

Once per run, after the commit of its last cycle (an upgrade, or an adoption that no
upgrade follows), when the base then has `note_types.py` and `schema.yml` is missing or
has no `format: 2`, brain-upgrade SHALL show the declaration `note_types.py init` builds
and the number of notes lint would then warn about. On the owner's yes it SHALL write it
and, in a git base, commit `schema.yml` alone; without git it SHALL first copy the
previous file into `.kb-upgrade-backup/`.

#### Scenario: Adoption onto the newest release
- **WHEN** a base without a stamp is adopted onto the newest release, so no upgrade cycle follows
- **THEN** the offer comes after the adoption commit

#### Scenario: Upgrade from 0.5.1
- **WHEN** a `0.5.1` base is upgraded to this release by its own `0.5.1` skill, which has no offer
- **THEN** the changelog entry of the declaration asks for `note_types.py init` after the upgrade commit, and for `--write` and a commit of `schema.yml` alone on the owner's yes

#### Scenario: Owner declines
- **WHEN** the owner answers no to the offer
- **THEN** `schema.yml` is unchanged, no commit is made, and lint runs on the fallback

#### Scenario: Owner accepts in a git base
- **WHEN** the owner answers yes
- **THEN** one new commit holds `schema.yml` and nothing else

### Requirement: The offered declaration describes the base as it is

The built declaration SHALL declare every type the base accepted and none it rejected,
SHALL carry the previous required fields (none when there was no `schema.yml`), SHALL
name every template whose frontmatter type is declared, and SHALL declare a folder for a
type that has at least two notes there, unless another type has more there (the topic
folder exempt). Every note the hook passed before SHALL pass after.

#### Scenario: Base with its notes in the topic folders
- **WHEN** every note of an upgraded base sits directly in a topic folder and the owner accepts the declaration
- **THEN** the next lint reports no `outside_type_folder` finding

#### Scenario: One note in an odd folder
- **WHEN** a base has 40 tool notes in `TOOLS/` folders and one in a `KNOWLEDGE/INFO/` folder where knowledge notes are the majority
- **THEN** the declaration accepts `TOOLS` for `tool`, and lint warns about the one note

#### Scenario: Owner who deleted schema.yml
- **WHEN** a base without `schema.yml` accepts the declaration
- **THEN** no type gets required fields, and no commit the hook passed before is blocked after

#### Scenario: Nothing to declare
- **WHEN** a base has no types in `schema.yml`, no `NOTE_TYPES` and no note of a built-in type
- **THEN** `init` writes nothing and says there is no type to declare, and lint keeps the built-in list

### Requirement: Import proposes folders from the declaration

In its folder-mapping prompt, brain-import SHALL propose for an incoming note the closest
topic of this base and the folder its type accepts here. An incoming note whose folder
exists here but lies outside the folders its type accepts SHALL be a row of the same
prompt. The run SHALL still ask at most two questions.

#### Scenario: Incoming tool note in a notes folder
- **WHEN** a bundle holds a `tool` note at `AI/NOTES/` and this base declares `TOOLS` for `tool`
- **THEN** the folder-mapping prompt proposes `AI/TOOLS/` for it
