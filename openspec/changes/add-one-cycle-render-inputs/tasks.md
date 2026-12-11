# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

Each behaviour gets its test first, and the test fails before the code exists. All test
files are in `.claude/skills/brain-upgrade/scripts/` unless named otherwise.

## 1. `plan --values` (D1)

- [ ] 1.1 Tests (`test_planner.py`, `ValuesFileTest`): the base is byte-identical after a
      dry run with `--values`; the plan records the values, renders with them (a `null`-hash
      file is a proposal with a payload), is not up to date, and its summary names the keys
      it will save; `plan` refuses a values file inside the base, a file that is not a JSON
      object, and a base with `.kb-onboard.json`, each with nothing changed; a rule that
      ignores `.kb-onboard.json` is warned about when the plan will create the file.
- [ ] 1.2 Test (`test_adopt.py`): an adoption with `--values` records the output hash of a
      file that equals R's rendering with those values, and `apply` saves them.
- [ ] 1.3 `planner.py`: a helper that reads and checks the values file; `plan_rendered`,
      `plan_upgrade` and `plan_adopt` take `values`; the plan's `values`; the up-to-date
      rule; `finish` checks the ignore rule and uncommitted work for a file the plan will
      create; the summary line of the keys to save.
- [ ] 1.4 `upgrade.py`: `--values FILE` on `plan`, passed to the planner; the module
      docstring.

## 2. The decisions' `"take"` (D2)

- [ ] 2.1 Tests (`test_apply.py`, `TakeTest`): a `null`-hash file under `"take"` is written
      with the plan's proposal, the same stamp records its output hash and template hash,
      the commit holds it, and a later template change re-renders it by default; together
      with `--values`, one `apply` saves `.kb-onboard.json` and writes the file, and one
      commit holds both; a hand-edited file, a path outside the plan, a value that is not a
      list, and any path in an adoption each stop `apply` with nothing written; a file
      changed after the dry run and a file with uncommitted work stop it too; a rejected
      plan made with `--values` leaves the base byte-identical.
- [ ] 2.2 Tests (`test_safety.py`): a file behind a link is not `takeable` and the plan
      still completes; a link made after the dry run stops `apply`; a failure late in the
      transaction rolls back the taken file and `.kb-onboard.json`.
- [ ] 2.3 Test (`test_undo.py`): without git, the backup holds the taken file as it was,
      `backup.json` lists it and `.kb-onboard.json`, and `undo` puts the file back and
      deletes `.kb-onboard.json`.
- [ ] 2.4 `planner.py`: `takeable` on each rendered entry; `write_paths` includes it;
      `render_note` for a takeable file.
- [ ] 2.5 `upgrade.py` `cmd_apply`: the render values from one helper (the plan's `values`
      or `.kb-onboard.json`, the decisions' `values` on top); `.kb-onboard.json` written
      from them; `"take"` checked before anything else and written from the verified
      payload, with the stamp entry; the output lists taken files under "wrote".

## 3. `--rerender` and a proposal that can be taken (D3)

- [ ] 3.1 Test (`test_planner.py`): on the source's version with tracked values and a
      `null`-hash `AGENTS.md` that differs from its rendering, the plan is up to date
      without `--rerender` and not up to date with it.
- [ ] 3.2 `planner.py` `plan_upgrade`: the up-to-date rule.

## 4. What the plan says (D4)

- [ ] 4.1 Tests (`test_planner.py`): the warning of a base without `.kb-onboard.json` gives
      the new route (`--values <file>`, outside the base, `"take"`), in an upgrade and in an
      adoption; existing assertions on the old route's words are updated.
- [ ] 4.2 `planner.py` `render_inputs_warning`.

## 5. The skill

- [ ] 5.1 `SKILL.md`: Rules (no exception; values files outside the base), Phase 3 (the
      `--values` line and when to use it), Phase 4 (take after the diff, default no; the
      item for a missing `.kb-onboard.json`), Phase 5 (`"take"` in the decisions;
      `values` add to the plan's), Phase 7 (`.kb-onboard.json` in the commit; `--rerender`
      after an adoption onto the source's version; a plan with nothing taken and nothing
      else pending is rejected).
- [ ] 5.2 `test_skill_path.py` still passes; the `--values` line is checked there if the
      test reads Phase 3's commands.

## 6. End to end, CHANGELOG and checks

- [ ] 6.1 `tests/run_tests.py`: a stamped base without `.kb-onboard.json` whose instruction
      files have `null` output hashes runs `plan --values`, `apply` with `"take"` and
      `commit`: one commit with `.kb-onboard.json` and the taken file; the next dry run is
      up to date; a template change after it re-renders the taken file by default.
- [ ] 6.2 `CHANGELOG.md`: `## [Unreleased]`, `### Added`, one entry: what the route is now,
      what `--values` and `"take"` do, and what an existing base has to do (nothing).
- [ ] 6.3 `python tests/run_tests.py` and `python tests/run_skill_tests.py` pass;
      `openspec validate add-one-cycle-render-inputs --strict` passes.
