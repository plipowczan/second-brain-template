# Tasks

The rules of `CONTRIBUTING.md` apply: groups 1-5 change behaviour and land in one commit
together with the `CHANGELOG.md` entry of 6.2 under `## [Unreleased]`;
`python tests/run_tests.py` and `python tests/run_skill_tests.py` pass. Public repository:
no names, paths or numbers of any real base in files, commits or the pull request. No
release: the manifest version and `known-hashes.json` stay as they are.

Each behaviour gets its test first, and the test fails before the code exists. Test files
are in `.claude/skills/brain-upgrade/scripts/` unless named otherwise. Scenario names are
those of the spec deltas.

## 1. `plan --values` and the values `apply` saves (D1)

- [x] 1.1 Tests (`test_planner.py`, `ValuesFileTest`):
  - [x] 1.1.1 "Values passed with --values": on the source's version the base is
        byte-identical after the dry run, the plan records and shows the values, a
        `null`-hash file is a proposal with a payload, and the plan is pending.
  - [x] 1.1.2 "Values file inside the base", "Values file without a JSON object" (a list,
        bad JSON, an empty file, a missing file, `{}`), "Base that already has .kb-onboard.json",
        "Tracked .kb-onboard.json deleted from the working tree": each refused, nothing
        changed; a byte-order mark is accepted.
  - [x] 1.1.3 ".gitignore line that ignores .kb-onboard.json": the plan names the line.
  - [x] 1.1.4 "Values that do not reproduce an untouched file": the plan warns.
- [x] 1.2 Tests (`test_apply.py`, `TakeTest`): "Values passed with --values" and "Values
      passed on the source's version" (`apply` without a take saves the values, `commit`
      adds them, the next dry run is up to date); "Rejected plan"; "Values in the decisions
      with --values" (a changed key refused, also without `--values` when a file is taken).
- [x] 1.3 Tests (`test_adopt.py`): "Values passed to an adoption" (the stamp records the
      output hash, the base is byte-identical after the dry run, `apply` saves the values);
      "Keys of both releases".
- [x] 1.4 `planner.py`: a helper reads and checks the values file; `plan_rendered`,
      `plan_upgrade` and `plan_adopt` take `values`, and an adoption lists the keys of
      both releases; the plan stores `values`, and the up-to-date rule treats unsaved
      values as pending; `finish` names a `.gitignore` line for a file `apply` will create;
      the summary shows the values; the check that the values reproduce an untouched file.
- [x] 1.5 `upgrade.py`: `--values <file>` on `plan`, passed to the planner; `cmd_apply`
      renders and saves with the plan's `values` (else `.kb-onboard.json`) and refuses
      decisions' `"values"` that change a key; the module docstring.

## 2. The decisions' `"take"` (D2)

- [x] 2.1 Tests (`test_apply.py`, `TakeTest`):
  - [x] 2.1.1 "Proposal taken in the decisions": written from the payload, listed under
        "wrote", recorded in the stamp, committed, re-rendered by default after a later
        template change; the summary line says how to take it; not taken, the file stays.
  - [x] 2.1.2 "One cycle for a base without render inputs": one `apply`, one commit with
        `.kb-onboard.json`, the file and the stamp; a clean status; the next dry run is up
        to date.
  - [x] 2.1.3 Refusals with nothing written: "Hand-edited file under "take"", "Path outside
        the plan under "take"" (and a value that is not a list, and a path named twice),
        "File without a full rendering under "take"", "File changed after the dry run", a
        `.kb-onboard.json` created after the dry run, "Uncommitted work in a file under
        "take"".
  - [x] 2.1.4 "Proposal of content/WRITING_STYLE.md taken".
- [x] 2.2 Tests (`test_planner.py`): "File that git does not track" (an ignored
      `AGENTS.md` cannot be taken, and the summary says why).
- [x] 2.3 Tests (`test_safety.py`): "Instruction file behind a link" (a link at the dry
      run: the plan completes, a take is refused; a link made after the dry run stops
      `apply`); a failure at any step of a transaction that takes a file and saves values
      rolls both back.
- [x] 2.4 Test (`test_undo.py`): "Proposal taken without git" and "Values saved without
      git": the backup holds the taken file as it was, `backup.json` lists it and
      `.kb-onboard.json`, and `undo` puts the file back and deletes `.kb-onboard.json`.
- [x] 2.5 Test (`test_adopt.py`): "Take in an adoption", with `--rerender` named when R is
      the source's version.
- [x] 2.6 `planner.py`: the plan marks each entry that can be taken (`takeable`, and
      `untracked` for a file git does not track); `write_paths` includes it; `render_note`
      says how to take it, or why not.
- [x] 2.7 `upgrade.py` `cmd_apply`: `"take"` checked before anything is written (a list,
      no path twice, an instruction file of the plan, takeable, tracked) and written from
      the payload checked against the plan's hash, with the stamp entry.

## 3. `--rerender` and a proposal that can be taken (D3)

- [x] 3.1 Tests (`test_planner.py`, `test_apply.py`): "Refresh requested on the source's
      version": without `--rerender` the plan is up to date, names the file with the
      advice, and `apply` refuses a take; with `--rerender` the plan is pending
      (`take_only`), `apply` with nothing taken writes nothing, and `apply` with the take
      writes the file.
- [x] 3.2 `planner.py` `plan_upgrade`: a plan made with `--rerender` is pending while an
      entry can be taken; `take_only`; an up-to-date plan names each file that can be
      taken. `upgrade.py` `cmd_apply`: a take on an up-to-date plan is refused, and a
      `take_only` plan with nothing taken writes nothing.

## 4. What the plan says (D4)

- [x] 4.1 Tests (`test_planner.py`, `test_adopt.py`): the warning of a base without
      `.kb-onboard.json` gives the new route (`--values <file>`, outside the base, not into
      the base first, `"take"`, a hand merge and its cost), in an upgrade and in an
      adoption, with `--rerender` when the adoption is onto the source's version; existing
      assertions on the old route's words are updated.
- [x] 4.2 `planner.py` `render_inputs_warning` gives the route of D4.

## 5. The skill

- [x] 5.1 `SKILL.md`: Rules (no exception; values files outside the base), Phase 3 (the
      dry run with `--values <file>`, in prose, and when to use it; complete the values
      file when a key is still missing), Phase 4 (take after the diff, default no; the item
      for a missing `.kb-onboard.json`; no hand copy, a hand merge and its cost), Phase 5
      (`"take"` in the decisions; `"values"` only add keys), Phase 7 (`.kb-onboard.json` in
      the commit; plan again with `--rerender` when a plan says so).
- [x] 5.2 `test_skill_path.py` passes unchanged: it reads Phase 3's command lines and
      expects exactly the adoption and upgrade lines, which is why the `--values` dry run
      is described in prose.

## 6. End to end, CHANGELOG and checks

- [x] 6.1 `tests/run_tests.py`: a stamped base without `.kb-onboard.json` whose instruction
      files have `null` output hashes runs `plan --values`, `apply` with `"take"` and
      `commit`: one commit with `.kb-onboard.json` and the taken file; the next dry run is
      up to date; a template change after it re-renders the taken file by default.
- [x] 6.2 `CHANGELOG.md`: `## [Unreleased]`, `### Added`, one entry: what the route is now,
      what `--values` and `"take"` do, and what an existing base has to do (nothing).
- [x] 6.3 `python tests/run_tests.py` and `python tests/run_skill_tests.py` pass;
      `openspec validate add-one-cycle-render-inputs --strict` passes.
