## ADDED Requirements

### Requirement: A note that is not UTF-8 is an issue

The scanner SHALL list in an issue class `unreadable` every note that is not UTF-8, with the
line of the first byte that is not and the problem `not UTF-8`. It SHALL count the note in
`total`, SHALL list it in no other class, and SHALL check the other notes as before.
`lint_links.py` SHALL resolve links to such a note and SHALL NOT stop on it.

#### Scenario: A note in a Windows code page
- **WHEN** a note is saved in cp1250 and its first letter outside ASCII is on line 8
- **THEN** the scanner lists it under `unreadable` with `line=8`, lists it in no other class, and exits with code 0

#### Scenario: A note in UTF-16
- **WHEN** a note is saved in UTF-16 with a byte-order mark
- **THEN** the scanner lists it under `unreadable` with `line=1`

#### Scenario: A link to such a note
- **WHEN** a note links to one that is not UTF-8
- **THEN** `lint_links.py` does not list the link as broken

### Requirement: The hook blocks a note that is not UTF-8

The optional pre-commit hook SHALL block a commit when the scanner lists a note under
`unreadable`, because its frontmatter and its type cannot be checked, and SHALL name the note.

#### Scenario: A note in a Windows code page
- **WHEN** a note of the base is saved in cp1250 and the owner commits with the hook on
- **THEN** the commit is blocked and the message names the note
