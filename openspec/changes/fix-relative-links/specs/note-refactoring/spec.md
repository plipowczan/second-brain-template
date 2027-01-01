## ADDED Requirements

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

## MODIFIED Requirements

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

## REMOVED Requirements

### Requirement: A relative link that the indexes read otherwise stays

**Reason**: the indexes no longer read such a link otherwise. They follow its path.
**Migration**: none. `move` now gives such a link the path below `content/`, as it does for other links.
