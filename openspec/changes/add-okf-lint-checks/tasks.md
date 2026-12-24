# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are small and stated in `proposal.md` (what reads as YAML,
what breaches the layout, why the operation log needs no exception).

## 1. The scanner

- [x] 1.1 Tests (`test_lint_scan.py`): each of the three defects is named, with its line or
      reason; valid headers, a nested key repeated in another mapping and an empty header
      give nothing; a correct `index.md` and `log.md` give no finding at all, and each
      breach of the layout is named; the log that `oplog.py` writes gives none; without
      PyYAML the two YAML classes are in `not_checked`.
- [x] 1.2 `lint_scan.py`: `invalid_yaml`, `duplicate_key`, `reserved_name`, `not_checked`.

## 2. The hook

- [x] 2.1 Tests: `tests/run_tests.py` commits a note without a `type` with the hook on and
      is blocked; a note with a new class of finding is not; `test_note_types.py` counts
      `missing_type` among the blocking classes.
- [x] 2.2 `.githooks/pre-commit`: block on `missing_type`, and say so.

## 3. The skill, CHANGELOG and checks

- [x] 3.1 `SKILL.md`: classes 14 to 16, a next step for each, `not_checked`, "Fix first".
- [x] 3.2 `CHANGELOG.md`: entries that say what an existing base has to do.
- [x] 3.3 Both test suites pass; `openspec validate add-okf-lint-checks --strict` passes.
