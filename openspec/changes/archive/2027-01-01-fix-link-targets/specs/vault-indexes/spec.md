## ADDED Requirements

### Requirement: A path to a file that is no note leads to no note

In `graph.md`, a link whose path starts with a folder directly below `content/` whose files are no
notes SHALL lead to no note, also when a note has the name of that file and also with `./` or `../` in
front. These folders are `templates/`, `_raw/`, `_outputs/`, `_indexes/`, `ATTACHMENTS/` and hidden
ones. The target SHALL be shown as it is written, like that of any link that leads to no note. A link
with the path of a note in the indexes SHALL lead to that note.

#### Scenario: A template with the name of a note
- **WHEN** `content/AI/tool.md` and `content/templates/tool.md` exist, and `DEV/Ref` has the line `Template: [[templates/tool]]`
- **THEN** `graph.md` has `DEV/Ref -> templates/tool`, and no incoming link for `AI/tool`

#### Scenario: A folder the note is not in
- **WHEN** `content/AI/tool.md` is the only note with that name, and a note has the link `[[Gone/tool]]`
- **THEN** it leads to `AI/tool`, as before
