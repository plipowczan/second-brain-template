## MODIFIED Requirements

### Requirement: A note whose header cannot be read stays out

A note SHALL be left out and listed with the reason when its header does not start on the
first line with a line that is exactly `---` (a byte order mark included), does not end with
such a line, is not a YAML mapping, repeats a key, has a list or mapping that holds itself
through an alias, has an indented `---` line outside a block scalar (`|`, `>`) or a quoted
value, or nests lists and mappings more than 100 deep, aliases followed.
LF and CRLF SHALL both count as the end of a line.

#### Scenario: Byte order mark
- **WHEN** a note starts with a byte order mark and then `---`
- **THEN** it is not in the copy, and the report gives the reason `header` with a detail

#### Scenario: Header that never closes
- **WHEN** a note starts with `---` and has no second `---` line
- **THEN** it is not in the copy, and the report gives the reason `header` with a detail

#### Scenario: Indented end line
- **WHEN** a note has `publish: false`, then a line ` ---` with a space in front, and a `---` line further down
- **THEN** it is not in the copy, and the report gives the reason `header` with a detail

#### Scenario: Dash line inside a value
- **WHEN** a note has an indented `---` line inside a `|` block or a quoted value of its header
- **THEN** it is in the copy

#### Scenario: A value that holds itself
- **WHEN** a note has `source: &s [*s]` in its header
- **THEN** it is not in the copy, the report gives the reason `header` with a detail, and the other notes are exported

#### Scenario: Deep through an alias
- **WHEN** a note's header has a value 50 lists deep with an anchor, and another value 50 lists deep around an alias to it
- **THEN** it is not in the copy, and the report gives the reason `header` with a detail

#### Scenario: At the limit
- **WHEN** a note's header is a mapping in braces with a value 99 lists deep
- **THEN** it is in the copy

#### Scenario: Windows line endings
- **WHEN** a note has CRLF line endings
- **THEN** it is in the copy, and its lines still end with CRLF

## ADDED Requirements

### Requirement: A header that cannot be read keeps only its own note out

Reading a header SHALL NOT end the export, however deep the header is nested: a note whose
header cannot be read SHALL be left out with the reason `header`, and the export SHALL go on
with the other notes.

#### Scenario: Header nested a few hundred levels deep
- **WHEN** a note's header has a value 360 lists deep, written in braces, with an alias or above an indented `---` line
- **THEN** the export finishes, the note is not in the copy, the report gives the reason `header` with a detail, and the other notes are exported
