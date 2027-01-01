## ADDED Requirements

### Requirement: A link to a file that is no note stays

`refactor.py` SHALL NOT change a link whose path starts with a folder directly below `content/`
whose files are no notes: `templates/`, `_raw/`, `_outputs/`, `_indexes/`, `ATTACHMENTS/` or a hidden
one. This SHALL hold whether or not the file exists, whether or not a note has its name, and also
with `./` or `../` in front.

#### Scenario: The new name of a note
- **WHEN** `content/DEV/tool.md` and `content/templates/tool.md` exist, a note has the line `Template: [[templates/tool]]`, and `AI/Old` is renamed to `tool`
- **THEN** the line stays

#### Scenario: The old name of a note
- **WHEN** a note has the links `[[tool]]`, `[[templates/tool]]` and `[[_raw/articles/tool|it]]`, and the note `tool` is renamed to `New`, or `relink` goes from `tool` to `New`
- **THEN** the first link is `[[New]]`, and the other two stay

#### Scenario: A note that is gone
- **WHEN** no note has the name `tool`, and `relink` goes from `tool` to `New`
- **THEN** `[[tool]]` is changed and `[[templates/tool]]` is not

### Requirement: Relink does not pass over the links of a retired note

When the old note of `refactor.py relink` is one the indexes leave out, such as one in
`_graveyard/`, it SHALL change the links with its path, and those with its name that are not the
path of another note. When these lead to another note in the indexes that is not the new one, it
SHALL change nothing, exit with code 2, and print these links and that note. It SHALL say to undo
the move of the file, and not with `refactor.py move`.

#### Scenario: Another note has the name
- **WHEN** `content/_graveyard/AI/Old.md` and `content/DEV/Old.md` exist, a note has the links `[[AI/Old]]` and `[[DEV/Old]]`, and `relink` goes from `_graveyard/AI/Old` to `New`
- **THEN** the script exits with code 2, prints `DEV/Old: [[AI/Old]]`, and no file is changed

#### Scenario: The links say which note they mean
- **WHEN** the same notes exist, a note has the links `[[DEV/Old]]` and `[[_graveyard/AI/Old]]`, and `relink` goes from `_graveyard/AI/Old` to `New`
- **THEN** the links are `[[DEV/Old]]` and `[[New]]`

#### Scenario: A merge into the note the links lead to
- **WHEN** the same notes exist, a note has the link `[[AI/Old]]`, and `relink` goes from `_graveyard/AI/Old` to `DEV/Old`
- **THEN** the link is `[[DEV/Old]]`

#### Scenario: An older retired note has the name
- **WHEN** `content/_graveyard/Old.md` and `content/_graveyard/TOOLS/Old.md` are the only notes with that name, a note has the links `[[Old]]` and `[[TOOLS/Old]]`, and `relink` goes from `_graveyard/TOOLS/Old` to `New`
- **THEN** both links are `[[New]]`

## MODIFIED Requirements

### Requirement: The old name means one note

`refactor.py rename` and `refactor.py relink` SHALL take for the old note its name, or its path
below `content/`, without `.md`, with `./` before a note in `content/` itself. They SHALL refuse a
name that several notes have, retired ones included, and a path that is not, letter for letter,
that of a note. They SHALL then change nothing and print the paths of the notes with that name.
`relink` SHALL take a name that only retired notes have.

#### Scenario: The name of two notes
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist and either command gets the old name `Old`
- **THEN** it exits with code 2, prints `AI/Old or DEV/Old`, and no file is changed

#### Scenario: A path that leads to no note
- **WHEN** either command gets the old name `Gone/Old`, `ai/Old`, `./Old` or `AI\Old`, and only `content/AI/Old.md` exists
- **THEN** it exits with code 2 on every system, and no file is changed

#### Scenario: The name of two retired notes
- **WHEN** `content/_graveyard/Old.md` and `content/_graveyard/TOOLS/Old.md` are the only notes with that name, and `relink` goes from `Old` to `New`
- **THEN** `[[Old]]` and `[[TOOLS/Old]]` are changed

### Requirement: Relink changes the links to one note

`refactor.py relink` SHALL change the links that lead to the old note, and no others. When no note
in the indexes has the old name, it SHALL change the links with that name.

#### Scenario: One of two notes is merged
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist, a note has the links `[[Old]]`, `[[AI/Old]]` and `[[DEV/Old]]`, and `relink` goes from `AI/Old` to `New`
- **THEN** the links are `[[New]]`, `[[New]]` and `[[DEV/Old]]`

#### Scenario: The only note, by its path
- **WHEN** `content/AI/Old.md` is the only note with that name, and `relink` gets the old name `AI/Old`
- **THEN** `[[Old]]` and `[[AI/Old]]` are changed

#### Scenario: A note that is gone
- **WHEN** no note has the name `Old`, and `relink` gets the old name `Old`
- **THEN** `[[Old]]` and `[[AI/Old]]` are changed
