# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: there is one decision, to refuse and not to skip. `proposal.md` states it.

## 1. The scripts

- [x] 1.1 Tests of `refactor.py`, failing before 1.2, that compare every file as bytes: notes
      in cp1250, in UTF-16 and with one bad byte, in `rename` and `relink`; the renamed note
      itself; a note the system does not open; a file name the terminal cannot show; a refused
      name, a locked note, a write that stops half-way, an interrupt, a note and a file name
      that cannot be put back; a note an editor saves before the write and before the undo; a
      file name that is no valid text; line ends of each kind.
- [x] 1.2 `refactor.py`: `plan` reads and computes, `apply` writes and undoes.
- [x] 1.3 Tests of `gaps.py`, then the key `unreadable`.
- [x] 1.4 A check in `tests/run_tests.py` that the command refuses, names the note and changes
      no file.

## 2. Instructions, CHANGELOG and checks

- [x] 2.1 `SKILL.md` of brain-refactor (what to do after a refusal; the pattern of
      `CONTRIBUTING.md`) and of brain-gaps; the Codex stub.
- [x] 2.2 `CHANGELOG.md`: entries under `Fixed` that say what an existing base has to do.
- [x] 2.3 Both test suites pass; `openspec validate fix-refactor-half-done --strict` passes; on
      random bases of UTF-8 notes the old and the new `refactor.py` print the same and change
      the same links.
