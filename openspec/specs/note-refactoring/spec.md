# note-refactoring Specification

## Purpose

Defines how `/b:refactor` (`refactor.py`) renames a note and repairs the links to it: the
whole change or none of it, without losing what another program saves meanwhile, and with
nothing else in the notes changed.

## Requirements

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

#### Scenario: A name that is no valid text
- **WHEN** the file name of such a note holds half a character, such as U+DCE9
- **THEN** the script exits with code 2 and prints the name with `\udce9` in place of it

#### Scenario: A file outside the scope
- **WHEN** a file in `content/_raw/` is not UTF-8
- **THEN** the rename succeeds

### Requirement: A change that fails is undone

When the system refuses the new name or a write, or the run is interrupted from the keyboard,
`refactor.py` SHALL give every note it wrote its former bytes and the renamed file its former
name. For a refusal of the system it SHALL exit with code 2 and a message that names the file
and the reason. A file it cannot put back SHALL be named by the path it has after the undo, and
the message SHALL NOT say that nothing was changed.

#### Scenario: A name the system does not allow
- **WHEN** a note is renamed to a name with `?` on Windows
- **THEN** the script exits with code 2 and no note has been written

#### Scenario: A read-only note
- **WHEN** two notes link to `Old`, the second one is read-only, and `Old` is renamed
- **THEN** the message names the second note, both notes link to `Old`, and the file is `Old.md`

#### Scenario: A full disk
- **WHEN** the write of a note ends early
- **THEN** that note and the ones written before it have their former bytes

#### Scenario: The renamed note cannot be put back
- **WHEN** the write of the renamed note ends early, and so does the one that would undo it
- **THEN** the message names `Old.md`, the file that is on the disk, and not `New.md`

### Requirement: What another program saves meanwhile is kept

`refactor.py` SHALL write a note only while it holds the bytes the script read, and SHALL put
one back only while it holds the bytes the script wrote, unless its own write of that note
failed. When a note differs before the write, the run SHALL be undone and end as after a refused
write. A rename, and its undo, SHALL NOT replace a file that exists.

#### Scenario: Saved between reading and writing
- **WHEN** an editor adds a paragraph to a linking note after the script read it and before it writes it
- **THEN** the script exits with code 2 and names the note, the note has the paragraph, and every other file is as before

#### Scenario: Saved between writing and undoing
- **WHEN** an editor saves a note the script has written, and a later write fails
- **THEN** the note keeps what the editor saved and is named as not put back

### Requirement: Only links and the title change

`refactor.py` SHALL change nothing in a note but the targets of its links and, in the renamed
note, its `title`. Line ends of every kind and a byte-order mark SHALL stay as they are, on
every system.

#### Scenario: Notes with different line ends
- **WHEN** one linking note has LF, one CRLF and one both
- **THEN** after the rename each has the line ends it had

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

### Requirement: Links are read as the indexes read them

`refactor.py` SHALL take a link to lead to the note `graph.md` shows for it: the one with its path, else
the first note, by path in lower case, with its last part as the name. A target SHALL end at `|`, `\|`
or `#`, and blanks around it SHALL NOT count. Notes the indexes leave out SHALL come last, but a link
with the path of one SHALL lead to it. When a target is changed, the blanks, the heading, the `\` and
the alias SHALL stay.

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

### Requirement: A move leaves every link at its note

After `refactor.py move`, which puts a note into another folder under the same name, every link that
led to that note, or to a note in the indexes, SHALL lead to the same note. A link to the moved
note SHALL name its folder when another note in the indexes has the name. A link to another note
SHALL be changed only when it would lead elsewhere, or when it is a relative link of the moved note,
and SHALL then name the folder of its note.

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

### Requirement: A link to a file that is no note stays

`refactor.py` SHALL NOT change a link whose path starts with a folder directly below `content/`
whose files are no notes: `templates/`, `_raw/`, `_outputs/`, `_indexes/`, `ATTACHMENTS/` or a hidden
one. This SHALL hold whether or not the file exists, whether or not a note has its name, and also
with `./` or `../` in front. There are two exceptions: a link that names a note in a folder of that
name further down, and a link of the moved note that would name another file from the new folder.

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
`_graveyard/` in front or without, whatever note they lead to by now. The path of a relative link SHALL
be the one it names from the folder of its note. It SHALL leave a link with
such a path of another note, in use or retired.

#### Scenario: The links say which note they mean
- **WHEN** the same notes exist, a note has the links `[[DEV/Old]]`, `[[AI/Old]]` and `[[_graveyard/AI/Old]]`, and `relink` goes from `_graveyard/AI/Old` to `New`
- **THEN** the links are `[[DEV/Old]]`, `[[New]]` and `[[New]]`

#### Scenario: Two retired notes, each merged into another one
- **WHEN** `content/_graveyard/AI/Old.md` and `content/_graveyard/DEV/Old.md` are the only notes with that name, a note has the links `[[AI/Old]]`, `[[DEV/Old]]` and `[[_graveyard/AI/Old]]`, and `relink` goes from `_graveyard/DEV/Old` to `New`
- **THEN** the second link is `[[New]]`, and the other two stay

#### Scenario: A relative link
- **WHEN** `content/_graveyard/DEV/Old.md` and `content/AI/Old.md` exist, `DEV/Q` has the link `[[./Old]]`, `AI/Q` has the links `[[../DEV/Old]]` and `[[./Old]]`, and `relink` goes from `_graveyard/DEV/Old` to `New`
- **THEN** the first two links are `[[New]]`, and the last one stays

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

### Requirement: Letter case does not keep a link from its note

A link that leads to no note when its letters count SHALL be read without regard to letter case, first
by its path and then by its name, in every command of `refactor.py`. A note whose name or path is
written like the link SHALL come first, except that a retired note SHALL come after one in use. A path
into a folder such as `_RAW/`, whose name is that of a folder of files in other letters, SHALL be read
only as it is written.

#### Scenario: Other letters
- **WHEN** `content/AI/Old.md` exists, a note has the links `[[old]]`, `[[OLD|x]]` and `[[ai/old]]`, and `Old` is renamed to `New`
- **THEN** the links are `[[New]]`, `[[New|x]]` and `[[AI/New]]`, and `links` listed all three before

#### Scenario: A note written like the link
- **WHEN** `content/AI/Old.md` and `content/DEV/old.md` exist, and `Old` is renamed to `New`
- **THEN** `[[old]]` stays and `[[Old]]` is changed

#### Scenario: Other letters, and two notes with the name
- **WHEN** `content/AI/Old.md` and `content/DEV/Old.md` exist, and `AI/Old` is renamed to `New`
- **THEN** `[[dev/old]]` stays and `[[ai/old]]` becomes `[[AI/New]]`

#### Scenario: Another note gets the name as a link writes it
- **WHEN** a note has the link `[[old]]`, which leads to `content/AI/Old.md`, and `DEV/X` is renamed to `old`
- **THEN** the link is `[[AI/Old]]`

#### Scenario: A retired note with the same letters as the link
- **WHEN** `content/AI/old.md` and `content/_graveyard/Old.md` exist, and `AI/old` is renamed to `New`
- **THEN** `[[Old]]` becomes `[[New]]`

#### Scenario: A merge of that retired note
- **WHEN** the same notes exist, and `relink` goes from `_graveyard/Old` to `X`
- **THEN** it refuses because of `[[Old]]`, as when both notes are named `Old`, and changes nothing

#### Scenario: A folder of files in other letters
- **WHEN** `content/AI/Old.md` exists, a note has the link `[[_RAW/articles/old]]`, and `Old` is renamed to `New`
- **THEN** the link stays

### Requirement: A moved note keeps what its relative links name

A link of the moved note that starts with `./` or `../` names a path from the folder of that note. When
that path is a file below `content/`, or the note the link leads to, and the link would name another
path from the new folder, `refactor.py move` SHALL give it the path below `content/`. When a link
cannot hold that path, it SHALL get the name alone. A note that is moved out of `_graveyard/` SHALL keep
each such link that names a note or a file from the new folder.

#### Scenario: A note, a source and a picture
- **WHEN** `AI/Main` has the links `[[./Other]]`, `[[../_raw/src#h]]` and `![[./near.png]]`, these files exist, and it is moved to `DEV/Sub`
- **THEN** the links are `[[AI/Other]]`, `[[_raw/src#h]]` and `![[AI/near.png]]`

#### Scenario: A folder next to the old one
- **WHEN** the same note is moved to `ZED`
- **THEN** `[[../_raw/src#h]]` stays, because it names the same file from there

#### Scenario: A path without a file
- **WHEN** the moved note has the link `[[../_raw/gone]]`, and there is no such file
- **THEN** the link stays

#### Scenario: A rename
- **WHEN** a note with such links is renamed
- **THEN** they stay

#### Scenario: Two notes with the name
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist, and `AI/Main`, with the links `[[./New]]` and `[[../DEV/New]]`, is moved to `DEV/Sub`
- **THEN** the links are `[[AI/New]]` and `[[DEV/New]]`

#### Scenario: A retired note comes back
- **WHEN** the same two notes exist, `DEV/Q` with the link `[[./New]]` was retired as `_graveyard/Q`, and it is moved to `DEV`
- **THEN** the link stays, and leads to `DEV/New` again; so does `[[./new]]`, in other letters

### Requirement: A relative link starts at the folder of its note

In every command of `refactor.py`, a link that starts with `./` or `../` SHALL lead to the note whose
path it names from the folder of the note it is in, also when another note has the same name. When no
note has that path, it SHALL be read by its name. A relative link of a note that was not moved SHALL
be changed only when it would lead to another note afterwards, or to none.

#### Scenario: The other note is renamed
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist, `AI/Q` has the links `[[../DEV/New]]` and `[[./New|it]]`, and `AI/New` is renamed to `Fresh`
- **THEN** the links are `[[../DEV/New]]` and `[[AI/Fresh|it]]`

#### Scenario: Its own note is renamed, merged or moved
- **WHEN** the same notes exist, and `DEV/New` is renamed to `Fresh`, merged into `Target` or moved to `ZED`
- **THEN** the first link is `[[DEV/Fresh]]`, `[[Target]]` or `[[ZED/New]]`, and the second one stays

#### Scenario: The list
- **WHEN** the same notes exist, and `links` is asked for `DEV/New`
- **THEN** it lists `[[../DEV/New]]` in `AI/Q`, and not `[[./New|it]]`

#### Scenario: Another note gets the path
- **WHEN** `content/AI/New.md` is the only note with that name, `AI/Q` has the link `[[../DEV/New]]`, and `DEV/X` is renamed to `New`
- **THEN** the link is `[[AI/New]]`, the note it led to before
