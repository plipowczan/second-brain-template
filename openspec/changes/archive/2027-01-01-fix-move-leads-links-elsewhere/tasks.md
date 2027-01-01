# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are in `proposal.md`.

## 1. The script

- [x] 1.1 Tests of `refactor.py`, failing before 1.2, that rebuild `graph.md` and compare where
      each link leads: `move` of one of two notes, in both orders, into and out of `content/`
      itself, into a folder in a folder, out of `_graveyard/`; folders that are refused; a write
      that fails; folders a link cannot hold, also in `rename`.
- [x] 1.2 `refactor.py`: `place_at` holds what `rename` and `move` share, `move` checks the folder.
- [x] 1.3 Checks in `tests/run_tests.py`: a move of one of two notes, with `graph.md`, and a folder
      that does not exist.
- [x] 1.4 Tests of `links`, failing before 1.5: links in a frontmatter and in a table, a note that is
      not UTF-8, two notes with the name; the same links as `relink` changes.
- [x] 1.5 `refactor.py`: `links`, and a check in `tests/run_tests.py`.

## 2. Instructions, CHANGELOG and checks

- [x] 2.1 `SKILL.md` of brain-refactor: "Rename or move", "When the script refuses",
      "Calibration".
- [x] 2.2 `SKILL.md` of brain-curate: archive in three steps, restore with `move`, the pattern for
      skills; `python dev/build_codex_files.py`.
- [x] 2.3 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 2.4 Both test suites pass; `openspec validate fix-move-leads-links-elsewhere --strict`
      passes; on random bases every link leads to the note it should in `graph.md`.
