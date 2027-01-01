## ADDED Requirements

### Requirement: A relative link starts at the folder of its note

In `graph.md`, a link that starts with `./` or `../` SHALL lead to the note whose path below `content/` it
names from the folder of the note it is in, also when another note has the same name. Letter case SHALL
count. When no note has that path, the link SHALL be read by its name, like any other link. A path that
ends in `/` or `..` names a folder and SHALL lead to no note.

#### Scenario: Two notes with the name
- **WHEN** `content/AI/New.md` and `content/DEV/New.md` exist, `AI/Q` has the link `[[../DEV/New]]` and `DEV/Q` has the link `[[./New]]`
- **THEN** `graph.md` shows both links at `DEV/New`, and no link to `AI/New`

#### Scenario: A path that no note has
- **WHEN** `content/AI/New.md` is the only note with that name, and `DEV/Q` has the link `[[./New]]`
- **THEN** `graph.md` shows `AI/New` for it

#### Scenario: A link to a folder
- **WHEN** `content/AI.md` exists, and `AI/Q` has the link `[[../AI/]]`
- **THEN** `graph.md` shows the link as it is written, and none to `AI`
