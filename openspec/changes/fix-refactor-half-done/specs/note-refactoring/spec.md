## ADDED Requirements

### Requirement: Every note is read before the first write

`refactor.py rename` and `refactor.py relink` SHALL read every note in their scope and compute
every change before they write or rename a file. When a note cannot be read, they SHALL change
nothing, exit with code 2, and name every such note, for a note that is not UTF-8 with the line
of the first byte that is not. They SHALL NOT guess the encoding.

#### Scenario: Rename with a note in UTF-16
- **WHEN** `content/AI/Aaa.md` links to `Old`, `content/AI/Notes.md` is saved in UTF-16, and `Old` is renamed to `New`
- **THEN** the script exits with code 2, prints `NOT READ content/AI/Notes.md: not UTF-8 (line 1)`, and every file is byte for byte as before

#### Scenario: Relink with two such notes
- **WHEN** one note is saved in cp1250 with its first letter outside ASCII on line 3, another has a damaged byte on line 4, and `relink` runs
- **THEN** both are named with their lines and no file is changed

#### Scenario: The renamed note itself
- **WHEN** the note to rename is not UTF-8
- **THEN** it is named and no file is changed

#### Scenario: A file outside the scope
- **WHEN** a file in `content/_raw/` is not UTF-8
- **THEN** the rename succeeds

### Requirement: A change that fails is undone

When the system refuses the new name or a write, or the run is interrupted from the keyboard,
`refactor.py` SHALL give every note it wrote its former bytes and the renamed file its former
name. For a refusal of the system it SHALL exit with code 2 and a message that names the file
and the reason. A file it cannot put back SHALL be named, and the message SHALL NOT say that
nothing was changed.

#### Scenario: A name the system does not allow
- **WHEN** a note is renamed to a name with `?` on Windows
- **THEN** the script exits with code 2 and no note has been written

#### Scenario: A read-only note
- **WHEN** two notes link to `Old`, the second one is read-only, and `Old` is renamed
- **THEN** the message names the second note, both notes link to `Old`, and the file is `Old.md`

#### Scenario: A full disk
- **WHEN** the write of a note ends early
- **THEN** that note and the ones written before it have their former bytes

### Requirement: Only links and the title change

`refactor.py` SHALL change nothing in a note but the targets of its links and, in the renamed
note, its `title`. Line ends of every kind and a byte-order mark SHALL stay as they are, on
every system.

#### Scenario: Notes with different line ends
- **WHEN** one linking note has LF, one CRLF and one both
- **THEN** after the rename each has the line ends it had
