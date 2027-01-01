# okf-export Specification

## Purpose
Defines `/b:export --okf`: a copy of the base, or of chosen folders, in OKF 0.3 for the
owner's own tools. It says which notes are copied and which stay home, how wikilinks and
sources become links and resources, and what is checked before the folder appears.

## Requirements

### Requirement: One option writes an OKF 0.3 folder and leaves the base alone

`/b:export --okf` SHALL write a new folder outside the base with a copy of the notes that
conforms to OKF 0.3 (§11.1): of the whole base, or of the folders the owner names. It SHALL
NOT create, change or delete any file in the base.

#### Scenario: Whole base
- **WHEN** the owner runs `/b:export --okf` and confirms
- **THEN** a new folder next to the base holds a copy of every note that is not left out, and every file of the base has the same bytes as before

#### Scenario: One folder
- **WHEN** the owner runs `/b:export --okf TOPIC`
- **THEN** the copy holds only notes from `TOPIC` and the folders below it

#### Scenario: A name that is no folder
- **WHEN** the owner names a tag, a note or a folder without notes
- **THEN** nothing is written, and the message says that only folders with notes can be named

#### Scenario: Without the option
- **WHEN** the owner runs `/b:export [[Note]]`, with or without `--public`
- **THEN** the result is the same zip bundle as before this change

### Requirement: The copy says that it is for its owner

The question before the export, the closing message and the `index.md` at the top of the copy
SHALL say that the copy is for the owner's own tools, that titles and text of the notes are
in it unchanged, and that it is not to be sent on. `--public` together with `--okf` SHALL be
refused with the reason.

#### Scenario: With --public
- **WHEN** the owner runs `/b:export --public --okf`
- **THEN** nothing is written, and the message says that this version has no privacy layer for OKF and that `--public` alone still makes a redacted zip

### Requirement: Only notes are copied

The copy SHALL hold only files that `graph.md` takes for notes, so nothing from `_raw`,
`_indexes`, `_outputs`, `_graveyard` or `templates`, no `_privacy*` file and no attachment.
Such files SHALL NOT be listed in the report.

#### Scenario: Infrastructure
- **WHEN** the base has files in `_raw/`, `_outputs/` and `templates/`, and `_privacy.md`
- **THEN** none of them is in the copy, and the report does not list them

### Requirement: Notes the owner holds back stay out

Without a question, the script SHALL leave out notes in a folder named `private` or
`templates` or starting with `_` or `.`; notes marked `draft` or `private` with anything but
no, or `publish` with no; notes named `index.md` or `log.md`; and notes that are, or lie in a
folder that is, a symbolic link or a Windows junction. Letter case and quotes SHALL NOT matter.
The report SHALL list each such note with its reason.

#### Scenario: Marks in other spellings
- **WHEN** three notes have `Draft: "TRUE"`, `private: yes` and `publish: 'False'`
- **THEN** none of them is in the copy, and the report lists each with its mark

#### Scenario: Private folder in capitals
- **WHEN** a note lies in `TOPIC/PRIVATE/`
- **THEN** it is not in the copy, and the report gives the reason `private folder`

#### Scenario: Symbolic link
- **WHEN** a note in `TOPIC/` is a symbolic link to a note in `TOPIC/private/` or outside the base, or lies below a junction in `TOPIC/`
- **THEN** it is not in the copy, and the report gives the reason `symbolic link`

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

### Requirement: A wikilink to a note in the copy becomes a link

Outside code, a `[[…]]` or `![[…]]` that names a note in the copy SHALL become a Markdown link
with a relative, percent-encoded target. Its text SHALL be the alias, else the note's name,
else `Name > Heading`; the heading SHALL NOT be part of the target. A name SHALL mean the note
that `graph.md` shows for it or, when it shows none, the note whose name differs only by
letter case. A path into a folder whose files are no notes, such as `templates/` or `_raw/`, SHALL
mean no note, in a header too.

#### Scenario: Space, Polish letter and alias
- **WHEN** a note in `A/` has `[[Źródła wiedzy|sources]]` and that note lies in `B/`
- **THEN** the copy has `[sources](../B/%C5%B9r%C3%B3d%C5%82a%20wiedzy.md)`

#### Scenario: Link in a table
- **WHEN** a table cell has `[[Note\|alias]]`
- **THEN** the cell has one link with the text `alias`, and the table keeps its columns

#### Scenario: Two notes of one name
- **WHEN** a link names two notes in different folders and only the second is in the copy
- **THEN** the link means the one that `graph.md` shows, and becomes text because that note is not in the copy

#### Scenario: A template with the name of a note
- **WHEN** a note has `[[templates/plant]]`, and the copy has a note `plant`
- **THEN** the copy has the text `plant`, and the report counts the link under `file`

#### Scenario: A source with the name of its note
- **WHEN** the note `Mint` has `source: "[[_raw/processed/Mint]]"`
- **THEN** its source in the copy is a text, and not the address of the note itself

#### Scenario: A relative link and two notes with the name
- **WHEN** `content/A/Sage.md` and `content/HERBS/Sage.md` are in the copy, and the note `HERBS/Mint` has `source: "[[./Sage]]"` and the link `[[../A/Sage]]`
- **THEN** its source is `/HERBS/Sage.md`, and the link leads to `A/Sage.md`

### Requirement: Any other wikilink becomes its visible text

A wikilink outside code that does not lead to a note in the copy SHALL become its visible
text, whatever the reason: no note has that name, the note is not in the copy, it names a
heading of the same note, or a file. An embedded file SHALL become its file name, and no file
other than notes SHALL be copied. The report SHALL count these links by reason.

#### Scenario: Missing note
- **WHEN** a note has `[[Not written yet]]` and no such note exists
- **THEN** the copy has the text `Not written yet`, and the report counts it under `no_such_note`

#### Scenario: Embedded image
- **WHEN** a note has `![[shot 1.png|300]]`
- **THEN** the copy has the text `shot 1.png`, the image is not in the copy, and the report counts it under `file`

### Requirement: Code and ordinary links stay as written

A `[[…]]` in a fenced block (with backticks or tildes, also in a quote) or in a code span
SHALL stay as it is. An ordinary link `[text](target)` and a reference definition
`[x]: target` SHALL stay as they are; the report SHALL count those that point to a local file.

#### Scenario: Tilde fence
- **WHEN** a note shows `[[Example]]` between two `~~~` lines
- **THEN** the copy has the same lines, and the export passes its checks

#### Scenario: Citation in brackets
- **WHEN** a note has `[[1]](https://example.org/a)`
- **THEN** the copy has the same text, because it is a Markdown link already

### Requirement: Every source has a resource

`source` and `sources` SHALL become one `sources` list in which every entry has a `resource`:
a web address as it is; a note in the copy as its path from the top with a leading `/`; any
other file or note of the base as a description with its path; other text as a description. A
description SHALL NOT be readable as a path.

#### Scenario: Raw source and web address
- **WHEN** a note has `sources:` with `_raw/processed/2026-05-03_article.md` and `https://example.org/a`
- **THEN** the first `resource` is `file of the base, not in this copy: _raw/processed/2026-05-03_article.md`, and the second is the address

### Requirement: The rest of the header is copied

`summary` SHALL become `description` unless the note already has one. Every other line of the
header SHALL keep its bytes. The script SHALL NOT write `generated` or `verified`, and SHALL
NOT write an empty header.

#### Scenario: Comment behind a value
- **WHEN** a note has `mastery: practiced  # since May`
- **THEN** the copied header has the same line

### Requirement: Every folder has an index

Every folder of the copy SHALL have an `index.md` that lists its subfolders and its notes
under headings, a note with its description. Only the one at the top SHALL have a header,
with `okf_version: "0.3"`, `title` and `description`.

#### Scenario: Reader starts at the top
- **WHEN** a reader follows links from the top `index.md` only through index files
- **THEN** it reaches every note of the copy

### Requirement: A preview writes nothing and says what the export will do

`--preview` SHALL write no file and SHALL give the folders with their number of notes, the
notes left out with the reason, the links and sources by kind, how many links to notes a
reader of plain Markdown links sees before and after, and the target. The export SHALL give
its report under the same names. The skill SHALL ask the owner one question, based on the
preview.

#### Scenario: Preview, then export
- **WHEN** the owner runs the preview and then the export, and no note changed in between
- **THEN** both give the same numbers under the same names, and only the export left a folder

### Requirement: The folder appears only when the checks pass

The copy SHALL get its final name only after it was read back from disk and checked: every
header and `index.md` conforms to OKF 0.3 (§11.1), no wikilink stands outside code, and every
link and source path the script wrote leads to a file in the copy. When a check fails, an
error occurs or the owner interrupts, the script SHALL remove what it built and exit with a
code other than 0; when it cannot remove it, it SHALL name the folder that is left.

#### Scenario: A check fails
- **WHEN** the finished copy has a link to a file that is not there
- **THEN** no folder with the final name exists, the temporary one is gone, and the report names the file and the link

#### Scenario: Ctrl+C
- **WHEN** the owner interrupts the export while it writes
- **THEN** neither the final nor the temporary folder exists

### Requirement: An export never mixes with what is already there

The script SHALL refuse a target that exists and a target inside the base, and SHALL write
nothing then.

#### Scenario: Target exists
- **WHEN** the target folder exists, empty or not
- **THEN** nothing is written, and the message names a free name

#### Scenario: Target inside the base
- **WHEN** the owner names a folder inside the base
- **THEN** nothing is written, and the message says why

### Requirement: A header that cannot be read keeps only its own note out

Reading a header SHALL NOT end the export, however deep the header is nested: a note whose
header cannot be read SHALL be left out with the reason `header`, and the export SHALL go on
with the other notes.

#### Scenario: Header nested a few hundred levels deep
- **WHEN** a note's header has a value 360 lists deep, written in braces, with an alias or above an indented `---` line
- **THEN** the export finishes, the note is not in the copy, the report gives the reason `header` with a detail, and the other notes are exported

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
