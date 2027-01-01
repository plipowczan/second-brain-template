## MODIFIED Requirements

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
