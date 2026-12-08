# Tasks

The maintainer allowed the code to go into a draft pull request before the design was
reviewed. The review record is in `review/` (the resolution:
`review/goldfish_review_report.md`). The maintainer answered the open questions of
`design.md` (Q1-Q4) on 2026-12-08, each as recommended, and the tasks follow those
answers: Q1 and Q4 go to changes of their own, so `apply` keeps its rule and `plan` has no
engine check here; `.kb-upgrade-backup/` stays exempt (Q2); D5 stays (Q3).

The rules of `CONTRIBUTING.md` apply: every commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. For this change: one commit for the code with its
`CHANGELOG.md` entries (the check of 4.2 and the lines of 4.3 must land together, or the
suite fails on the repository's own `.gitignore`), commit by path, never `git add -A`.
Public repository: no names, paths or numbers of any real base in files, commits or the
pull request. Each fix starts with a test that fails before it; 1.3 is a pin that passes
before the fix.

## 1. A clone runs the engine of its tag (D1)

- [x] 1.1 Test (`test_safety.py`, `ProvenanceTest`): a clone tagged `v0.3.0`, a later
      commit and an uncommitted edit that both change the engine; `fetch --to 0.3.0`
      names an engine outside the clone with the tag's bytes, in `temp_folders`.
- [x] 1.2 `cmd_fetch`: write a git source's tree to a new temporary folder, as for a zip.
- [x] 1.3 Pin (`test_safety.py`): `plan --source <clone> --to 0.3.0` on a clone checked
      out past the tag reads the tag's commit, the Phase 3 instruction of 1.4.
- [x] 1.4 `SKILL.md`: Phase 1 step 1 (`--to` with a clone), Phase 3 (keep `--to` with a
      clone), Bootstrap steps 2 and 3 (provenance from the tag, `git archive` of the tag).

## 2. A clone's tag in the provenance (D2)

- [x] 2.1 Test (`test_safety.py`): `fetch --to 0.3.0` on a clone with tag `v0.3.0`
      reports `tag: "v0.3.0"` and `verified: null` and is refused without
      `--allow-repository`; a clone whose `HEAD` no tag `v<version>` names reports no tag.
- [x] 2.2 `provenance` and `provenance_warnings`.

## 3. A base without render inputs (D3, D4, D5)

- [x] 3.1 Tests (`test_planner.py`): keys listed for a `no-values` entry, flags of
      conditional blocks included; the warning names the lagging file and the route, also
      on an up-to-date plan; values saved and planned again give a proposal with a diff.
- [x] 3.2 `plan_rendered`: keys for `no-values`; the warning in `finish`; `render_note`.
- [x] 3.3 Test: same version, `null` output hash, file equal to its rendering → not up to
      date; `apply` writes only the stamp and records the hash (`test_apply.py`).
- [x] 3.4 `plan_upgrade`: a current file the stamp does not record is pending; summary
      line.
- [x] 3.5 Tests (`test_planner.py`, `test_adopt.py`): an instruction file that names an old
      command and an old script path gets a warning with both new names; a base's own
      skill path and a dropped starter note are not named; a file the plan re-renders is
      not scanned.
- [x] 3.6 Stale-reference scan in the planner, called from `plan_upgrade` and
      `plan_adopt`.
- [x] 3.7 `SKILL.md` Phase 4: the route for a base without `.kb-onboard.json`.
- [x] 3.8 Test (`test_apply.py`, after review ZO-2): on the source's version, values just
      saved and a hand-edited file with a `null` hash; the plan is not up to date, shows
      the proposal, and the commit adds `.kb-onboard.json`. `finish`: an untracked
      `.kb-onboard.json` keeps a git base's plan from being up to date.
- [x] 3.9 Test (`test_adopt.py`): the oldest generation without render inputs, adopted,
      then upgraded: the stale skill path is named with its new name, and the route ends
      with the stamp recording the file.
- [x] 3.10 `SKILL.md` Phase 3 (relay the warnings of an up-to-date plan) and Phase 7 (offer
      to replace stale names, item by item, on the owner's yes).

## 4. graft in `.gitignore` (D6)

- [x] 4.1 Test (`dev/test_check_manifest.py`): the copy passes only with a rule for every
      excluded folder; a rule in `.git/info/exclude` does not count; removing graft's
      lines names `graft/`.
- [x] 4.2 `dev/check_manifest.py`: the check, with the `.kb-upgrade-backup/` exemption;
      `CONTRIBUTING.md` lists it.
- [x] 4.3 `.gitignore`: graft's three lines at the end.

## 5. CHANGELOG entries and checks

- [x] 5.1 `CHANGELOG.md`: `## [Unreleased]`, `### Fixed`, one entry per finding (four),
      each saying what an existing base has to do; the D1 and D2 entry gives the manual
      route (`git archive` of the tag) until the release after this one.
- [x] 5.2 `python tests/run_tests.py` and `python tests/run_skill_tests.py` pass;
      `openspec validate fix-upgrade-trial-findings --strict` passes.

## 6. Fixes from the plan review (`review/goldfish_review_report.md`)

- [x] 6.1 Test, then fix (`test_planner.py`, `planner.render_inputs_warning`): the warning
      marks a file whose template changed "since the stamp recorded it" ("after release R"
      in an adoption), says an unmarked file may be just as old, and that a file the stamp
      proves untouched is re-rendered rather than proposed (DE-M3, DE-N6).
- [x] 6.2 Test, then fix (`test_adopt.py`, `planner.plan_adopt`): the adoption's scan counts
      as once shipped only paths of R's history (DE-N4, CD-M3).
- [x] 6.3 Test, then fix (`test_apply.py`, `upgrade.cmd_commit`): a plan on the stamp's own
      version commits as `chore(template): refresh <repo> <version>` (DE-N7).
- [x] 6.4 Test, then fix (`test_planner.py`, `planner.stale_warnings`): a `writable` file
      that names stale items is pointed to its re-render, not a hand edit (CD-M4).
- [x] 6.5 `.claude/skills/brain-upgrade/SKILL.md`: the rules name the `.kb-onboard.json`
      exception and Phase 7's writes; flags are JSON booleans; Phase 4 offers the
      re-render of an untouched file with stale names; Bootstrap keeps the clone as
      `SOURCE` with `--to VERSION` and deletes its zip (DE-M1, CD-N7, CD-M4, DE-N9, IR-M1).
- [x] 6.6 `CHANGELOG.md`: the `.gitignore` conflict and its answer, the refresh commit, the
      re-render of an untouched file (DE-M2).
