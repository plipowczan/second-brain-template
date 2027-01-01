# lint-report Specification

## Purpose
Makes the lint report useful and honest: it is not run on a base too small to judge,
every finding leads to a next step, the report says what to fix first, and a clean
result is not presented as proof that the content is right.

## Requirements

### Requirement: Lint stops on a base that is too small

When the lint scanner counts fewer than 10 notes, brain-lint SHALL say that it is too
early for a lint, give the count, and stop without saving a report. The scanner itself
SHALL keep reporting at any size.

#### Scenario: Four notes
- **WHEN** the user runs `/b:lint` on a base with four notes
- **THEN** brain-lint says it is too early, reports the count of four, and writes nothing under `content/_outputs/reports/`

### Requirement: Every finding names a note and a next step

In the saved report, every finding SHALL name the note it concerns and the next step:
the edit to make or the skill to run.

#### Scenario: Missing summary
- **WHEN** a note lacks `summary:`
- **THEN** the report names that note and tells the reader to add a one-line `summary:`

#### Scenario: Missing source with a fix
- **WHEN** the scanner proposes a replacement for a missing source path
- **THEN** the report names the note, the missing path and the replacement to write

### Requirement: The report ends with a fix-first list

The saved report SHALL end with an ordered list of what to fix first. The order SHALL
follow what a fix unblocks:

1. findings that hide a note from other checks, such as missing frontmatter or an unknown
   type;
2. single fixes that clear many findings, such as one renamed tag or one moved file;
3. findings that concern one note.

#### Scenario: Mixed findings
- **WHEN** a report has one note without frontmatter, one tag typo used in twelve notes, and three stubs
- **THEN** the fix-first list starts with the note without frontmatter, follows with the tag typo, and puts the stubs last

### Requirement: A clean report says what clean means

When a report has no findings, it SHALL say that this means the base is in order, not
that its content is true, and SHALL point to `LIMITS.md`.

#### Scenario: Nothing found
- **WHEN** the scanners report no findings on a base with fifty notes
- **THEN** the report states that a clean lint covers structure, not truth, and refers to `LIMITS.md`

### Requirement: Warning classes never block

The lint scanner SHALL name its warning classes in its output, and they SHALL include
missing source paths and contradiction markers. Warning findings SHALL appear in the
report under warnings, SHALL NOT block the optional pre-commit hook, and SHALL be listed
apart from other issues in the scheduled maintenance summary. The scanner SHALL keep every
existing class name and output field unchanged.

#### Scenario: Existing consumer
- **WHEN** a script reads `issues["missing_frontmatter"]` and `counts` from the scanner's output after this change
- **THEN** it gets the same values it got before for the same notes; an `index.md` or `log.md` with the OKF layout is not a note and is in no class

#### Scenario: Maintenance summary
- **WHEN** the scheduled maintenance workflow runs on a base with three missing source paths
- **THEN** its summary lists them under warnings, not under issues

### Requirement: Notes valid before this change stay valid

A note that produced no finding outside the warning classes under the previous scanner
SHALL produce none under the new one, including notes that use `source:` and notes without
the new sections. The exceptions are the defects the previous scanner passed over: the
classes `invalid_yaml`, `duplicate_key`, `reserved_name`, `frontmatter_end` and
`alias_loop`.

#### Scenario: Note from version 0.2.1
- **WHEN** the scanner runs on a note that had no findings under version `0.2.1`, reads as YAML, repeats no key, opens and ends its frontmatter with lines that are exactly `---`, has no value that holds itself through an alias and cites an existing file in `source:`
- **THEN** the scanner reports no finding for it

### Requirement: A note outside its type's folders is a warning

The scanner SHALL list in a warning class `outside_type_folder` every note of a declared
type that accepts at least one folder and lies in a topic outside all of them, naming the
note, its type, its folder and the accepted folders. The class SHALL be in `warnings`,
SHALL stay empty when the types come from a fallback, and SHALL NOT block the pre-commit
hook. Lint SHALL NOT move a note.

#### Scenario: A tool note among the books
- **WHEN** `tool` accepts `TOOLS` and a tool note lies in `content/AI/BOOKS/`
- **THEN** the scanner lists it under `outside_type_folder` with `type=tool`, `folder=BOOKS` and `accepted=TOOLS`, and a commit with the hook enabled is not blocked by it

#### Scenario: No declaration yet
- **WHEN** the types come from a `schema.yml` without `format: 2`
- **THEN** `outside_type_folder` is empty, and the report says that placement is not checked and names `note_types.py init`

### Requirement: Placement warnings are grouped in the report

The report SHALL group `outside_type_folder` findings by type and folder: one line per
group with its count, its topics and at most three notes, and two next steps: move the
notes with `/b:refactor`, or add the folder to that type's `folders` in `schema.yml`.

#### Scenario: A folder of the owner's own
- **WHEN** 30 knowledge notes lie in `PAPERS/` folders of two topics, which `knowledge-note` does not accept
- **THEN** the report shows one line for `knowledge-note` in `PAPERS/` with the count 30, and after the owner adds `PAPERS` to `folders` of `knowledge-note` the next scan lists none of them

### Requirement: An unknown type names the closest declared type

With a format-2 declaration, a `bad_type` finding SHALL carry the closest declared type
when there is one: the type whose name is closest to the unknown one, or, when no name
is close, the one type whose accepted folder, other than the topic folder itself, holds
the note. The report SHALL offer it as the likely intended type, next to the step of
declaring the type in `schema.yml`. Under a fallback source the finding SHALL stay as in
`0.5.1`.

#### Scenario: A plural spelling
- **WHEN** a note has `type: recipe-notes` and the declaration has `recipe-note`
- **THEN** the finding names `recipe-note` as the closest type, and the report asks whether `recipe-note` was meant

#### Scenario: Nothing close
- **WHEN** a note has `type: zzz` in a topic folder itself, and no declared name is close
- **THEN** the finding carries no closest type

#### Scenario: No declaration yet
- **WHEN** the types come from a `schema.yml` without `format: 2` and a note has `type: recipe-notes`
- **THEN** the finding reads as in `0.5.1`, with no closest type

### Requirement: Frontmatter that YAML cannot read is an issue

The scanner SHALL list in an issue class `invalid_yaml` every note whose frontmatter block
PyYAML cannot load or that is not a mapping of keys to values, naming the note, the line in
the file when the parser gives one, and the parser's reason. An empty block SHALL NOT be
listed: the classes for missing fields name it. The finding SHALL NOT stop the scan or
change the other findings of the note.

#### Scenario: An unquoted colon
- **WHEN** the second line of a note is `title: Talk: part two`
- **THEN** the scanner lists the note under `invalid_yaml` with `line=2` and the parser's reason, and exits with code 0

#### Scenario: A value that does not fit its tag
- **WHEN** a note has `enabled: !!bool maybe`
- **THEN** the scanner lists the note under `invalid_yaml` with the reason, and exits with code 0

#### Scenario: Quoted value
- **WHEN** the second line of a note is `title: "Talk: part two"`
- **THEN** the scanner lists nothing under `invalid_yaml` for it

### Requirement: A repeated key is an issue

The scanner SHALL list in an issue class `duplicate_key` every key that occurs more than
once in the same mapping of a note's frontmatter, at any level, with the key and the lines
it stands on. Two spellings that PyYAML loads as one key, such as `yes` and `true`, SHALL
count as the same key.

#### Scenario: Two types
- **WHEN** a note has `type: tool` on line 4 and `type: basic-note` on line 6
- **THEN** the scanner lists the note under `duplicate_key` with `key=type` and the lines 4 and 6

#### Scenario: One key in two spellings
- **WHEN** a mapping has `yes: a` on line 4 and `true: b` on line 5
- **THEN** the scanner lists the note under `duplicate_key` with `key=yes|true` and the lines 4 and 5

#### Scenario: The same key in two mappings
- **WHEN** a note has a list of two mappings, each with a key `title`
- **THEN** the scanner lists nothing under `duplicate_key` for it

### Requirement: A reserved file name without its layout is an issue

`index.md` and `log.md` are reserved by OKF. The scanner SHALL list in an issue class
`reserved_name` every file of that name among the notes whose layout breaches OKF 0.3 §8
or §9, with what differs, and SHALL keep checking it as a note. A file of that name that
has the layout SHALL NOT be checked as a note. The scanner SHALL keep skipping
`content/_outputs/`, so the operation log there, which has a layout of its own, SHALL give
no finding.

#### Scenario: A note called log.md
- **WHEN** `content/AI/log.md` is a note with frontmatter and prose
- **THEN** the scanner lists it under `reserved_name`, saying that a log has no frontmatter

#### Scenario: A log with the OKF layout
- **WHEN** `content/AI/log.md` has no frontmatter and lists entries under `## 2026-05-22` and then `## 2026-05-15`
- **THEN** the scanner gives no finding for it, `missing_frontmatter` included

#### Scenario: The operation log
- **WHEN** `oplog.py` has written `content/_outputs/log.md`
- **THEN** the scanner gives no finding for it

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

### Requirement: An indented end of the frontmatter is an issue

The scanner SHALL list in an issue class `frontmatter_end`, with its line in the file and
the problem `an indented --- outside a | or > or quoted value`, every line of a note's
frontmatter that is `---` once white space is stripped and lies outside a block scalar
(`|`, `>`) or a quoted value of the YAML. It SHALL NOT check these lines when the
frontmatter does not compose as YAML: `invalid_yaml` names that note. The finding SHALL NOT
stop the scan or change the other findings of the note.

#### Scenario: An end typed with a space in front
- **WHEN** a note's frontmatter has `publish: false` on line 3 of the file, ` ---` on line 4 and `title: N` on line 5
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

### Requirement: A path to a file that is no note is checked as a file

`lint_links.py` SHALL take a link whose path starts with a folder directly below `content/` whose files
are no notes for a link to a file, also when a note has its name. Such a link SHALL count for no note.
With `./` or `../` in front the path SHALL start at the folder of the note. A link that names a note in
a folder of that name further down, such as `AI/templates/`, SHALL be a link to that note.

#### Scenario: A note was renamed, its source was not
- **WHEN** `content/_raw/articles/tool.md` exists, a note has the link `[[_raw/articles/tool]]`, and no note is named `tool`
- **THEN** the link is not broken

#### Scenario: A note with the name of a template only
- **WHEN** the only link with the name of the note `tool` is `[[templates/tool]]`
- **THEN** the note is an orphan

#### Scenario: A retired note
- **WHEN** a note has the link `[[_graveyard/Old]]`
- **THEN** it is read by the name `Old`, as before

### Requirement: A link to a file that is gone is broken

A link into `_raw/`, `_outputs/`, `_indexes/` or a hidden folder SHALL be broken when there is no file
with that path, with or without `.md`, whatever its letter case. Links into `templates/` and
`ATTACHMENTS/`, and links to pictures and PDFs, SHALL pass without that check. The text of a link SHALL
never be used as a path on the disk.

#### Scenario: A source that is gone
- **WHEN** `content/AI/tool.md` exists, a note has the link `[[_raw/tool]]`, and there is no such file
- **THEN** the link is broken

#### Scenario: A template that is gone
- **WHEN** a note has the link `[[templates/gone]]`, and there is no such file
- **THEN** the link is not broken, as before
