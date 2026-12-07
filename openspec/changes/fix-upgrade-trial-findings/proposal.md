# Proposal

## Why

A trial adoption of the oldest generation of bases (created before `0.1.0`, without a
stamp, without `.kb-onboard.json`) went through the Bootstrap route with a local clone of
this repository as the source: an adoption commit onto `0.1.0`, then an upgrade commit to
`0.5.1`. The notes were untouched and both commits held exactly the planned files. The
trial also showed four weaknesses of the mechanism, and the next adoption (the
maintainer's own base, which also has no `.kb-onboard.json`) has to work around all four:

1. **A clone gives the wrong engine.** `fetch --source <clone> --to 0.5.1` read its files
   from the tag `v0.5.1`, but the `engine` it printed was the file in the clone's working
   tree. That clone was checked out eight commits past `v0.2.1`, so the engine of a release
   older than `0.3.0` would have planned the upgrade to `0.5.1`. The skill takes `ENGINE`
   from that field, and its Bootstrap section runs the engine "of the unpacked copy",
   which for a clone is the same working tree. The trial ran the engine from
   `git archive v0.5.1` by hand.
2. **`fetch` reports `tag: null` for a clone**, even when the clone holds the annotated tag
   `v0.5.1` at the commit it read. The skill tells the agent to show the owner the tag.
3. **A base without `.kb-onboard.json` has no way forward in the plan.** The plan says
   "changes can only be proposed", but nothing can be rendered without values, so there
   is no proposal and no diff, and the skill's way out (copy the plan's
   `payload/render/<path>` over the file) has no file to copy. After the `0.2.0` renames,
   the base's `CLAUDE.md` and `AGENTS.md` still named the old commands and a script path
   that no longer exists. Nothing in the plan said so, or asked for the values that
   would let the engine render them.
4. **`graft/` is excluded by the manifest but not ignored by the template's
   `.gitignore`.** graft, a code-index tool that runs as an MCP server, writes `graft/` in
   the repository and appends `/graft/` to `.gitignore` when no line there ignores it. It
   did so in the trial base and in the clone. `.gitignore` is a template-owned file: once
   a base commits that line, the next upgrade that changes `.gitignore` asks about it as
   the owner's edit, or reports a conflict.

## What Changes

- **`fetch` unpacks a clone's tag and names the engine there** (point 1). The tree it
  reads from a git clone (`git archive <ref>`) is written to a temporary folder of its
  own, as for a zip or a download, and `engine` and `root` point into it. That folder is
  listed in `temp_folders`, so Phase 8 cleans it up. The clone's working tree, its
  untracked files and its uncommitted edits never run.
- **`fetch` reports the tag a clone holds** (point 2): `v<version>` when that tag names the
  commit it read, `null` otherwise. The source stays unverified: it still needs
  `--allow-repository`, and the warning lists the tag among the claims nothing proves.
- **A plan for a base without `.kb-onboard.json` says which instruction files cannot be
  re-rendered and how to refresh them** (point 3). For each instruction file it lists
  the values its template needs. A warning, printed also when the plan is up to date,
  names these files, marks those whose template changed since the stamp recorded it (an
  unmarked file may be just as old), and gives the route: save the values to
  `.kb-onboard.json` and plan again, then take each file's proposal whole or merge it by
  hand.
- **The plan names removed paths and commands that an instruction file still mentions**
  (point 3): full file paths and slash commands the template once shipped and this
  release no longer does, with the new name when the template only renamed them.
- **A fresh rendering the stamp does not record keeps the plan from being up to date**
  (point 3). Today a base already on the newest release can take a proposal whole, and
  `apply` never records its output hash, because the plan says "up to date" and `apply`
  stops there. Now `apply` writes the stamp with that hash, so later template changes
  re-render the file by default. Likewise, in a git base an untracked `.kb-onboard.json`
  keeps the plan from being up to date, so the commit that adds it, which the plan
  already promised, happens (found by the design review).
- **The template's `.gitignore` ignores `/graft/`, with the lines graft itself would add**
  (point 4). A base on `0.4.0` or newer whose `.gitignore` already got graft's lines now
  matches the new file and needs no question. The release check (`dev/check_manifest.py`)
  fails when a folder the manifest excludes is not ignored by a rule of the template's own
  `.gitignore`.
- The skill: Phase 1 and Phase 3 carry the version of a clone (`--to`) from `fetch` to
  `plan`; Bootstrap exports the tag of a clone instead of using its working tree; Phase 3
  relays the warnings of an up-to-date plan; Phase 4 walks the owner through the route of
  point 3; Phase 7 offers to replace stale names, item by item, on the owner's yes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `template-upgrade`: the engine and the tag of a clone source come from the tag `fetch`
  read; a base without render inputs is told what cannot be re-rendered and how to
  refresh it;
  instruction files that name removed paths or commands are called out; the
  up-to-date rule waits until the stamp records every current instruction file.
- `template-manifest`: every folder the manifest excludes is ignored by the template's
  `.gitignore`.

## Impact

- `.claude/skills/brain-upgrade/scripts/upgrade.py` (`cmd_fetch`, `provenance`,
  `provenance_warnings`, `cmd_commit`), `planner.py` (`plan_rendered`, `plan_upgrade`,
  `plan_adopt`, `finish`, `summary`, `render_note`, new helpers), their tests (`test_safety.py`,
  `test_planner.py`, `test_apply.py`, `test_adopt.py`).
- `.claude/skills/brain-upgrade/SKILL.md`: Phase 1, Phase 3, Phase 4, Phase 7, Bootstrap.
- `.gitignore`, `dev/check_manifest.py`, `dev/test_check_manifest.py`, `CONTRIBUTING.md`
  (the release check's list).
- `CHANGELOG.md`: an `[Unreleased]` section with the fixes and what existing bases do.
- No new placeholder, no change to the manifest's classes or version, no release.
- The fixes to `fetch` (points 1 and 2) reach a base one release late: `fetch` runs from
  the base's own copy of the engine. The `CHANGELOG.md` entry gives the manual route for
  the upgrade to this release. The planner fixes (point 3) and the `.gitignore` fix
  (point 4) act in the upgrade to this release, because `plan` runs the engine of the
  release being installed.
