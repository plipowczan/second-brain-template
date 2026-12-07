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

**Not run:**

- 9.1 at skill level: `/b:onboard` (an interview) was not run; the onboarding text was
  checked by reading only.
- 9.5 and 9.6 at skill level: the Phase 7 offer of `/b:upgrade` (shown after the last
  commit, asked once, its wording) was not run by a skill; `init` and `init --write` were
  run by hand where the skill would run them. Found while checking this: the upgrade
  *to* this release runs the base's own `0.5.1` skill, which has no offer, so for that
  first upgrade the `CHANGELOG.md` entry asks for `init` (the `0.5.1` skill runs what the
  entries ask for); the skill's own offer starts with the upgrade after it. Fixed in the
  entry, `design.md` (Migration Plan) and the `note-types` spec.
