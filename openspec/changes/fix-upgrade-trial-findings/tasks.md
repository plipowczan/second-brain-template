# Tasks

The design is not accepted yet. The maintainer allowed the code to go into a draft pull
request before that; the open questions are in `design.md` (Q1, Q2) and the review record
is in `review/`.

The rules of `CONTRIBUTING.md` apply: every commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass; commit by path, never `git add -A`. Public
repository: no names, paths or figures of any real base in files, commits or the pull
request. Each fix starts with a test that fails before it.

## 1. A clone runs the engine of its tag (D1)

- [ ] 1.1 Test (`test_safety.py`, `ProvenanceTest`): a clone tagged `v0.3.0`, a later
      commit and an uncommitted edit that both change the engine; `fetch --to 0.3.0`
      names an engine outside the clone with the tag's bytes, in `temp_folders`.
- [ ] 1.2 `cmd_fetch`: write a git source's tree to a new temporary folder, as for a zip.
- [ ] 1.3 Test: `plan --source <clone> --to 0.3.0` on a clone checked out past the tag
      reads the tag's commit (pins Phase 3).
- [ ] 1.4 `SKILL.md`: Phase 1 step 1 (`--to` with a clone), Phase 3 (keep `--to` with a
      clone), Bootstrap steps 2 and 3 (provenance from the tag, `git archive` of the tag).

## 2. A clone's tag in the provenance (D2)

- [ ] 2.1 Test: a clone at `v0.3.0` reports `tag: "v0.3.0"`, `verified: null`, still
      refused without consent; a clone past its tag reports no tag.
- [ ] 2.2 `provenance` and `provenance_warnings`.

## 3. A base without render inputs (D3, D4, D5)

- [ ] 3.1 Tests (`test_planner.py`): keys listed for a `no-values` entry, flags of
      conditional blocks included; the warning names the lagging file and the route, also
      on an up-to-date plan; values saved and planned again give a proposal with a diff.
- [ ] 3.2 `plan_rendered`: keys for `no-values`; the warning in `finish`; `render_note`.
- [ ] 3.3 Test: same version, `null` output hash, file equal to its rendering → not up to
      date; `apply` writes only the stamp and records the hash (`test_apply.py`).
- [ ] 3.4 `plan_upgrade`: a current file the stamp does not record is pending; summary
      line.
- [ ] 3.5 Tests: an instruction file that names an old command and an old script path gets
      a warning with both new names; a base's own skill path is not named; adoption too.
- [ ] 3.6 Stale-reference scan in the planner, called from `plan_upgrade` and
      `plan_adopt`.
- [ ] 3.7 `SKILL.md` Phase 4: the route for a base without `.kb-onboard.json`.

## 4. graft in `.gitignore` (D6)

- [ ] 4.1 Test (`dev/test_check_manifest.py`): the copy passes only with a rule for every
      excluded folder; a rule in `.git/info/exclude` does not count; removing graft's
      lines names `graft/`.
- [ ] 4.2 `dev/check_manifest.py`: the check, with the `.kb-upgrade-backup/` exemption;
      `CONTRIBUTING.md` lists it.
- [ ] 4.3 `.gitignore`: graft's three lines at the end.

## 5. Release notes and checks

- [ ] 5.1 `CHANGELOG.md`: `## [Unreleased]`, `### Fixed`, one entry per fix with what
      existing bases do, including the manual route for D1 and D2 until the next release.
- [ ] 5.2 `python tests/run_tests.py` and `python tests/run_skill_tests.py` pass;
      `openspec validate fix-upgrade-trial-findings --strict` passes.
