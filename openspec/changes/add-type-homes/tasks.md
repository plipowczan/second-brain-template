# Tasks

Design accepted by Paweł on 2026-12-07, in particular:

- D1: the declaration is `schema.yml`, which moves to the seeded class, with a new
  planner rule so the upgrade keeps it (alternative: a new file, option C);
- D5: what `note_types.py init` declares for an existing base (folders where at least two
  notes of a type sit and no other type has more; required fields carried over, none
  when the base had no `schema.yml`), offered after the run's last commit (an upgrade,
  or an adoption no upgrade follows) in a commit of its own, the one write of a seeded
  file outside the upgrade plan;
- D6: the `outside_type_folder` warning, grouped by type and folder, silenced by
  `folders:`; the closest-type hint;
- D8: one correction = one note whose folder, type or existence the reply changed; no
  `corrected` key in batch mode;
- D9: `/b:compile` waits for a reply before writing, so an unattended compile writes
  no article and no log row (`Changed`, Paweł's choice of 2026-12-07);
- D11: `NOTE_TYPES` and `{{NOTE_TYPES}}` go; D12: the starter notes move.

The rules of `CONTRIBUTING.md` apply: every commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass, also on Windows with Python 3.11; commit by path,
never `git add -A`. Public repository: in files, commits and the PR only the aggregate
figures of the proposal, no type, folder, note or path from any real base.

Group A (sections 1 to 6) can be implemented as soon as the design is accepted. Group B
(section 7) waits until PL-996 (`add-gap-research`) is merged; then rebase onto the new
`origin/main` first. PL-996 was merged on 2026-12-07 as `c251d38`; the branch is rebased onto it.
After PR #36 and #37 (`add-question-log`, whose `/b:review` already names `corrected` in
ingest rows) it is rebased again, onto `d291063`; only `CHANGELOG.md` conflicted, and this
change's entries come first in each section.

## 1. The declaration and its reader (D2–D5)

- [x] 1.1 Tests first in `brain-lint/scripts/test_note_types.py` for `show`: a format-2 file with templates, folders and `required`; accepted folders and the new-note folder per D2 (template folder, first of `folders:`, topic folder); matching below a folder, `.` for the topic folder only, case-insensitive, a note outside any topic never checked; `problems` for a missing template file and for a folder that is not a relative path; the three sources of D3, `NOTE_TYPES` ignored with format 2; invalid YAML exits non-zero naming file and line; PyYAML missing falls back to the built-in list
- [x] 1.2 `brain-lint/scripts/note_types.py show`: JSON as D4 says; standard library plus PyYAML; Python 3.11 compatible
- [x] 1.3 Tests for `init` on fixture bases: types from a format-1 `schema.yml` plus `NOTE_TYPES`; without `schema.yml`, `NOTE_TYPES` plus the built-in types notes use and no required fields; a `bad_type` type stays undeclared; templates found by their frontmatter `type:`; the folder rule (two notes, no other type with more, `.` exempt from the second condition); template pairing by the defaults constant, else the most-used folder, the rest into `folders:`; **the hook check**: on each fixture the notes in `missing_frontmatter`, `schema_violation` and `bad_type` are the same before and after `init --write`; a base with all notes in topic folders gets no `outside_type_folder`; the defaults constant equals the template's `schema.yml`
- [x] 1.4 `init`: preview by default (the declaration, the notes lint would warn about, a note that comments of a format-1 file are not carried over); `--write` writes the fixed layout of D2; refuses to overwrite a format-2 file; without git, copies the previous `schema.yml` to `.kb-upgrade-backup/schema-<UTC timestamp>.yml` first
- [x] 1.5 The template's `schema.yml` in format 2 as D2 shows, the existing `book-note` comment kept

## 2. Lint (D6)

- [x] 2.1 Tests first in `test_lint_scan.py`: `outside_type_folder` for a note in another folder and for a note in the topic folder when `.` is not accepted; none for a type without folders, an unknown type, a note directly under `content/`, or a fallback source; the class is in `warnings`; the `types` field (source, problems); `bad_type` with `closest=` by name and by folder under a format-2 declaration, without it when nothing is close, and never under a fallback source; every existing test still passes, changed only where it compares the whole list of warning classes or output keys, every existing class keeps its name, and under a fallback source every finding keeps its exact string
- [x] 2.2 `lint_scan.py`: types and required fields through `note_types.py`; `DEFAULT_TYPES` and `load_onboard_types()` stay as the fallback; docstring updated
- [x] 2.3 `brain-lint/SKILL.md`: class 10 reads types from `schema.yml`; with the built-in fallback for lack of PyYAML, the report says to install it; the grouped warning lines with both next steps; the closest-type wording in the `bad_type` example; the line for a fallback source naming `note_types.py init`; description pattern, `## Calibration` and the report shape (D13)
- [x] 2.4 `.githooks/pre-commit` unchanged; `tests/run_tests.py` checks that a note outside its type's folder does not block a commit

## 3. Upgrade: the hand-over and the offer (D1, D5)

- [x] 3.1 Tests first in `test_planner.py` and `test_adopt.py`: a path with a baseline that the source ships as seeded is neither updated nor deleted, pristine, edited or absent; it leaves the stamp's owned files; the dry run lists it as handed over; an adoption followed by the upgrade ends the same way
- [x] 3.2 `planner.py`: the rule of 3.1, and `seeded_info` naming such a path as handed over rather than added upstream
- [x] 3.3 `.kb-manifest.json`: `schema.yml` from `owned` to `seeded`; `test_kbtemplate.py` and any other test that reads the real manifest; `python dev/check_manifest.py` passes; the class table in `CONTRIBUTING.md`
- [x] 3.4 `brain-upgrade/SKILL.md` Phase 7: once per run, after the last cycle's commit (an upgrade, or an adoption no upgrade follows), when the base then has `note_types.py` and `schema.yml` is missing or not format 2, run `note_types.py init`, show the preview, and on a yes run `init --write` and commit `schema.yml` alone (`chore: declare note types`); without git name the backup copy; on a no say how to do it later; Phase 4 names `schema.yml` among the seeded information; description pattern (D13)

## 4. Onboarding and AGENTS.md (D11)

- [x] 4.1 `brain-onboard/SKILL.md`: question 4 shows the declaration as a table and takes removals, own types (template or none, folder or none) and folder changes; Phase 3 writes `schema.yml`, runs `note_types.py show` and fixes its problems, prunes `content/templates/` so file and declaration agree; no `NOTE_TYPES`; reconfigure leaves `schema.yml` alone; description pattern (D13)
- [x] 4.2 `AGENTS.template.md`: `type: <a type declared in schema.yml>` instead of `{{NOTE_TYPES}}`; the "Sub-patterns within topics" sentence becomes a pointer to `schema.yml` and `note_types.py show`; the `content/templates/` row says which type uses which template is in `schema.yml`; `test_render.py` and `tests/run_tests.py` follow

## 5. Compile and import (D9, D10)

- [x] 5.1 `brain-compile/SKILL.md`: the message of D9 between reading and writing, folder from `note_types.py show`, the topic most drawn-on notes share; write as confirmed or corrected; "cancel" or nobody to reply writes no article, changes no note and logs nothing; description pattern, `## Calibration` (a compiled note in a guessed folder) and the closing report shape
- [x] 5.2 `brain-import/SKILL.md` Prompt B: proposals from the declaration; `new-direct` notes outside their type's accepted folders become rows of the same table; an undeclared incoming type is named in the report; still at most two prompts; description pattern

## 6. Starter content (D12)

- [x] 6.1 Move the two notes of `content/REFERENCE/` to `content/REFERENCE/KNOWLEDGE/INFO/`, check that nothing links to their old path, rebuild the starter indexes with `build_indexes.py`; `lint_scan.py` on the template reports no `outside_type_folder`

## 7. Ingest, after PL-996 is merged (D7, D8, D14)

- [x] 7.1 Rebase onto the `origin/main` that contains PL-996; re-read its `brain-ingest/SKILL.md`
- [x] 7.2 Phase 2 step 1: type, template and folder from `note_types.py show`; the hard-coded subfolder list goes; YouTube sources keep `knowledge-note` when it is declared, with its default template and folder, otherwise are classified like any source
- [x] 7.3 Phase 2 step 4 and "See also" point to `schema.yml` instead of the «Templates» table
- [x] 7.4 The plan block: `→ <TOPIC>/<folder>/, <type>` for every note created; the fallback line when there is no format-2 declaration; the reply may correct folder and type
- [x] 7.5 Phase 3 step 5: `--count corrected=<C>` counted as D8 defines, no `corrected` in batch mode; one line in `## Calibration` about a note in a guessed folder; the description stays as PL-996 leaves it

## 8. Changelog, generated files and the full suite

- [x] 8.1 `CHANGELOG.md` under `[Unreleased]` as the Migration Plan of `design.md` says, newest first in each section, each entry saying what an existing base does
- [x] 8.2 `python dev/build_codex_files.py`, then `--check` passes; only the stubs of the skills whose frontmatter changed differ
- [x] 8.3 `python tests/run_tests.py` ends with `ALL PASS`; `python tests/run_skill_tests.py` passes; `python dev/check_manifest.py` passes

## 9. Trial on a demo base

Copies of `second-brain-demo-recipes` (fictional notes) outside Claude Code's temporary
folder, where `CLAUDE.md` is not loaded.

- [x] 9.1 Onboarding on a fresh copy of the template writes a format-2 `schema.yml` with an own type, and `note_types.py show` reports no problem
- [x] 9.2 An ingest takes the template and folder from the declaration, and its plan shows them; correcting one note's folder in the reply writes it there and the log row has `corrected=1`
- [x] 9.3 A note placed on purpose in a wrong subfolder gives one `outside_type_folder` warning, and a commit with the hook enabled goes through
- [x] 9.4 `/b:compile` shows title, type and folder before writing; a "cancel" writes no article and no log row
- [x] 9.5 `/b:upgrade` of a `0.5.1` copy with an edited `schema.yml`: the file is unchanged by the upgrade commit, the `CHANGELOG.md` entry asks for `init` (the `0.5.1` skill has no offer of its own), the declaration keeps the owner's types and fields, every note the hook passed before still passes, and the first lint shows only the outliers
- [x] 9.6 Adoption of a copy without a stamp onto the newest release: the offer follows the adoption commit
- [x] 9.7 Record the results (counts and outcomes only) in `review.md` of this change, in the PR description and in the report under PL-997

## 10. Pull request

- [ ] 10.1 Push and open a PR to `main` after Paweł's word, with the trial results; Paweł merges

## Follow-up

- After the merge: archive the change with `openspec archive add-type-homes`, in its own PR, as earlier changes were.
- The release that ships it is a separate step.
- Later, once rows carry `corrected`: `/b:review` could show corrections per created note.
