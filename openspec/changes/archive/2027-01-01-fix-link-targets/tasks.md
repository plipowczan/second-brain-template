# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are in `proposal.md`.

## 1. A path to a file leads to no note

- [x] 1.1 Tests in brain-lint, brain-reindex and brain-export, failing before 1.2: links into
      `templates/`, `_raw/` and `ATTACHMENTS/` with the name of a note, in every form, and links to a
      note in `AI/templates/`.
- [x] 1.2 `lint_links.py`, `build_indexes.py` and `okf_export.py`: such a link leads to no note, and lint
      checks it as a file. The text of a link is never used as a path on the disk.

## 2. The refactor script

- [x] 2.1 Tests of the relative links of a moved note, failing before 2.2: to a note, a source and a
      picture, to no file, and to one of two notes with the same name.
- [x] 2.2 `refactor.py`: `move` gives such a link the path below `content/`.
- [x] 2.3 Tests of links in other letters, failing before 2.4: in every command, with two notes, with a
      retired one, and in a folder called `templates`.
- [x] 2.4 `refactor.py`: a link that leads to no note in `graph.md` is looked up without regard to case.

## 3. Instructions, CHANGELOG and checks

- [x] 3.1 `SKILL.md` of brain-refactor, brain-lint and brain-reindex.
- [x] 3.2 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 3.3 Checks in `tests/run_tests.py`; both test suites pass;
      `openspec validate fix-link-targets --strict` passes; on random bases no link leads to another
      note than before, a moved note keeps its relative links, and lint finds no new broken link. On
      bases without such links the script gives the same result as in 0.9.1.
