## ADDED Requirements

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
