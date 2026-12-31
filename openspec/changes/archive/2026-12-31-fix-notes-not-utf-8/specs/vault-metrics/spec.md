## ADDED Requirements

### Requirement: A note that is not UTF-8 counts in the metrics

`metrics.py` SHALL count a note that is not UTF-8 in `notes` and SHALL count the links to it.
Its own links and frontmatter dates cannot be read and SHALL count as none. When there is such
a note, `lists` SHALL name it under `unreadable`, and `/b:review` SHALL say so.

#### Scenario: One note in a Windows code page
- **WHEN** one of three notes is saved in cp1250 and another note links to it
- **THEN** `notes` is 3, the note is no orphan, and `lists.unreadable` names it

#### Scenario: Every note is UTF-8
- **WHEN** every note of the base is UTF-8
- **THEN** `lists` has no entry `unreadable`
