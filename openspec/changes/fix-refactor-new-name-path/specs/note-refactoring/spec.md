## ADDED Requirements

### Requirement: The new name is a name, not a path

`refactor.py rename` SHALL refuse a new name that holds `/`, `\` or `:`. It SHALL do so on every
system, whichever of these the system reads as part of a path. It SHALL then change nothing, exit
with code 2, and print the new name and each such character it holds.

#### Scenario: A letter and a colon
- **WHEN** `content/AI/Old.md` is renamed to `C: notes`
- **THEN** the script exits with code 2 and prints `the new name "C: notes" holds :`, every note is byte for byte as before, and no file is made outside `content/`

#### Scenario: A colon where the system allows it
- **WHEN** a note is renamed to `Book: part` on Linux
- **THEN** the script exits with code 2 and no file is changed

#### Scenario: A folder that exists
- **WHEN** `content/AI/Sub/` exists and `content/AI/Old.md` is renamed to `Sub/New` or to `Sub\New`
- **THEN** the script exits with code 2 and `Old.md` stays in `content/AI/`

### Requirement: Relink points links to one note

`refactor.py relink` SHALL refuse a new name that more than one note has, and one with `/` or `\`
that is not, letter for letter, the path of a note: below `content/`, without `.md`, with `./`
before a note in `content/` itself. It SHALL then change nothing, exit with code 2, and print the
new name and the path of every note with that name. Notes in `_graveyard/` SHALL NOT count. It
SHALL take every other name, also one with `:`.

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
- **WHEN** a note has the links `[[New]]`, `[[AI/New]]` and `[[DEV/New]]`, and `relink` goes from `New` to `DEV/New`
- **THEN** each of them is `[[DEV/New]]`

#### Scenario: One note, in another folder than the old one
- **WHEN** `content/DEV/New.md` is the only note with that name, a note has the link `[[AI/Old]]`, and `relink` gets the new name `New`
- **THEN** the link is `[[New]]`
