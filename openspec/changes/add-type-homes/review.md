# Review record — add-type-homes

## Design review 1 — 2026-12-07 — reviewed 4e7740c (`design.md`)

A reviewer model that saw the whole session that wrote the design, so not an
independent read. Its findings were taken in 17febc9, whose message records the changes:

- The seeded rule binds the upgrade plan; the declaration offered after the run is named
  as the one write outside it, on the owner's yes.
- The offer follows the run's last commit, so an adoption onto the newest release gets
  it too.
- The proposal lists what an upgraded base sees before it has a declaration (compile
  asks before writing, an unattended compile writes nothing).
- `closest=` only under a format-2 declaration; fallback findings keep their exact
  strings.
- Risk: without PyYAML a newly onboarded base loses its own types.

Paweł accepted the design on 2026-12-07.

## Trial — 2026-12-07 — group A (sections 1 to 6)

Copies of `second-brain-demo-recipes` (fictional notes) in a folder outside the
repository and outside Claude Code's temporary folder. The source was a clone of this
branch with the working tree on top, tagged `v0.6.0` in that clone only. Counts and
outcomes only.

**Script level** (the engine and the scripts run directly):

- **9.1 (in part)** A fresh copy of the template: `note_types.py show` reads the
  declaration (6 types, no problem); lint finds 2 notes, no finding. An own type added
  with a template and a folder: no problem, its new-note folder and default template as
  declared. A type with a missing template and a folder outside the topic: 2 problems.
- **9.3** With the hook enabled, a note in a folder its type does not accept: lint shows
  it as `outside_type_folder` (2 warnings, counting the outlier of 9.5, run first in the same copy), and the commit goes
  through. A note without frontmatter in the same copy is still blocked.
- **9.5 (in part)** A copy upgraded to `0.5.1`, then `schema.yml` edited (an own type with
  five required fields) and 3 notes added in subfolders, then upgraded to `0.6.0` with
  the engine of the source: 21 actions; the plan lists `schema.yml` as now the base's own;
  the file is byte for byte the same after the upgrade commit and the new stamp no
  longer lists it. `init` then declares the owner's type with its five fields and the
  subfolder that holds 2 of its notes, and names 1 outlier. After `init --write` the notes
  in `missing_frontmatter`, `schema_violation` and `bad_type` are the same as before (0
  each), `show` reports no problem, and the first lint has 1 `outside_type_folder`
  warning: the outlier. Committed alone; git base, so no backup copy.
- **9.6 (in part)** A copy without a stamp, adopted with `0.6.0` as the source: matched
  release `0.4.0`, `schema.yml` classified as the base's own and left out of the stamp;
  the upgrade to `0.6.0` that follows leaves it byte for byte the same and only reports
  it as changed upstream; `init` then previews a declaration with no outlier.
- `tests/run_tests.py` and `tests/run_skill_tests.py` pass under Python 3.11.9 on the
  branch rebased onto PL-996 with group B, and under 3.13 on group A before the rebase;
  2 tests skipped on Windows as before. brain-lint has 153 unit tests, planner and
  adoption 63. The hook check of `run_tests.py` also passes in the adopted copy, whose
  `schema.yml` has no declaration.

**Skill level** (a skill run by `claude -p` in the copy):

- **9.4** `/b:compile zupy` run by `claude -p`, where nobody can reply: it showed the plan
  (title, type `compiled-note`, folder `RECIPES/` from `schema.yml`, 3 notes drawn on, no
  contradiction) and stopped. It also named the misplaced note it drew on. A second run
  with "cancel" wrote no article, no link back and no log row; HEAD unchanged.
- The unattended run did write one thing: it rebuilt the three index files before the
  plan, because the trial had added notes without a reindex and the navigation protocol
  rebuilds out-of-date indexes first. The spec then said an unattended compile "writes
  nothing". Paweł decided on 2026-12-07 to narrow the wording: without a reply compile
  writes no article, changes no note and appends no log row, and the index rebuild
  stays (spec, skill, `design.md` D9, proposal and `CHANGELOG.md`).

**Group B, after the rebase onto PL-996** (`c251d38`), skill level in the same copy, with
the merged ingest skill and one fictional source in the inbox:

- **9.2** `/b:ingest` run by `claude -p`: the plan named the new note's folder and type
  (`→ RECIPES/, recipe-note`, the type's default folder from `schema.yml`) and wrote
  nothing. A second run with a reply that moved the note to `RECIPES/SOUPS/`: the note
  was written there only, the source archived, the indexes rebuilt, and the log row
  carries `created=1 corrected=1`; `review_data.py` sums it under `ingest`.
- **9.2, no declaration** The adopted copy (`schema.yml` without `format: 2`), same skill
  and source, one plan turn: the plan opened with the line that `schema.yml` declares no
  folders, so the agent chose them, showed `→ RECIPES/, recipe-note` with a template taken
  from `content/templates/`, and wrote nothing.
- Every release that has the upgrade skill (0.2.0 to 0.5.1) runs the engine of the
  version being installed and runs what the changelog entries ask for, so the hand-over
  of `schema.yml` and the `init` step of the entry reach a base upgraded from any of them.

**Skill level, at `414b9c2`.** The source was a clone of the branch at `414b9c2` with
only the version in `.kb-manifest.json` raised to `0.6.0`, tagged `v0.6.0` in that clone.
Each skill ran by `claude -p` in a copy of its own, and each reply was a `--continue` turn.

- **9.1** `/b:onboard` on a fresh copy of that clone, 8 turns, the six interview questions
  one per turn. The type question showed the declaration as one table: type, template → folder, required
  fields. The answers dropped two built-in types, cleared the folder of a third, and
  added an own type with no template, kept in the topic folder. Result:
  - `schema.yml` kept `format: 2` and its header;
  - the own type got `required: [title, date, type]` and `folders: ["."]`;
  - the two templates that no declared type names were deleted;
  - `show` reported no problem, and `NOTE_TYPES` was written nowhere;
  - the handoff named `schema.yml`;
  - lint found 2 notes and no finding, and everything went into one commit.
- **9.5** `/b:upgrade` of a copy at `0.5.1`. Its `schema.yml` had an own type with five
  required fields, and 3 notes sat in subfolders. The copy's own `0.5.1` skill ran the
  upgrade, as it would on a real first upgrade to this release.
  - It asked for consent to use a local source before running anything.
  - The dry run had 32 rows, none of them writing `schema.yml`, and said the file now
    belongs to the base. It was approved with one file kept.
  - After the upgrade commit, `schema.yml` was byte for byte the same.
  - The `0.5.1` skill then ran `note_types.py init` because the `CHANGELOG.md` entry asks
    for it. It showed the declaration built from the base (the own type with its five
    fields, its template, and the folders that hold its notes), the one note lint would
    warn about, and the comments the file would lose. Then it asked.
  - On yes it wrote `schema.yml` and committed it alone (`chore: declare note types`).
  - The notes in `missing_frontmatter`, `schema_violation` and `bad_type` were the same
    before and after (0 each), and `show` reported no problem.
  - The first lint had 1 `outside_type_folder` warning: the outlier.
- **9.6** `/b:upgrade` of a copy without a stamp, run by this branch's skill with the clone
  as source. The copy's `schema.yml` was the `0.5.1` file plus an own type. It had 5 notes
  of that type: 2 in the topic folder, 2 in a subfolder, and 1 in a subfolder of another
  topic.
  - It asked for consent first.
  - The adoption dry run matched `0.6.0` and wrote only the stamp. It listed `schema.yml`
    as the base's own, and the adoption commit left it byte for byte the same. The
    stamp lists it among the seeded files, not the owned ones.
  - The upgrade dry run found nothing newer, so the adoption commit was the run's last.
    The offer came right after it.
  - The offer showed the declaration (the own type with the topic folder and the
    subfolder, `knowledge-note` with both templates), the one note lint would warn
    about, and that the old comments would give way to the header.
  - On yes, `schema.yml` was committed alone.
  - `show` reported no problem. Lint before the run found 7 notes and no finding; after
    it, the only finding was 1 `outside_type_folder` warning (the outlier).
- Seen in 9.6, as D5 decides: the how-to template of `knowledge-note` got the type's folder
  with the most notes (`KNOWLEDGE/INFO`). The base had no note in that template's default
  folder (`KNOWLEDGE/HOWTO`), so the folder did not count.
- Seen in 9.1, outside this change: the rendered `AGENTS.md` still describes `tool` notes,
  and `/b:watch` still re-checks only `type: tool` notes, even in a base that dropped the
  type. Not fixed here.

**Not run:**

- `/b:import` as a skill. Its folder prompt was checked by reading only.
- A "no" to the offer. Both skill trials answered yes.
- The offer of this branch's skill after an upgrade cycle, and after an adoption onto an
  older release followed by an upgrade. The first can only happen on an upgrade from this
  release to a later one. The second ran at script level only (9.6 above). 9.5 ran the
  `0.5.1` skill, which reached `init` through the `CHANGELOG.md` entry.
- `init --write` in a base without git (the backup copy) and `init` without PyYAML (the
  refusal) were not run by a skill. Unit tests of `note_types.py` cover both.
- Upgrades from releases before `0.5.1` were checked by reading their skills, not run
  (see above).
- Ingest in batch mode (no `corrected` key) and an ingest started by gap research
  (`corrected=0`) were not run as skills. Their log rows were checked by reading the
  skill and by `oplog.py`, which accepts any `name=N` key.

## Round 1 — 2026-12-07 — reviewed 4f7cfac

Codex reviewed the diff of the pull request against `origin/main` (`d291063`). The
repository has no `REVIEW.md`, so the review ran without a policy.

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R1-1 | P2 | .claude/skills/brain-lint/scripts/note_types.py:418-420 | `init` builds and writes a declaration with no types when `schema.yml` lists none, `.kb-onboard.json` has no `NOTE_TYPES` and no note uses a built-in type; every new note's type is then unknown | fixed in dd1133c |

Test changes:
- `.claude/skills/brain-lint/scripts/test_note_types.py` — R1-1: a new test that `init` and `init --write` refuse such a base and write nothing; no existing assertion changed

Checks (Python 3.11.9, Windows):
- `tests/run_tests.py`: ALL PASS.
- `tests/run_skill_tests.py`: ALL PASS, 2 skipped.
- `dev/build_codex_files.py --check` and `dev/check_manifest.py`: ok.
- `openspec validate add-type-homes --strict`: valid.

## Round 2 — 2026-12-07 — reviewed 7a015da

Codex reviewed the whole branch against its merge base with `main` (`d291063`), so the
diff took in what came after round 1: `dd1133c`, `53cf4b9` and `7a015da`. `main` had moved
on to `106b2f6`, which only archives `add-question-log`; GitHub reports no conflict. The
built-in reviewer takes no focus text, so nothing pointed it at those commits. The
repository has no `REVIEW.md`, so the review ran without a policy.

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R2-1 | P2 | .claude/skills/brain-lint/scripts/note_types.py:350-353 | `init --write` writes a folder named like `0xFF` or `0b10` unquoted; PyYAML reads it back as a number, so the declared folder changes and notes get wrong placement warnings | fixed in 9bc8b95 |

Test changes:
- `.claude/skills/brain-lint/scripts/test_note_types.py` — R2-1: a new test that names YAML reads as numbers or dates (`0xFF`, `0b10`, `1.5e-3`, `017`, `1_000`, a date) come back from `render` as the same strings, as a type, a template file and folders; no existing assertion changed

Checks (Windows):
- `tests/run_tests.py`: ALL PASS on Python 3.11.9 and 3.13.13.
- `tests/run_skill_tests.py`: ALL PASS, 2 skipped, on Python 3.11.9 and 3.13.13.
- `dev/build_codex_files.py --check` and `dev/check_manifest.py`: ok.
- `openspec validate add-type-homes --strict`: valid.
