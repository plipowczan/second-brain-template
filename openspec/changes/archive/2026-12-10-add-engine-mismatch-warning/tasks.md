# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are small and stated in `proposal.md` (the fixed list of
engine files, no new plan key, the skill files not compared).

## 1. The check in `plan`

- [x] 1.1 Tests (`test_safety.py`, `EngineCheckTest`): the source's own engine gives no
      warning; a CRLF copy matches; a changed `planner.py` and a missing `sources.py` are
      named, and the rest of the plan equals the one the matching engine makes; a source
      without an engine is said so, also on an up-to-date plan, before "Up to date"; a tag
      moved after `fetch` names the file that differs; `ENGINE_FILES` is every module of
      the scripts folder except the tests and `fixtures.py`.
- [x] 1.2 `upgrade.py`: `ENGINE_DIR`, `ENGINE_FILES`, `engine_warning`, called in
      `cmd_plan` after the plan is built and before it is written; `cmd_fetch` builds its
      engine path from `ENGINE_DIR`; the module docstring says what `plan` warns about.
- [x] 1.3 Test (`test_adopt.py`): an adoption compares the engine with the source, not
      with release R, and its plan equals the one made with nothing to compare.

## 2. The skill

- [x] 2.1 `SKILL.md` Phase 3: what the warning means, plan again with `ENGINE` from
      Phase 1, and if it stays, show it to the owner first among the Phase 4 warnings
      (no stop). Phase 4: the warning is in the list the owner is shown.

## 3. CHANGELOG and checks

- [x] 3.1 `CHANGELOG.md`: `## [Unreleased]`, `### Added`, one entry that says what the
      warning means and what an existing base has to do (nothing).
- [x] 3.2 `python tests/run_tests.py` and `python tests/run_skill_tests.py` pass;
      `openspec validate add-engine-mismatch-warning --strict` passes.
