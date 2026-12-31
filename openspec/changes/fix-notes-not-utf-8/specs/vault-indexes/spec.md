## ADDED Requirements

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
