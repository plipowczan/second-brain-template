## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Letter case does not keep a link from its note

A link that leads to no note when its letters count SHALL be read without regard to letter case, first
by its path and then by its name, in every command of `refactor.py`. A note whose name or path is
written like the link SHALL come first, except that a retired note SHALL come after one in use.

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

### Requirement: A moved note keeps what its relative links name

A link of the moved note that starts with `./` or `../` names a path from the folder of that note. When
that path is a file below `content/`, or the note the link leads to, and the link would name another
path from the new folder, `refactor.py move` SHALL give it the path below `content/`. When a link
cannot hold that path, it SHALL get the name alone.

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

### Requirement: A relative link that the indexes read otherwise stays

Where the path of a relative link is that of one note, and the link leads to another one with the same
name, `refactor.py move` SHALL leave it as it is. The relative links of other notes SHALL stay when they
do not lead to the moved note.

#### Scenario: Two notes with the name
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist, and `AI/Main`, with the links `[[./New]]` and `[[../DEV/New]]`, is moved to `DEV/Sub`
- **THEN** the links are `[[AI/New]]` and `[[../DEV/New]]`: `graph.md` shows `AI/New` for both
