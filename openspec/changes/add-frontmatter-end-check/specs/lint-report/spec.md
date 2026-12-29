## ADDED Requirements

### Requirement: An indented end of the frontmatter is an issue

The scanner SHALL list in an issue class `frontmatter_end`, with its line in the file and
the problem `an indented --- outside a | or > or quoted value`, every line of a note's
frontmatter that is `---` once white space is stripped and lies outside a block scalar
(`|`, `>`) or a quoted value of the YAML. It SHALL NOT check these lines when the
frontmatter does not compose as YAML: `invalid_yaml` names that note. The finding SHALL NOT
stop the scan or change the other findings of the note.

#### Scenario: An end typed with a space in front
- **WHEN** a note has `publish: false` on line 3, ` ---` on line 4 and `title: N` on line 5 of its frontmatter
- **THEN** the scanner lists the note under `frontmatter_end` with `line=4`, lists nothing under `invalid_yaml` for it, and exits with code 0

#### Scenario: Dashes in a written value
- **WHEN** a note's frontmatter has an indented `---` line inside a `|` block or inside a quoted value
- **THEN** the scanner lists nothing under `frontmatter_end` for it

### Requirement: A closing line that is not exactly the dashes is an issue

The scanner SHALL list in `frontmatter_end` the line it takes for the end of a note's
frontmatter, the first after the opening line that starts with `---`, when that line is not
exactly `---`, with the line and the problem `the closing line is not exactly ---`. The line
break, LF or CRLF, SHALL NOT count as part of the line. The scanner SHALL keep taking that
line for the end, so that the other findings of the note do not change.

#### Scenario: A closing line with something after its dashes
- **WHEN** the line after a note's frontmatter is `--- ` or `----`
- **THEN** the scanner lists the note under `frontmatter_end` with that line and the problem `the closing line is not exactly ---`

#### Scenario: Line breaks of Windows
- **WHEN** every line of a note ends with CRLF and its closing line is `---`
- **THEN** the scanner lists nothing under `frontmatter_end` for it

### Requirement: Lint and the OKF export agree on where the frontmatter ends

The checks of `frontmatter_end` SHALL follow the rules by which `/b:export --okf` reads a
header, so that every note the export keeps at home for an indented `---` or for its
closing line is listed under `frontmatter_end`.

#### Scenario: The same notes as the export
- **WHEN** `okf_export.read_header` refuses a header for an indented `---` or for its closing line
- **THEN** the scanner lists that note under `frontmatter_end`, with the line the export names when it names one

## MODIFIED Requirements

### Requirement: Notes valid before this change stay valid

A note that produced no finding outside the warning classes under the previous scanner
SHALL produce none under the new one, including notes that use `source:` and notes without
the new sections. The exceptions are the defects the previous scanner passed over: the
classes `invalid_yaml`, `duplicate_key`, `reserved_name` and `frontmatter_end`.

#### Scenario: Note from version 0.2.1
- **WHEN** the scanner runs on a note that had no findings under version `0.2.1`, reads as YAML, repeats no key, ends its frontmatter with a line that is exactly `---` and cites an existing file in `source:`
- **THEN** the scanner reports no finding for it

#### Scenario: The operation log
- **WHEN** `oplog.py` has written `content/_outputs/log.md`
- **THEN** the scanner gives no finding for it

### Requirement: Classes that could not be checked are named

The scanner's output SHALL have a field `not_checked` with the classes this run could not
check: `invalid_yaml`, `duplicate_key` and `frontmatter_end` when PyYAML is not installed,
otherwise none. The report SHALL name them and SHALL NOT count them as clean.

#### Scenario: No PyYAML
- **WHEN** the scanner runs on a Python without PyYAML
- **THEN** it exits with code 0, `not_checked` holds `invalid_yaml`, `duplicate_key` and `frontmatter_end`, and the report says that they need `pip install -r requirements.txt`

### Requirement: The hook blocks a note without a type

The optional pre-commit hook SHALL block a commit when the scanner lists a note under
`missing_type`, as it does for `missing_frontmatter` and `schema_violation`. The classes
`invalid_yaml`, `duplicate_key`, `reserved_name` and `frontmatter_end` SHALL NOT block it.

#### Scenario: Frontmatter without a type
- **WHEN** a note has `title` and `date` but no `type`, and the owner commits with the hook on
- **THEN** the commit is blocked and the message names the note

#### Scenario: A repeated key
- **WHEN** the only finding of a base is a note with `tags` twice, and the owner commits with the hook on
- **THEN** the commit goes through

#### Scenario: A closing line with a space after its dashes
- **WHEN** the only findings of a base are under `frontmatter_end`, and the owner commits with the hook on
- **THEN** the commit goes through
