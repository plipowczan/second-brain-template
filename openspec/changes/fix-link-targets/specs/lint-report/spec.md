## ADDED Requirements

### Requirement: A path to a file that is no note is checked as a file

`lint_links.py` SHALL take a link whose path starts with a folder directly below `content/` whose files
are no notes for a link to a file, also when a note has its name. Such a link SHALL count for no note.
With `./` or `../` in front the path SHALL start at the folder of the note. A link that names a note in
a folder of that name further down, such as `AI/templates/`, SHALL be a link to that note.

#### Scenario: A note was renamed, its source was not
- **WHEN** `content/_raw/articles/tool.md` exists, a note has the link `[[_raw/articles/tool]]`, and no note is named `tool`
- **THEN** the link is not broken

#### Scenario: A note with the name of a template only
- **WHEN** the only link with the name of the note `tool` is `[[templates/tool]]`
- **THEN** the note is an orphan

#### Scenario: A retired note
- **WHEN** a note has the link `[[_graveyard/Old]]`
- **THEN** it is read by the name `Old`, as before

### Requirement: A link to a file that is gone is broken

A link into `_raw/`, `_outputs/`, `_indexes/` or a hidden folder SHALL be broken when there is no file
with that path, with or without `.md`, whatever its letter case. Links into `templates/` and
`ATTACHMENTS/`, and links to pictures and PDFs, SHALL pass without that check. The text of a link SHALL
never be used as a path on the disk.

#### Scenario: A source that is gone
- **WHEN** `content/AI/tool.md` exists, a note has the link `[[_raw/tool]]`, and there is no such file
- **THEN** the link is broken

#### Scenario: A template that is gone
- **WHEN** a note has the link `[[templates/gone]]`, and there is no such file
- **THEN** the link is not broken, as before
