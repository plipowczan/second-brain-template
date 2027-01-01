## ADDED Requirements

### Requirement: A link to a file that is no note stays

`refactor.py` SHALL NOT change a link whose path starts with a folder directly below `content/`
whose files are no notes: `templates/`, `_raw/`, `_outputs/`, `_indexes/`, `ATTACHMENTS/` or a hidden
one. This SHALL hold whether or not the file exists, whether or not a note has its name, and also
with `./` or `../` in front. The one exception is a link that names a note in a folder of that name
further down.

#### Scenario: The new name of a note
- **WHEN** `content/DEV/tool.md` and `content/templates/tool.md` exist, a note has the line `Template: [[templates/tool]]`, and `AI/Old` is renamed to `tool`
- **THEN** the line stays

#### Scenario: The old name of a note
- **WHEN** a note has the links `[[tool]]`, `[[templates/tool]]` and `[[_raw/articles/tool|it]]`, and the note `tool` is renamed to `New`, or `relink` goes from `tool` to `New`
- **THEN** the first link is `[[New]]`, and the other two stay

#### Scenario: A note that is gone
- **WHEN** no note has the name `tool`, and `relink` goes from `tool` to `New`
- **THEN** `[[tool]]` is changed and `[[templates/tool]]` is not

### Requirement: A link may name a note in a folder called templates

When a link whose path starts with the name of such a folder names a note further down, every
command of `refactor.py` SHALL treat it like any other link to that note, `links` included. With `./`
or `../` in front, the path SHALL start at the folder of the note the link is in. Without, the link
SHALL name the note whose path ends with it, unless a file below `content/` has that very path.

#### Scenario: The note with the link is moved
- **WHEN** `content/AI/templates/Invoice.md` exists, `AI/Sub/R` has the link `[[../templates/Invoice]]`, and `R` is moved to `DEV`
- **THEN** the link is `[[AI/templates/Invoice]]`

#### Scenario: A link that looks like a path outside the base
- **WHEN** a note has the link `[[templates/../../x]]`, or one with the address of another computer, and any command runs
- **THEN** the link stays, and the script does not look for a file with that path

#### Scenario: A part of the path, and a path from the folder of the note
- **WHEN** `content/AI/templates/Invoice.md` exists, `AI/Q` has the link `[[templates/Invoice]]`, `AI/Sub/R` has `[[../templates/Invoice]]`, and `Invoice` is renamed to `Bill`
- **THEN** both links are `[[AI/templates/Bill]]`

#### Scenario: A path that leads elsewhere
- **WHEN** the same note exists, `DEV/U` has the link `[[../templates/Invoice]]`, and `Invoice` is renamed to `Bill`
- **THEN** the link stays: it names a file in `content/templates/`

#### Scenario: A template with the same path
- **WHEN** `content/templates/Invoice.md` exists too, and `relink` goes from `AI/templates/Invoice` to `New`
- **THEN** `[[../templates/Invoice]]` in `AI/Sub/R` is changed, and `[[templates/Invoice]]` is not

#### Scenario: Two notes whose path ends with the link
- **WHEN** `content/ABC/templates/Invoice.md` and `content/AI/templates/Invoice.md` exist, `AI/Q` and `DEV/T` have the link `[[templates/Invoice]]`, and `relink` goes from `AI/templates/Invoice` to `New`
- **THEN** the link in `AI/Q`, next to that folder, is changed, and the one in `DEV/T`, which names the first of the two, is not

### Requirement: The path of a retired note means that note

For an old note in `_graveyard/`, `refactor.py relink` SHALL change the links with its path, with
`_graveyard/` in front or without, whatever note they lead to by now. It SHALL leave a link with
such a path of another note, in use or retired.

#### Scenario: The links say which note they mean
- **WHEN** the same notes exist, a note has the links `[[DEV/Old]]`, `[[AI/Old]]` and `[[_graveyard/AI/Old]]`, and `relink` goes from `_graveyard/AI/Old` to `New`
- **THEN** the links are `[[DEV/Old]]`, `[[New]]` and `[[New]]`

#### Scenario: Two retired notes, each merged into another one
- **WHEN** `content/_graveyard/AI/Old.md` and `content/_graveyard/DEV/Old.md` are the only notes with that name, a note has the links `[[AI/Old]]`, `[[DEV/Old]]` and `[[_graveyard/AI/Old]]`, and `relink` goes from `_graveyard/DEV/Old` to `New`
- **THEN** the second link is `[[New]]`, and the other two stay

### Requirement: Relink refuses a link that may mean a retired note or another one

For an old note in `_graveyard/`, `refactor.py relink` SHALL change a link that has its name but the
path of no note when no other note has the name, or when the link leads to the new note. Else it
SHALL change nothing, exit with code 2, and print these links and the other notes with the name. It
SHALL say to undo the move of the file, and not with `refactor.py move`.

#### Scenario: Another note has the name
- **WHEN** `content/_graveyard/AI/Old.md` and `content/DEV/Old.md` exist, a note has the links `[[Old]]` and `[[AI/Old]]`, and `relink` goes from `_graveyard/AI/Old` to `New`
- **THEN** the script exits with code 2, prints `DEV/Old: [[Old]]`, and no file is changed

#### Scenario: A merge into the note the links lead to
- **WHEN** the same notes exist, a note has the links `[[Old]]` and `[[AI/Old]]`, and `relink` goes from `_graveyard/AI/Old` to `DEV/Old`
- **THEN** both links are `[[DEV/Old]]`

#### Scenario: A link that may mean either of two retired notes
- **WHEN** `content/_graveyard/Old.md` and `content/_graveyard/TOOLS/Old.md` are the only notes with that name, a note has the links `[[Old]]` and `[[TOOLS/Old]]`, and `relink` goes from `_graveyard/TOOLS/Old` to `New`
- **THEN** the script exits with code 2, prints `_graveyard/Old: [[Old]]`, and no file is changed
