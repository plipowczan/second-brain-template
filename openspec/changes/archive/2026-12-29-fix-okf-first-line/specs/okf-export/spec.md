## ADDED Requirements

### Requirement: A first line that only starts with `---` keeps the note out

A note whose first line starts with `---` but is not exactly `---`, the line break (LF or
CRLF) not counted, SHALL be left out with the reason `header` and a detail that names
line 1. It SHALL NOT be copied as a note without a header. A first line that is `---` once
white space is stripped SHALL keep the detail `the first line of the file is not exactly ---`.

#### Scenario: More after the dashes
- **WHEN** a note has `publish: false` below a first line `----`, `---x`, `--- # c` or `--- &x`, with LF or with CRLF line ends
- **THEN** it is not in the copy, and the report gives the reason `header` with the detail `line 1: the opening line is not exactly ---`

#### Scenario: Spaces after the dashes
- **WHEN** a note has `publish: false` below a first line `--- `
- **THEN** it is not in the copy, and the report gives the reason `header` with the detail `the first line of the file is not exactly ---`

#### Scenario: A rule further down in a note without a header
- **WHEN** a note without a header has a line `----` and a line `--- # c` below its first line
- **THEN** it is in the copy
