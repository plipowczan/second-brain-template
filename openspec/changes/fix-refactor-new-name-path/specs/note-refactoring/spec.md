## ADDED Requirements

### Requirement: The new name is a name, not a path

`refactor.py rename` SHALL refuse a new name that holds `/`, `\` or `:`, and `refactor.py relink`
one that holds `/` or `\`. They SHALL do so on every system, whichever of these the system reads
as part of a path. They SHALL then change nothing, exit with code 2, and print the new name and
each such character it holds. `relink` SHALL take a new name with `:`.

#### Scenario: A letter and a colon
- **WHEN** `content/AI/Old.md` is renamed to `C: notes`
- **THEN** the script exits with code 2 and prints `the new name "C: notes" holds :`, every note is byte for byte as before, and no file is made outside `content/`

#### Scenario: A colon where the system allows it
- **WHEN** a note is renamed to `Book: part` on Linux
- **THEN** the script exits with code 2 and no file is changed

#### Scenario: A folder that exists
- **WHEN** `content/AI/Sub/` exists and `content/AI/Old.md` is renamed to `Sub/New` or to `Sub\New`
- **THEN** the script exits with code 2 and `Old.md` stays in `content/AI/`

#### Scenario: Relink to a name with a folder
- **WHEN** a note has the link `[[AI/Old]]` and `relink` gets the new name `DEV/New`
- **THEN** the script exits with code 2 and the link is `[[AI/Old]]`

#### Scenario: Relink to a note with a colon
- **WHEN** `relink` gets the new name `Book: part`
- **THEN** `[[Old]]` becomes `[[Book: part]]`
