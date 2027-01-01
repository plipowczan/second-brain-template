# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are in `proposal.md`.

## 1. The script

- [x] 1.1 Tests of links into `templates/`, `_raw/`, `_outputs/` and `ATTACHMENTS/`, failing before
      1.2: with the new name of a note, its old one, and that of a note that is merged or gone.
- [x] 1.2 `refactor.py`: `rewrite_text` passes over such a link (`to_a_file`).
- [x] 1.3 Tests of `relink` for a retired note, failing before 1.4: with other retired notes of the
      name, and with one in use, also as the target. And without links that may mean it.
- [x] 1.4 `refactor.py`: `relink` changes these links or refuses.
- [x] 1.5 Checks in `tests/run_tests.py`: a link to a template, and a refusal.

## 2. Instructions, CHANGELOG and checks

- [x] 2.1 `SKILL.md` of brain-refactor, "Rename or move", "When the script refuses" and "After
      every operation".
- [x] 2.2 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 2.3 Both test suites pass; `openspec validate fix-refactor-links-outside-the-notes --strict`
      passes; on random bases, with files in these folders and notes retired before their links were
      changed, every link leads to the note it should.

Archive `fix-refactor-links-lead-elsewhere` before this change.
