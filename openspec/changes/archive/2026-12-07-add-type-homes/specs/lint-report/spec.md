## ADDED Requirements

### Requirement: A note outside its type's folders is a warning

The scanner SHALL list in a warning class `outside_type_folder` every note of a declared
type that accepts at least one folder and lies in a topic outside all of them, naming the
note, its type, its folder and the accepted folders. The class SHALL be in `warnings`,
SHALL stay empty when the types come from a fallback, and the pre-commit hook SHALL stay
unchanged. Lint SHALL NOT move a note.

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
