# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are in `proposal.md`.

## 1. The script

- [x] 1.1 Tests of `refactor.py`, failing before 1.2, that rebuild `graph.md` and compare where
      each link leads: `rename` to a name another note has, in both orders, with one of them in
      `content/` itself, and with a retired one; `rename` and `relink` of one of two notes, by
      path and by name; paths that lead to no note; a note that is gone.
- [x] 1.2 `refactor.py`: `leads` finds the note of a link as `graph.md` does, `pick` the note that
      `--old` and `--new` mean; `rename` and `relink` decide by them.
- [x] 1.3 Tests of links in a table and with blanks, failing before 1.4.
- [x] 1.4 `refactor.py`: `rewrite_text` ends the target at `\|` too, and keeps the blanks.
- [x] 1.5 Tests of new names a link cannot hold, in both commands, failing before 1.6.
- [x] 1.6 `refactor.py`: `check_new`.
- [x] 1.7 Checks in `tests/run_tests.py`: a rename to a taken name, a merge of one of two notes and
      a link in a table, each with `graph.md`.

## 2. Instructions, CHANGELOG and checks

- [x] 2.1 `SKILL.md` of brain-refactor, "Rename or move", "When the script refuses" and "Merge B
      into A".
- [x] 2.2 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 2.3 Both test suites pass; `openspec validate fix-refactor-links-lead-elsewhere --strict`
      passes; on random bases every link leads to the note it should in `graph.md`, and where no
      two notes share a name the old and the new `refactor.py` do the same.
