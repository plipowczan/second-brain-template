## ADDED Requirements

### Requirement: A first line with white space after its dashes is an issue

The scanner SHALL list in `frontmatter_end`, with `line=1` and the problem `the first line
of the file is not exactly ---`, every note whose frontmatter it reads (the file starts with
`---`) and whose first line, without its line break, is not exactly `---` but is `---` once
white space and byte-order marks are taken away, whether or not the YAML composes. The
other findings of the note SHALL NOT change.

#### Scenario: A space after the opening dashes
- **WHEN** the first line of a note is `--- ` and its frontmatter is otherwise valid
- **THEN** the scanner lists the note under `frontmatter_end` with `line=1` and the problem `the first line of the file is not exactly ---`, and its other findings are those of the same note with a first line `---`

#### Scenario: A tab after the opening dashes
- **WHEN** the first line of a note is `---` followed by a tab
- **THEN** the scanner lists the note under `frontmatter_end` with `line=1`, and under `invalid_yaml` as before

#### Scenario: Line breaks of Windows
- **WHEN** every line of a note ends with CRLF and its first line is `---`
- **THEN** the scanner lists nothing under `frontmatter_end` for it

### Requirement: A value that holds itself through an alias is an issue

The scanner SHALL list in an issue class `alias_loop` every note whose frontmatter has a
list or mapping that holds itself through an alias, once per note, with the line where the
first such value the export would find starts. A value that an alias only repeats SHALL NOT
count. It SHALL NOT check notes whose frontmatter does not compose as YAML, and SHALL NOT
end the scan on a deeply nested header.

#### Scenario: A list that holds itself
- **WHEN** line 3 of a note is `rel: &x [*x]`
- **THEN** the scanner lists the note under `alias_loop` with `line=3`, lists nothing under `invalid_yaml` for it, and exits with code 0

#### Scenario: Two loops in one header
- **WHEN** line 3 of a note is `a: &x [*x]` and line 4 is `b: &y {c: *y}`
- **THEN** the scanner lists the note once under `alias_loop`, with `line=3`

#### Scenario: A value used twice
- **WHEN** a note has `a: &x [1]` and `b: *x`
- **THEN** the scanner lists nothing under `alias_loop` for it

### Requirement: Lint lists what the OKF export refuses for a first line or an alias

The check of the first line in `frontmatter_end` and the class `alias_loop` SHALL follow the
rules by which `/b:export --okf` reads a header, so that every note the export keeps at home
for its first line or for a value that holds itself is listed.

#### Scenario: The same notes as the export
- **WHEN** `okf_export.read_header` refuses a header because its first line is not exactly `---`, or for a value that holds itself through an alias
- **THEN** the scanner lists that note under `frontmatter_end` with `line=1` when it reads a frontmatter in the note, under `missing_frontmatter` when it does not (a blank or indented first line, a byte-order mark before the `---`, no closing line), or under `alias_loop` with the line the export names

## MODIFIED Requirements

### Requirement: Notes valid before this change stay valid

A note that produced no finding outside the warning classes under the previous scanner
SHALL produce none under the new one, including notes that use `source:` and notes without
the new sections. The exceptions are the defects the previous scanner passed over: the
classes `invalid_yaml`, `duplicate_key`, `reserved_name`, `frontmatter_end` and
`alias_loop`.

#### Scenario: Note from version 0.2.1
- **WHEN** the scanner runs on a note that had no findings under version `0.2.1`, reads as YAML, repeats no key, opens and ends its frontmatter with lines that are exactly `---`, has no value that holds itself through an alias and cites an existing file in `source:`
- **THEN** the scanner reports no finding for it

### Requirement: Classes that could not be checked are named

The scanner's output SHALL have a field `not_checked` with the classes this run could not
check: `invalid_yaml`, `duplicate_key`, `frontmatter_end` and `alias_loop` when PyYAML is
not installed, otherwise none. The report SHALL name them and SHALL NOT count them as clean.

#### Scenario: No PyYAML
- **WHEN** the scanner runs on a Python without PyYAML
- **THEN** it exits with code 0, `not_checked` holds `invalid_yaml`, `duplicate_key`, `frontmatter_end` and `alias_loop`, and the report says that they need `pip install -r requirements.txt`

### Requirement: The hook blocks a note without a type

The optional pre-commit hook SHALL block a commit when the scanner lists a note under
`missing_type`, as it does for `missing_frontmatter` and `schema_violation`. The classes
`invalid_yaml`, `duplicate_key`, `reserved_name`, `frontmatter_end` and `alias_loop` SHALL
NOT block it.

#### Scenario: Frontmatter without a type
- **WHEN** a note has `title` and `date` but no `type`, and the owner commits with the hook on
- **THEN** the commit is blocked and the message names the note

#### Scenario: A repeated key
- **WHEN** the only finding of a base is a note with `tags` twice, and the owner commits with the hook on
- **THEN** the commit goes through

#### Scenario: A closing line with a space after its dashes
- **WHEN** the only findings of a base are under `frontmatter_end`, and the owner commits with the hook on
- **THEN** the commit goes through

#### Scenario: A first line with a space after its dashes
- **WHEN** the only finding of a base is a note whose first line is `--- `, and the owner commits with the hook on
- **THEN** the commit goes through

#### Scenario: A value that holds itself
- **WHEN** the only finding of a base is a note under `alias_loop`, and the owner commits with the hook on
- **THEN** the commit goes through
