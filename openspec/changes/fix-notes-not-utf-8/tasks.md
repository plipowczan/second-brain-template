# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: there is one decision, not to guess the encoding. `proposal.md` states it.

## 1. The scripts

- [x] 1.1 Tests, failing before 1.2, on notes in cp1250, in UTF-16 and with one bad byte: the
      indexes, the graph and what `build_indexes.py` prints, also with a file name the terminal
      cannot show; the class `unreadable` with its line for each kind of line break; the
      findings of the other notes; `note_types.py init`; links to and from such a note; the
      metrics.
- [x] 1.2 `build_indexes.py`, `lint_scan.py`, `lint_links.py` and `metrics.py`.

## 2. The hook

- [x] 2.1 A check in `tests/run_tests.py` that the hook blocks such a note and names it; then
      `.githooks/pre-commit`.

## 3. Instructions, CHANGELOG and checks

- [x] 3.1 `SKILL.md` of brain-reindex, brain-lint and brain-review, and `okf.md`: what to tell
      the user, and not to guess the encoding.
- [x] 3.2 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 3.3 Both test suites pass; `openspec validate fix-notes-not-utf-8 --strict` passes; on a
      base in which every note is UTF-8 the old and the new scripts give the same output but for
      the new key.
