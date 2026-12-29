# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are small and stated in `proposal.md` (iterative walks, a
fixed limit rather than a caught error, counted with aliases followed, checked last).

## 1. The reader

- [x] 1.1 Tests (`test_okf_export.py`), failing before 1.2: an export with one ordinary note
      and headers 100, 250, 360, 450 and 2000 levels deep, written as a block, in braces,
      with an alias and with an indented `---`, plus one that is 101 deep only through an
      alias, finishes, copies the ordinary note and keeps each deep one home with the reason
      `header`; headers 100 levels deep in braces and with an alias are copied; each walk
      answers on nodes 5000 levels deep.
- [x] 1.2 `okf_export.py`: `repeated_key`, `in_itself` and `in_written_value` without
      recursion; `too_deep` and `MAX_NESTING`, checked last in `read_header`.
- [x] 1.3 Old and new `read_header` give the same verdict and detail for 30,000 generated
      shallow headers (keys twice, anchors, aliases, values that hold themselves, indented
      `---`, braces); scratch only, not committed.

## 2. CHANGELOG and checks

- [x] 2.1 `CHANGELOG.md`: the entry of `/b:export --okf` says that a note whose header cannot
      be read, however deep, stays home alone.
- [x] 2.2 Both test suites pass; `openspec validate fix-deep-okf-headers --strict` passes.
