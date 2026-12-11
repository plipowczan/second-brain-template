# Proposal

## Why

A base without `.kb-onboard.json` cannot have its instruction files (`CLAUDE.md`,
`AGENTS.md`, `content/WRITING_STYLE.md`) re-rendered: the engine has no values to render
them with. Release `0.6.1` (change `fix-upgrade-trial-findings`, its D3) gave such a base a
route, and the route takes three dry runs and two commits:

1. a dry run lists the keys the templates need;
2. the agent writes the owner's values to `.kb-onboard.json` in the base, before any plan
   is approved, and plans again: each file is now a proposal with a diff;
3. the owner copies a proposal over the file by hand and commits it (commit one), the agent
   plans a third time, `apply` records the file in the stamp, and `commit` makes commit two.

Two of these steps bypass `apply`. The values are written before the owner approves a
plan, so the skill's rule "nothing in the base changes until the owner approves a plan"
needs an exception, a rejected plan leaves the file behind, and without git `undo` does
not remove it. The hand copy gets none of `apply`'s guards: the check that nothing
changed since the dry run, the link check, the refusal on uncommitted work, the backup
and `undo` without git, one transaction, and the output hash recorded in the same stamp.

The plan review of that change asked whether the route could be one cycle (its question
Q1): `plan --values <file outside the base>`, so that the values reach the base only
through `apply`, and `apply` writing a file whose stamp records a `null` output hash when
the owner takes its proposal. The maintainer decided on 2026-12-08: yes, both, in a change
of their own after that one. This is that change.

## What Changes

- **`plan --values <file>`** renders the instruction files with values read from a JSON
  file outside the base, in an upgrade and in an adoption. The plan records the values,
  is not up to date while they wait to be saved, and changes nothing in the base. `apply`
  saves them to `.kb-onboard.json` in its transaction (the stale check, the backup and
  `undo` without git, the rollback), and `commit` adds the file. `plan` refuses a values
  file inside the base, a file that is not a JSON object, and a base that already has
  `.kb-onboard.json`.
- **The decisions' `"take"`** lists instruction files whose proposal `apply` writes whole:
  only a file the plan shows as "not provably untouched" (its stamp records a `null`
  output hash, the plan rendered it in full, no link on its path), and only in an
  upgrade. `apply` writes the bytes the owner saw in the diff, checked against the plan's
  hash, with every guard it has for any other write, and the same stamp records the
  file's output hash, so later upgrades re-render it while it stays untouched. Any other
  path in `"take"` stops `apply` before it writes anything.
- **`--rerender` keeps a plan pending while it holds a proposal the decisions can take.**
  On a base already on the source's version (for example one adopted straight onto the
  newest release) the plan is otherwise up to date, and `apply` would stop before it
  reads `"take"`.
- **The route's texts.** The plan's warning for a base without `.kb-onboard.json` gives the
  new route (values to a file outside the base, `--values`, `"take"` or a merge by hand);
  the summary line of a file that can be taken says how; the summary names the keys the
  plan will save. The skill drops its exception to "nothing changes until the owner
  approves a plan", asks for the values before its one review table, offers each
  proposal's take after its diff, and writes `"take"` in the decisions.

Non-goals:

- Writing a file the owner edited after the stamp recorded it (a recorded output hash that
  differs). It stays a proposal, as today.
- Writing an instruction file in an adoption. An adoption still aligns the base with the
  nearest release R and writes none; `--values` lets it record a file that equals R's
  rendering. An unstamped base still goes through an adoption and an upgrade, each one
  plan and one `apply`.
- Removing the hand route. A file copied over by hand is still recorded by the next plan
  (`fix-upgrade-trial-findings`, D4); the skill no longer offers it.
- Guessing values in the engine, and checking what a value means (a flag written as the
  string `"false"` turns its block on, as it does in `.kb-onboard.json` today).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `template-upgrade`: the dry run takes render inputs from a file outside the base and
  `apply` saves them; `apply` writes a proposal the owner takes in the decisions for a file
  without an output hash; `--rerender` keeps such a plan pending; the route a base without
  render inputs is given changes accordingly; taking the proposal of
  `content/WRITING_STYLE.md` counts as asking for its re-render.
- `template-adoption`: an adoption renders R's templates with the values passed with
  `--values` when the base has no `.kb-onboard.json`.

## Impact

- `.claude/skills/brain-upgrade/scripts/planner.py` (`plan_rendered`, `plan_upgrade`,
  `plan_adopt`, `finish`, `write_paths`, `render_inputs_warning`, `summary`, `render_note`,
  a helper that reads the values file), `upgrade.py` (`--values`, `cmd_plan`, `cmd_apply`,
  the module docstring), their tests (`test_planner.py`, `test_apply.py`, `test_adopt.py`,
  `test_safety.py`, `test_undo.py`) and `tests/run_tests.py` (one end-to-end case).
- `.claude/skills/brain-upgrade/SKILL.md`: Rules, Phase 3, Phase 4, Phase 5, Phase 7.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- No new placeholder, no change to the manifest's classes or version, no release.
- `plan` and `apply` run the engine of the release being installed, so the route works in
  the upgrade to the release that ships it. The skill text arrives with that release, so
  a stamped base reads it one upgrade later; until then the plan's warning carries the
  route.
