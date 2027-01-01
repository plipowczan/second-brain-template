# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are in `proposal.md`.

## 1. The indexes and the export

- [x] 1.1 Tests in brain-reindex and brain-export, failing before 1.2: relative links to one of two
      notes with the same name, in both directions, in the text and in `source:`.
- [x] 1.2 `build_indexes.py` and `okf_export.py`: the path is read from the folder of the note.

## 2. The refactor script

- [x] 2.1 Tests, failing before 2.2: rename, merge, move and the list with two such notes; a note that
      gets a path a link already names; a retired note, merged or brought back; letter case.
- [x] 2.2 `refactor.py`: the same rule, and a link is compared by the note it leads to afterwards.

## 3. Instructions, CHANGELOG and checks

- [x] 3.1 `SKILL.md` of brain-refactor and brain-reindex.
- [x] 3.2 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 3.3 Checks in `tests/run_tests.py`; both test suites pass;
      `openspec validate fix-relative-links --strict` passes; on random bases no link leads to another
      note than before, and every difference from `main` comes from a relative link with the path of a
      note: another one than its name gave, or, in a merge of a retired note, the one it gave, or a
      link of a note that came back from `_graveyard/`. Such a note has the links it had before.
