# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are in `proposal.md`.

## 1. The script

- [x] 1.1 Tests of links into `templates/`, `_raw/`, `_outputs/` and `ATTACHMENTS/`, failing before
      1.2: with the new name of a note, its old one, and that of a note that is merged or gone. And
      of links to a note in `AI/templates/`, in every command, and when the note with the link moves.
- [x] 1.2 `refactor.py`: `names` tells what such a link names, and every command passes over one that
      names no note. `move` keeps the links of the moved note, which start at its folder. The text of
      a link is never used as a path on the disk.
- [x] 1.3 Tests of `relink` for a retired note, failing before 1.4: with other retired notes of the
      name, each merged into another note, and with one in use, also as the target.
- [x] 1.4 `refactor.py`: `relink` changes the links with the path of that note, and refuses when a
      link may mean another one.
- [x] 1.5 Checks in `tests/run_tests.py`: a link to a template, and a refusal.

## 2. Instructions, CHANGELOG and checks

- [x] 2.1 `SKILL.md` of brain-refactor, "Rename or move", "When the script refuses" and "After
      every operation".
- [x] 2.2 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 2.3 Both test suites pass; `openspec validate fix-refactor-links-outside-the-notes --strict`
      passes; on random bases, with files and notes in folders with these names, and with notes
      retired before their links were changed, every link leads to the note it should.
