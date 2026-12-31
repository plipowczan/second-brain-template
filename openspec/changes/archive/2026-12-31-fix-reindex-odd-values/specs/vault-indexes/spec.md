## ADDED Requirements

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
