## ADDED Requirements

### Requirement: Links are read as the indexes read them

`refactor.py` SHALL take a link to lead to the note `graph.md` shows for it: the note whose path
below `content/` is the target, else the first note, by path in lower case, whose name is the last
part of the target. A target SHALL end at `|`, `\|` or `#`, and blanks around it SHALL NOT count.
Notes the indexes leave out SHALL come last. A link whose target is the path of such a note SHALL
lead to that note. When a target is changed, the blanks, the heading, the `\` and the alias SHALL
stay.

#### Scenario: A link in a table
- **WHEN** a note has `[[Old\|it]]`, `[[Old#h\|it]]` and `[[Old \| it]]`, and `Old` is renamed to `New`
- **THEN** the links are `[[New\|it]]`, `[[New#h\|it]]` and `[[New \| it]]`

#### Scenario: A retired note named by its path
- **WHEN** `content/AI/Old.md` and `content/_graveyard/Old.md` exist, and the first one is renamed
- **THEN** `[[Old]]` is changed and `[[_graveyard/Old]]` is not

### Requirement: A rename leaves every link at its note

After `refactor.py rename` every link that led to the renamed note, or to a note in the indexes,
SHALL lead to the same note. A link to the renamed note SHALL name its folder when another note in
the indexes has the new name. A link to another note SHALL be changed only when it would lead
elsewhere, and SHALL then name the folder of its note. The result SHALL list the notes that have the
new name too, under `same_name`, and SHALL NOT have that key when there is none.

#### Scenario: The new name is taken, and the other note comes first
- **WHEN** `content/DEV/Old.md` and `content/AI/New.md` exist, and `Old` is renamed to `New`
- **THEN** `[[Old]]` becomes `[[DEV/New]]`, `[[New]]` stays, and `same_name` is `["AI/New"]`

#### Scenario: The new name is taken, and the renamed note comes first
- **WHEN** `content/AI/Old.md` and `content/DEV/New.md` exist, and `Old` is renamed to `New`
- **THEN** `[[Old]]` becomes `[[AI/New]]` and `[[New]]` becomes `[[DEV/New]]`

#### Scenario: One of two notes with the old name
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist, and `DEV/Old` is renamed to `New`
- **THEN** `[[DEV/Old]]` becomes `[[DEV/New]]`, and `[[Old]]` and `[[AI/Old]]` stay

#### Scenario: The name of a retired note
- **WHEN** only `content/_graveyard/Old.md` has the name `Old`, a note has the link `[[Old]]`, and `Fresh` is renamed to `Old`
- **THEN** that link stays `[[Old]]`

#### Scenario: A name no other note has
- **WHEN** only a note in `_graveyard/` has the new name, or none
- **THEN** `[[Old]]` becomes `[[New]]`, `[[DEV/Old]]` becomes `[[DEV/New]]`, and there is no `same_name`

### Requirement: The old name means one note

`refactor.py rename` and `refactor.py relink` SHALL take for the old note its name, or its path
below `content/`, without `.md`, with `./` before a note in `content/` itself. They SHALL refuse a
name that several notes have, retired ones included, and a path that is not, letter for letter,
that of a note. They SHALL then change nothing and print the paths of the notes with that name.

#### Scenario: The name of two notes
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist and either command gets the old name `Old`
- **THEN** it exits with code 2, prints `AI/Old or DEV/Old`, and no file is changed

#### Scenario: A path that leads to no note
- **WHEN** either command gets the old name `Gone/Old`, `ai/Old`, `./Old` or `AI\Old`, and only `content/AI/Old.md` exists
- **THEN** it exits with code 2 on every system, and no file is changed

### Requirement: Relink changes the links to one note

`refactor.py relink` SHALL change the links that lead to the old note, and no others. When no note
has the old name, it SHALL change the links with that name.

#### Scenario: One of two notes is merged
- **WHEN** the same notes exist, a note has the links `[[Old]]`, `[[AI/Old]]` and `[[DEV/Old]]`, and `relink` goes from `AI/Old` to `New`
- **THEN** the links are `[[New]]`, `[[New]]` and `[[DEV/Old]]`

#### Scenario: The only note, by its path
- **WHEN** `content/AI/Old.md` is the only note with that name, and `relink` gets the old name `AI/Old`
- **THEN** `[[Old]]` and `[[AI/Old]]` are changed

#### Scenario: A note that is gone
- **WHEN** no note has the name `Old`, and `relink` gets the old name `Old`
- **THEN** `[[Old]]` and `[[AI/Old]]` are changed

### Requirement: A link can hold the new name

`refactor.py rename` and `refactor.py relink` SHALL refuse a new name that holds `#`, `^`, `|`, `[`
or `]`, one that is empty, and one that starts or ends with a blank, whether or not a note has it.
They SHALL then change nothing, exit with code 2, and print the new name and each such sign.

#### Scenario: A hash
- **WHEN** a note is renamed to `C# notes`
- **THEN** the script exits with code 2, prints `the new name "C# notes" holds #`, and no file is changed

#### Scenario: A merge into a note with such a name
- **WHEN** `content/AI/C# notes.md` exists and `relink` gets the new name `C# notes` or `AI/C# notes`
- **THEN** the script exits with code 2 and says that this note has to be renamed first

#### Scenario: Renaming a note with such a name
- **WHEN** `content/AI/C# notes.md` is renamed to `C sharp notes`
- **THEN** the rename succeeds

#### Scenario: A blank at an end
- **WHEN** the new name is ` New`, `New ` or empty
- **THEN** the script exits with code 2 and no file is changed

## MODIFIED Requirements

### Requirement: Relink points links to one note

`refactor.py relink` SHALL refuse a new name that more than one note has, and one with `/` or `\`
that is not, letter for letter, the path of a note: below `content/`, without `.md`, with `./`
before a note in `content/` itself. It SHALL then change nothing, exit with code 2, and print the
new name and the path of every note with that name. Notes the indexes leave out, such as those in
`_graveyard/`, SHALL NOT count. It SHALL take every other name that a link can hold, also one with
`:`.

#### Scenario: The name of two notes
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist and `relink` gets the new name `New`
- **THEN** the script exits with code 2, prints `AI/New` and `DEV/New`, and no file is changed

#### Scenario: One of the two in no folder
- **WHEN** `content/New.md` and `content/AI/New.md` exist
- **THEN** `relink` refuses the new name `New`, and with `./New` it makes `[[New]]` from `[[AI/Old]]`

#### Scenario: A path that leads to no note
- **WHEN** `content/DEV/New.md` exists and `relink` gets the new name `DEV/Nope`, `dev/new`, `../DEV/New`, `./DEV/New`, `DEV/New.md` or `DEV\New`
- **THEN** the script exits with code 2 on every system, and no file is changed

#### Scenario: A retired note with the same name
- **WHEN** `content/AI/New.md` and `content/_graveyard/New.md` exist
- **THEN** `relink` takes the new name `New` and refuses `_graveyard/New`

#### Scenario: A note with a colon
- **WHEN** `relink` gets the new name `Book: part`
- **THEN** `[[Old]]` becomes `[[Book: part]]`

### Requirement: Relink replaces the whole target of a link

`refactor.py relink` SHALL put the new name or path in place of the whole target of a link, folder
included, and keep the heading and the alias.

#### Scenario: One of two notes, with its folder
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist, a note has the links `[[Old]]`, `[[AI/Old]]` and `[[Old#h|it]]`, and `relink` gets the new name `DEV/New`
- **THEN** the links are `[[DEV/New]]`, `[[DEV/New]]` and `[[DEV/New#h|it]]`, and `graph.md` shows a link to `DEV/New`

#### Scenario: One of the two merged into the other
- **WHEN** a note has the links `[[New]]`, `[[AI/New]]` and `[[DEV/New]]`, and `relink` goes from `AI/New` to `DEV/New`
- **THEN** each of them is `[[DEV/New]]`

#### Scenario: One note, in another folder than the old one
- **WHEN** `content/DEV/New.md` is the only note with that name, a note has the link `[[AI/Old]]`, and `relink` gets the new name `New`
- **THEN** the link is `[[New]]`
