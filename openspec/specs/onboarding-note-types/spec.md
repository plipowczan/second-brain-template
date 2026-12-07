# onboarding-note-types Specification

## Purpose
Defines how the note types the owner chose at onboarding count as valid, without turning
the template's `schema.yml` into an edited file.

## Requirements

### Requirement: Lint accepts the note types chosen at onboarding

`lint_scan.py` SHALL take the valid types and their required fields from `schema.yml`
when it is marked `format: 2`, and SHALL then not read `NOTE_TYPES`. Without that mark it
SHALL accept, besides the keys of `schema.yml`, every type in `NOTE_TYPES` of
`.kb-onboard.json` (a `|`-separated list), without required fields, and a missing or
unreadable `.kb-onboard.json` SHALL change nothing. A `bad_type` finding SHALL say that
declaring the type in `schema.yml` makes it valid.

#### Scenario: Owner's own type
- **WHEN** `.kb-onboard.json` lists `recipe-note` and a `schema.yml` without `format: 2` does not
- **THEN** a note with `type: recipe-note` gets no `bad_type` and no `schema_violation` finding

#### Scenario: Type in neither file
- **WHEN** a note has a type listed neither in `schema.yml` nor in `NOTE_TYPES`
- **THEN** it is reported as `bad_type`, as before

#### Scenario: Declared base
- **WHEN** `schema.yml` is marked `format: 2` and does not declare `recipe-note`, while `NOTE_TYPES` lists it
- **THEN** a note with `type: recipe-note` is reported as `bad_type`

### Requirement: Onboarding lets the owner shape the declaration

brain-onboard SHALL show the template's declared types with their templates, folders and
required fields, and SHALL let the owner remove types, add types of their own (a
template or none, a folder or none, `required: [title, date, type]`) and change or clear
a type's folders. It SHALL write the answers into the clone's `schema.yml` and fix every
problem `note_types.py show` reports before it goes on.

#### Scenario: Own type with a template
- **WHEN** the owner adds `recipe-note`, picks `basic_notes.md` as its template and `RECIPES` as its folder
- **THEN** `schema.yml` declares `recipe-note` with `required: [title, date, type]` and `basic_notes.md: RECIPES`, and `show` reports no problem

### Requirement: Templates and declaration agree after onboarding

After onboarding, `content/templates/` SHALL hold no template the declaration does not
name, and the declaration SHALL name no template onboarding deleted.

#### Scenario: Dropped type
- **WHEN** the owner removes `book-note`
- **THEN** `schema.yml` no longer declares it and `content/templates/book.md` is deleted

### Requirement: Onboarding leaves one list of types

Onboarding SHALL NOT write `NOTE_TYPES`, and the rendered `AGENTS.md` SHALL point to
`schema.yml` instead of listing types or subfolders.

#### Scenario: No second list
- **WHEN** onboarding has finished
- **THEN** `.kb-onboard.json` has no `NOTE_TYPES` key and `AGENTS.md` names `schema.yml` as the place where types are declared
