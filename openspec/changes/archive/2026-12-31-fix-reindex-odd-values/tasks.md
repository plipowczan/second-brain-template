# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: there is one decision, what the entry shows for a value that is not text.
`proposal.md` states it.

## 1. The index builder

- [x] 1.1 Tests (`test_build_indexes.py`), failing before 1.2: a number, a date, true, a list
      and a mapping in `title`, `type` and `tags`; an integer too long to write out; two halves
      of a character, and a half on its own, in every key; a half in a file name; a missing
      `content/_indexes`; a folder without `content/`; a build that stops leaves the old
      indexes as they were.
- [x] 1.2 `build_indexes.py`: `as_text` for every value of a frontmatter and every path, one
      tag from a value that is no list, and the three files written at the end.

## 2. CHANGELOG and checks

- [x] 2.1 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 2.2 Both test suites pass; `openspec validate fix-reindex-odd-values --strict` passes;
      `build_indexes.py` from the repository root changes nothing in `content/_indexes` but
      `updated:` lines.
