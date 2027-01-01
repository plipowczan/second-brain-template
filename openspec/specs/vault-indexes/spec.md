# vault-indexes Specification

## Purpose

Defines how `/b:reindex` (`build_indexes.py`) reads a note's frontmatter for
`catalog.md`, `graph.md` and `vault-map.md`: where the header ends, which keys the
indexes get from it, and that notes without unusual `---` lines keep their entries.

## Requirements

### Requirement: The index builder ends a note's header where lint ends it

`build_indexes.py` SHALL take for a note's frontmatter the block that `/b:lint` takes
(`lint_scan.split_fm`). The file starts with `---`, and the block ends at the next line that
starts with `---`. A line with white space before its `---` SHALL NOT end the block. The
note's body SHALL be the text after the closing line. A line break, LF or CRLF, SHALL NOT
change where the block ends.

#### Scenario: Dashes in a block value
- **WHEN** a note's frontmatter is `type: tool`, `summary: |`, `  a`, `  ---`, `title: N`, `tags: [x]`, `date: 2026-01-02` and `related: "[[Other]]"`, followed by a closing `---` and a body that links to `[[Real]]`
- **THEN** `catalog.md` lists the note with the title `N`, the type `tool`, the tag `x` and the date `2026-01-02`, `vault-map.md` counts the tag `x`, and `graph.md` has an edge from the note to `Real` and none to `Other`

#### Scenario: Dashes in a quoted value
- **WHEN** a quoted value of a note's frontmatter spans lines and one of them is `  ---`
- **THEN** the indexes have every key of that frontmatter

#### Scenario: An end typed with a space in front
- **WHEN** a note's frontmatter has `publish: false`, then ` ---`, and no later line of the file starts with `---`
- **THEN** the indexes list the note with its file name as the title and the type `untyped`, as lint reads it: without frontmatter

#### Scenario: A first or closing line with more after its dashes
- **WHEN** the first line of a note is `--- `, or the closing line of its frontmatter is `--- `, `----` or `---x`
- **THEN** the indexes have every key of that frontmatter

#### Scenario: Line breaks of Windows
- **WHEN** every line of a note ends with CRLF, and its frontmatter has a `|` block with an indented `---` line
- **THEN** the indexes have every key of that frontmatter

### Requirement: The index builder and lint read the same keys

A test SHALL run `build_indexes.py` and `lint_scan.split_fm`, followed by PyYAML, on the same
table of headers, and SHALL fail when the title, type or tags of a note in `catalog.md` differ
from lint's reading. Where lint finds no frontmatter, or the frontmatter does not load, the
entry SHALL have the file name as its title, the type `untyped` and no tags.

#### Scenario: The table of headers
- **WHEN** the test runs on valid headers and on headers with indented, mistyped and missing ends
- **THEN** for every note the title, type and tags in `catalog.md` are those of lint's reading

### Requirement: Entries of notes without such lines stay as they are

For a note whose first line is exactly `---`, whose closing line is `---` with nothing after
it but white space, and whose frontmatter has no line with white space before a `---`, the
indexes SHALL be the same as before this change.

#### Scenario: The template's starter content
- **WHEN** `build_indexes.py` runs from the root of the template repository
- **THEN** the files in `content/_indexes` differ from the committed ones only in their `updated:` lines

### Requirement: Aliases that repeat too much do not hold up the build

`build_indexes.py` SHALL read a note as one whose frontmatter does not load when following the
aliases of the frontmatter meets more than 10,000 values beyond those written in it, or when a
mapping merges itself. It SHALL find this without loading the frontmatter, and SHALL index the
other notes as before.

#### Scenario: Aliases of aliases
- **WHEN** each of 40 lines of a note's frontmatter repeats the line above it twice through an alias, in a list or in a merge, and `summary` or `tags` names the last one
- **THEN** the build finishes in seconds, and `catalog.md` lists the note with its file name as the title and the type `untyped`

#### Scenario: A value used twice
- **WHEN** a note has `a: &x [1]` and `b: *x`
- **THEN** its entry has every key of its frontmatter

### Requirement: A value that is not text does not stop the build

`build_indexes.py` SHALL show a value of `title`, `type`, `tags`, `date` or `summary` that YAML
loads as something else than text, such as a number, a date, true, a list or a mapping, as its
text. A `tags` value that is not a list, a set or a mapping SHALL be one tag. The other notes
SHALL be indexed as before.

#### Scenario: A year as a title
- **WHEN** a note's frontmatter has `title: 2024`
- **THEN** the build succeeds, and `catalog.md` lists the note with the title `2024`

#### Scenario: A list as a type
- **WHEN** a note's frontmatter has `type: [a, b]`
- **THEN** the build succeeds, and `catalog.md` and `vault-map.md` show the type `['a', 'b']`

#### Scenario: A number as the only tag
- **WHEN** a note's frontmatter has `tags: 5`
- **THEN** the build succeeds, and the note has the one tag `5`

### Requirement: Characters written as two escapes are joined

YAML escapes can write a character as two halves (surrogates), which UTF-8 cannot hold. In
`title`, `type`, `tags`, `date` and `summary`, and in the path of a note, `build_indexes.py`
SHALL show two halves that belong together as the character, and a half on its own as U+FFFD.

#### Scenario: An emoji as JSON writes it
- **WHEN** a note's frontmatter has `title: "\ud83d\ude00"`
- **THEN** the build succeeds, and `catalog.md` lists the note with that emoji as its title

#### Scenario: Half a character
- **WHEN** a note's frontmatter has `title: "a\ud800b"`
- **THEN** the build succeeds, and the title in `catalog.md` is `a`, U+FFFD, `b`

#### Scenario: A file name that is not valid text
- **WHEN** the file name of a note holds half a character
- **THEN** the build succeeds, and `catalog.md` and `graph.md` show the note with U+FFFD in place of it

### Requirement: The indexes are written together

`build_indexes.py` SHALL write `graph.md`, `catalog.md` and `vault-map.md` only after it has
built all three, and SHALL make `content/_indexes` when it is missing. Without a `content/`
folder in the current one it SHALL stop with a message and make nothing.

#### Scenario: No folder for the indexes
- **WHEN** a base has notes and no `content/_indexes`
- **THEN** the build makes the folder with the three indexes

#### Scenario: A build that stops
- **WHEN** the build stops on a file it cannot read
- **THEN** the three indexes are as they were before it

#### Scenario: The wrong folder
- **WHEN** the script runs in a folder without `content/`
- **THEN** it exits with an error that names `content/`, and the folder is unchanged

### Requirement: A note that is not UTF-8 does not stop the build

`build_indexes.py` SHALL list a note that is not UTF-8 by its file name, as a note without
frontmatter and links whose summary says that it was not read, and SHALL index the other notes
as before. It SHALL print one line for each such note, with its path and the line of the first
byte that is not UTF-8, and SHALL exit with code 0. It SHALL NOT guess the encoding.

#### Scenario: A note in a Windows code page
- **WHEN** `content/AI/Old.md` is saved in cp1250 and its first letter outside ASCII is on line 8
- **THEN** the build succeeds, prints `NOT READ content/AI/Old.md: not UTF-8 (line 8)`, and `catalog.md` lists `Old` with the type `untyped` and the summary `not read: the file is not UTF-8`

#### Scenario: A link to such a note
- **WHEN** another note has `[[Old]]`
- **THEN** `graph.md` leads the link to `AI/Old` and lists the other note under its incoming links

#### Scenario: A file name the terminal cannot show
- **WHEN** the output of the script goes to a code page without a letter of the file name
- **THEN** the build succeeds and the line with the name is printed

### Requirement: A path to a file that is no note leads to no note

In `graph.md`, a link whose path starts with a folder directly below `content/` whose files are no
notes SHALL lead to no note, also when a note has the name of that file and also with `./` or `../` in
front. These folders are `templates/`, `_raw/`, `_outputs/`, `_indexes/`, `ATTACHMENTS/` and hidden
ones. The target SHALL be shown as it is written, like that of any link that leads to no note. A link
with the path of a note in the indexes SHALL lead to that note.

#### Scenario: A template with the name of a note
- **WHEN** `content/AI/tool.md` and `content/templates/tool.md` exist, and `DEV/Ref` has the line `Template: [[templates/tool]]`
- **THEN** `graph.md` has `DEV/Ref -> templates/tool`, and no incoming link for `AI/tool`

#### Scenario: A folder the note is not in
- **WHEN** `content/AI/tool.md` is the only note with that name, and a note has the link `[[Gone/tool]]`
- **THEN** it leads to `AI/tool`, as before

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
