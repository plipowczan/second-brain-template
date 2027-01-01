## ADDED Requirements

### Requirement: A move leaves every link at its note

After `refactor.py move`, which puts a note into another folder under the same name, every link that
led to that note, or to a note in the indexes, SHALL lead to the same note. A link to the moved
note SHALL name its folder when another note in the indexes has the name. A link to another note
SHALL be changed only when it would lead elsewhere, and SHALL then name the folder of its note.

#### Scenario: The links to the moved note
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist, a note has the links `[[New]]`, `[[AI/New]]` and `[[DEV/New]]`, and `AI/New` is moved to `ZED`
- **THEN** the links are `[[ZED/New]]`, `[[ZED/New]]` and `[[DEV/New]]`, and `same_name` is `["DEV/New"]`

#### Scenario: The links to the other note
- **WHEN** `content/DEV/New.md` and `content/ZED/New.md` exist, a note has the link `[[New]]`, and `ZED/New` is moved to `AI`
- **THEN** the link is `[[DEV/New]]`

#### Scenario: The only note with the name
- **WHEN** `content/AI/New.md` is the only note with that name, a note has the links `[[New]]` and `[[AI/New]]`, and it is moved to `ZED`
- **THEN** the links are `[[New]]` and `[[ZED/New]]`, and there is no `same_name`

#### Scenario: A retired note comes back
- **WHEN** `content/_graveyard/Old.md` and `content/DEV/Old.md` exist, a note has the link `[[Old]]`, and `_graveyard/Old` is moved to `AI`
- **THEN** the link is `[[DEV/Old]]`

### Requirement: A move works as a rename does

`refactor.py move` SHALL take the old note as `rename` does, and SHALL do all of it or nothing, as
`rename` does. The result SHALL hold both paths under `moved`, the changed notes under `changed`
and, when there are any, the other notes with the name under `same_name`.

#### Scenario: The name of two notes
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist and `New` is moved to `ZED`
- **THEN** the script exits with code 2, prints `AI/New or DEV/New`, and no file is changed

#### Scenario: A write that fails
- **WHEN** the system refuses to write a note whose link has to change
- **THEN** `move` exits with code 2, the moved file is back in its folder, and every note is byte for byte as before

### Requirement: A note is moved only into a folder for notes

`refactor.py move` SHALL take for the folder its path below `content/`, letter for letter on every
system, or `.` for `content/` itself. It SHALL refuse a folder that does not exist, one the indexes
leave out, such as `_graveyard/`, and one that has a note with the name. It SHALL then change
nothing, make no folder, and exit with code 2. For the first two it SHALL print the folders it
takes.

#### Scenario: A folder that does not exist
- **WHEN** `content/ZED/` exists and a note is moved to `Nope`, `zed`, `ZED/`, `./ZED` or `content/ZED`
- **THEN** the script exits with code 2 on every system, prints the folders, and no file is changed

#### Scenario: The folder of retired notes
- **WHEN** a note is moved to `_graveyard`
- **THEN** the script exits with code 2 and no file is changed

#### Scenario: A folder with a note of that name
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist and `AI/New` is moved to `DEV`
- **THEN** the script exits with code 2 and both files are as before

### Requirement: A folder in a link is the folder of the note

When `refactor.py rename` or `refactor.py move` changes a link that had a folder, the link SHALL
name the folder the note is in afterwards. They SHALL NOT write a link with a folder that holds `#`,
`|` or `]`, or has a blank at an end of the path. They SHALL then write the name alone when it leads
to the note, and otherwise change nothing, exit with code 2, and print the path of the note.

#### Scenario: A folder the note is not in
- **WHEN** `content/DEV/Old.md` is the only note with that name, a note has the link `[[Gone/Old]]`, and `Old` is renamed to `New`
- **THEN** the link is `[[DEV/New]]`

#### Scenario: A folder with a hash, and one note with the name
- **WHEN** `content/AI/New.md` is the only note with that name, a note has the link `[[AI/New]]`, and it is moved to `C#`
- **THEN** the link is `[[New]]`

#### Scenario: A link to another note with a caret in its name
- **WHEN** `content/DEV/A^b.md` exists, a note has the link `[[A^b]]`, and another note is renamed or moved
- **THEN** the script changes that note, and the link stays

#### Scenario: A folder with a hash, and two notes with the name
- **WHEN** `content/C#/Old.md` and `content/AI/New.md` exist, a note has the link `[[Old]]`, and `Old` is renamed to `New`
- **THEN** the script exits with code 2, prints `no link can lead to "C#/New"`, and no file is changed

### Requirement: The links to a note can be listed

`refactor.py links` SHALL print, under `links`, every note with a link that leads to the given note
and those links as they are written, in a frontmatter too. It SHALL find the links `relink` would
change, SHALL leave out those of the given note itself, and SHALL change nothing. It SHALL take the
note as `rename` takes the old one, and SHALL exit with code 2 when a note cannot be read.

#### Scenario: A link in a frontmatter
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist, and the only link of a note is `related: "[[AI/Old]]"` in its frontmatter
- **THEN** `links` lists that note for `AI/Old`, and not for `DEV/Old`

#### Scenario: A note that is not UTF-8
- **WHEN** a note is saved in cp1250
- **THEN** `links` exits with code 2 and names the note with the line

#### Scenario: No link
- **WHEN** no other note has a link that leads to the note
- **THEN** it prints `{"links": {}}` and exits with code 0

### Requirement: A note is retired after its links are changed

`/b:curate` SHALL change the links that lead to a note before it moves the file to `_graveyard/`:
with `refactor.py relink` and the path of the note when another note takes its place, and into
their text when none does. It SHALL move the file only when `refactor.py links` lists no link to it.
It SHALL bring a note back with `refactor.py move`.

#### Scenario: One of two notes with a name
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist, a note has the links `[[AI/Old]]` and `[[DEV/Old]]`, and `/b:curate` retires `AI/Old` in favour of `New`
- **THEN** the links are `[[New]]` and `[[DEV/Old]]`, and the file is in `_graveyard/`

#### Scenario: An older retired note with the name
- **WHEN** `content/AI/Old.md` and `content/_graveyard/Old.md` exist, a note has the links `[[Old]]` and `[[AI/Old]]`, and `/b:curate` retires `AI/Old` in favour of `New`
- **THEN** both links are `[[New]]` before the file moves

#### Scenario: No note takes its place
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist, a note has the links `[[AI/Old|it]]` and `[[DEV/Old]]`, and `/b:curate` retires `AI/Old`
- **THEN** the first link is the text `it`, and the second one stays

#### Scenario: A link in a frontmatter is left
- **WHEN** the links in the bodies are text by now, and a note has `related: "[[AI/Old]]"` in its frontmatter
- **THEN** the file stays in its folder until that link is text too

#### Scenario: A note that cannot be read
- **WHEN** a note of the base is not UTF-8, so `relink` and `links` refuse
- **THEN** the file stays in its folder, and the owner gets the message
