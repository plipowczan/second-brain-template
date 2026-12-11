# Proposal

Terms (base, stamp, output hash, proposal, adoption, R, the source, cycle, hand copy) are
defined in `design.md`, Context.

## Why

A base without `.kb-onboard.json` cannot have its instruction files (`CLAUDE.md`,
`AGENTS.md`, `content/WRITING_STYLE.md`) re-rendered: the engine has no values to render
them with. Release `0.6.1` gave such a base a route (change `fix-upgrade-trial-findings`,
its D3, "a base without render inputs is told the route"), and the route takes three dry
runs and two commits:

1. a dry run lists the keys the templates need;
2. the agent writes the owner's values to `.kb-onboard.json` in the base, before any plan
   is approved, and plans again: each file is now a proposal with a diff;
3. the owner makes a hand copy of a proposal and commits it (commit one), the agent plans
   a third time, `apply` records the file in the stamp, and `commit` makes commit two.

Two of these steps bypass `apply`. The agent writes the values before the owner approves
a plan, so the skill's rule "nothing in the base changes until the owner approves a plan"
needs an exception; a rejected plan leaves the file behind, and in a base without git,
`undo` does not remove it. The hand copy gets none of `apply`'s guards: the check that
nothing changed since the dry run, the link check, the refusal on uncommitted work, the
backup and `undo` in a base without git, one transaction, and the output hash recorded in
the stamp that `apply` writes.

The plan review of that change asked (its Q1) whether the route could be one cycle,
through two additions: `plan --values <file outside the base>`, so that the values reach
the base only through `apply`; and `apply` writing the proposal of a file whose output
hash the stamp records as `null`, when the owner takes it. On 2026-12-08 the maintainer
chose both, as a separate change that follows `fix-upgrade-trial-findings`. This is that
change.

## What Changes

- **`plan --values <file>`** renders the instruction files with values read from a JSON
  object in a file outside the base, in an upgrade and in an adoption. The plan records
  the values, shows them, stays pending while they are unsaved, and changes nothing in the
  base. `apply` saves them to `.kb-onboard.json` in its transaction (the check that
  nothing changed since the dry run, the backup and `undo` in a base without git, the
  rollback), and `commit` adds the file. `plan` refuses a values file inside the base, one
  that is not a JSON object or holds no values, a base that has `.kb-onboard.json`, and a base whose git still
  tracks a deleted `.kb-onboard.json`. In an adoption, `--values` also lets it record the
  output hash of a file that equals R's rendering.
- **The decisions' `"take"`** lists instruction files whose proposal `apply` writes whole:
  only a file the plan says can be taken (`design.md` D2: an upgrade, a `null` output
  hash, rendered in full and different, no link on its path, tracked by git in a git
  base). `apply` writes the bytes the owner saw in the diff, checked against the plan's
  hash, with every guard it has for any other write, and the stamp it writes records the
  file's output hash, so later upgrades re-render it while it stays untouched. Any other
  path under `"take"`, and decisions' `"values"` that change a key the plan rendered with,
  stop `apply` before it writes anything.
- **`--rerender` keeps a plan pending while it holds a proposal `"take"` can write.** On a
  base already on the source's version (for example one adopted onto the source's
  version) the plan is otherwise up to date, and `apply` would stop before it reads
  `"take"`. An up-to-date plan says how to take such a file, `apply` refuses a `"take"` on
  an up-to-date plan instead of ignoring it, and a plan pending only for a take writes
  nothing when nothing is taken.
- **What the plan and the skill say.** The plan's warning for a base without
  `.kb-onboard.json` gives the new route (values to a file outside the base, `--values`,
  `"take"`, or a hand merge); the summary line of a file that can be taken says how. The
  skill drops its exception to "nothing changes until the owner approves a plan", asks for
  the values before its one review table, offers each proposal's take after its diff, and
  writes `"take"` in the decisions.

With this change a stamped base without `.kb-onboard.json` takes one cycle: two dry runs,
one review table, one `apply`, one commit.

Non-goals:

- Writing a file the owner edited after the stamp recorded it (a recorded output hash that
  differs). Its rendering stays a proposal, as today.
- Writing an instruction file in an adoption. An adoption still aligns the base with R and
  writes no instruction file; an unstamped base still goes through an adoption cycle and
  an upgrade cycle.
- Removing the hand route from the engine. A file copied over by hand is still reported by
  the next plan and recorded by its `apply` (`fix-upgrade-trial-findings` D4); the skill no
  longer offers it.
- Guessing values, or checking what a value means, in the engine (a flag written as the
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
  a helper that reads the values file), `upgrade.py` (`--values`, `cmd_apply`, the module
  docstring), their tests (`test_planner.py`, `test_apply.py`, `test_adopt.py`,
  `test_safety.py`, `test_undo.py`, `test_skill_path.py`) and `tests/run_tests.py` (one
  end-to-end case); `tests/run_skill_tests.py` runs them.
- `.claude/skills/brain-upgrade/SKILL.md`: Rules, Phase 3, Phase 4, Phase 5, Phase 7.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- No new placeholder, no change to the manifest's classes or version, no release.
- Rollout to bases: `design.md`, Migration Plan.
