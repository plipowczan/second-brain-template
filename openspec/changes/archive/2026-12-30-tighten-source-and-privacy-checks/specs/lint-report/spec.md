## ADDED Requirements

### Requirement: Aliases that repeat too much are an issue

The scanner SHALL list under `invalid_yaml`, with that reason, every note whose frontmatter
meets more than 10,000 values beyond those written in it when its aliases are followed. It
SHALL NOT load such a frontmatter, and SHALL go on with the other notes.

#### Scenario: Aliases of aliases
- **WHEN** each of 40 lines of a note's frontmatter repeats the line above it twice through an alias, in a list or in a merge
- **THEN** the scan finishes in seconds and lists the note under `invalid_yaml`, and the OKF export keeps it at home

#### Scenario: A long list without aliases
- **WHEN** a note's frontmatter has a list of 20,000 items and no alias
- **THEN** the scanner lists nothing under `invalid_yaml` for it

## RENAMED Requirements

- FROM: `### Requirement: A first line with white space after its dashes is an issue`
- TO: `### Requirement: A first line that is not exactly the dashes is an issue`

## MODIFIED Requirements

### Requirement: A first line that is not exactly the dashes is an issue

The scanner SHALL list in `frontmatter_end`, with `line=1` and the problem `the first line
of the file is not exactly ---`, every note whose frontmatter it reads (the file starts with
`---`) and whose first line, without its line break, is not exactly `---`, whether or not the
YAML composes. The other findings of the note SHALL NOT change.

#### Scenario: A space after the opening dashes
- **WHEN** the first line of a note is `--- ` and its frontmatter is otherwise valid
- **THEN** the scanner lists the note under `frontmatter_end` with `line=1` and the problem `the first line of the file is not exactly ---`, and its other findings are those of the same note with a first line `---`

#### Scenario: A tab after the opening dashes
- **WHEN** the first line of a note is `---` followed by a tab
- **THEN** the scanner lists the note under `frontmatter_end` with `line=1`, and under `invalid_yaml` as before

#### Scenario: More after the opening dashes
- **WHEN** the first line of a note is `----`, `---x`, `--- # c` or `--- &x` and a `---` line follows further down
- **THEN** the scanner lists the note under `frontmatter_end` with `line=1`

#### Scenario: Line breaks of Windows
- **WHEN** every line of a note ends with CRLF and its first line is `---`
- **THEN** the scanner lists nothing under `frontmatter_end` for it
