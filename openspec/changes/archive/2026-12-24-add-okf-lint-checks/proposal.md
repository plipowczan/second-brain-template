# Proposal

## Why

`README.md` says a base is portable because its notes are plain markdown with `type`
frontmatter, the OKF minimum. OKF 0.3 makes two conditions of a conformant bundle (§11.1):
every frontmatter block reads as a YAML mapping, and every `index.md` and `log.md` has the
layout of §8 and §9. It also rules out duplicate keys (§4). Lint checks none of the three:

- **Frontmatter that YAML cannot read** (`title: Talk: part two`). The scanner has a
  lenient reader of its own, so the note looks fine, while `build_indexes.py`, which uses
  PyYAML, drops the whole header and indexes the note as untyped.
- **A key written twice.** Some readers keep the last value without a word, others reject
  the header. The owner sees neither.
- **A note named `index.md` or `log.md`.** An OKF reader never treats such a file as a
  note, whatever its frontmatter says, so its content is lost to that reader.

There is also a hole in the optional pre-commit hook. It blocks a note without
frontmatter, and a note that lacks a field its type requires, but a note without a `type`
has no type to look the fields up for, so it passes, although every note must have one.

## What Changes

- **Three new issue classes in `lint_scan.py`**: `invalid_yaml` (with the line and the
  parser's own words), `duplicate_key` (with the key and its lines, at any level of the
  header) and `reserved_name` (with what differs from the layout). They are issues, not
  warnings: each is a defect with a fix.
- **An `index.md` or `log.md` that has the OKF layout is not checked as a note.** A `log.md`
  must have no frontmatter, so today a correct one is reported for lacking it and blocks
  the hook. Without this, the fix lint proposes would lead to another finding.
- **`not_checked`, a new field of the scanner's output**: the classes this run could not
  check because PyYAML is missing. A check that was skipped must not read as passed.
- **The pre-commit hook also blocks `missing_type`.** The three new classes do not block.
- **brain-lint** describes the classes, their next steps and `not_checked`.

Decisions taken here, each the smaller choice:

- **"Reads as YAML" means that PyYAML loads it.** The template's index builder reads notes
  with it, so what it refuses is lost there. PyYAML is a little stricter than YAML 1.2, the
  version OKF names: it also refuses a tab after the colon, a date that does not exist and
  an unfilled `{{date: …}}`. All three are worth fixing in a note.
- **Only a clear breach of the layout counts.** For `index.md`: frontmatter outside the
  root of `content/`, or no list of `[title](path)` links under a heading. For `log.md`:
  frontmatter, a second-level heading that is not a `YYYY-MM-DD` date, no dated heading, no
  list entry under one, or dates that are not newest first. Prose next to the entries is
  accepted.
- **The template's own operation log needs no exception.** `content/_outputs/log.md` is a
  table, not an OKF log, but the scanner has never entered `_outputs/`. A test holds that.

Non-goals:

- An OKF export, a rename of the operation log, or links other than wikilinks.
- A change to a note. Lint reports, the owner decides.
- Treating a correct `index.md` or `log.md` apart in the indexes or in `lint_links.py`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `lint-report`: three new issue classes, the classes that could not be checked, reserved
  files with the OKF layout, and a hook that blocks a note without a type.

## Impact

- `.claude/skills/brain-lint/scripts/lint_scan.py`, its tests, `test_note_types.py`;
  `.claude/skills/brain-lint/SKILL.md`; `.githooks/pre-commit`; `tests/run_tests.py`.
- `CHANGELOG.md`: entries under `[Unreleased]`.
- A base that has the hook on and a note without a `type` cannot commit after the upgrade
  until the note gets one. The changelog says how to find such notes first.
- No new dependency, placeholder or manifest class; no release.
