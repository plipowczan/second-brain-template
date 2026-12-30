## ADDED Requirements

### Requirement: A header whose aliases repeat too much keeps the note out

A note SHALL be left out with the reason `header` and a detail when following the aliases of
its header meets more than 10,000 values beyond those written in it. The script SHALL find
this without loading the header, and SHALL go on with the other notes.

#### Scenario: Aliases of aliases
- **WHEN** each of 40 lines of a note's header repeats the line above it twice through an alias, in a list or in a merge
- **THEN** the export finishes in seconds, the note is not in the copy, the report gives the reason `header` with a detail, and the other notes are exported

#### Scenario: A long header without aliases
- **WHEN** a note's header has a list of 20,000 items and no alias
- **THEN** the note is in the copy

## MODIFIED Requirements

### Requirement: A first line that only starts with `---` keeps the note out

A note whose first line with text starts with `---` but is not exactly `---` SHALL be left out
with the reason `header` and a detail that names the line. White space and byte-order marks
SHALL NOT count as text, nor SHALL the line break, LF or CRLF. A first line that is `---` once
white space is stripped SHALL keep the detail `the first line of the file is not exactly ---`.

#### Scenario: More after the dashes
- **WHEN** a note has `publish: false` below a first line `----`, `---x`, `--- # c` or `--- &x`, with LF or with CRLF line ends
- **THEN** it is not in the copy, and the report gives the reason `header` with the detail `line 1: the opening line is not exactly ---`

#### Scenario: Something in front of the dashes
- **WHEN** a note starts with a byte-order mark, a space or a blank line, followed by `--- # c`
- **THEN** it is not in the copy, and the report gives the reason `header` with the detail `line N: the opening line is not exactly ---`, N being the line of the dashes

#### Scenario: Spaces after the dashes
- **WHEN** a note has `publish: false` below a first line `--- `
- **THEN** it is not in the copy, and the report gives the reason `header` with the detail `the first line of the file is not exactly ---`

#### Scenario: A rule further down in a note without a header
- **WHEN** a note without a header has a line `----` and a line `--- # c` below its first line of text
- **THEN** it is in the copy
