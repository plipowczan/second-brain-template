# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions, `:` on every system and how `relink` reads the new name, are in
`proposal.md`.

## 1. The script

- [x] 1.1 Tests of `refactor.py`, failing before 1.2, in a base where the other folders exist:
      `rename` with a drive, a colon, a folder and a folder above, each with `/` and `\`;
      the command, which ends with code 2 and no Python error and makes no file outside
      `content/`.
- [x] 1.2 `refactor.py`: `rename` checks the new name before it looks for the note.
- [x] 1.3 The test of a name the system refuses gets a name that is too long, because the script
      now refuses the one it had.
- [x] 1.4 A check in `tests/run_tests.py` that the command refuses such a name and changes no
      file.
- [x] 1.5 Tests of `relink`, failing before 1.6: one of two notes with its folder, their name
      alone, one of them merged into the other, one in `content/` itself, paths that lead to no
      note, a retired note, the folder of the old note. A test that it takes a colon, which it did
      before. Checks in `tests/run_tests.py` that `graph.md` shows the note that was given.
- [x] 1.6 `refactor.py`: `link_to` finds the target, and `relink` replaces the whole old one.

## 2. Instructions, CHANGELOG and checks

- [x] 2.1 `SKILL.md` of brain-refactor, "When the script refuses" and "Merge B into A".
- [x] 2.2 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 2.3 Both test suites pass; `openspec validate fix-refactor-new-name-path --strict` passes.
