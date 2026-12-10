# Proposal

## Why

The requirement "The upgrade logic runs from the source version" (template-upgrade) says
that the engine that plans an upgrade is the one of the source being installed. Nothing
checks it. The skill runs the engine `fetch` names, but three routes break the rule
without a sign:

- **a hand run**: someone runs `plan` with an engine from elsewhere, for example the
  template's working tree against a release tag, or a base's own copy;
- **an old copy of the skill**: its Phase 1 or Phase 3 lines run another engine than the
  one the source ships (before `0.6.1`, the skill ran a clone's working tree while `plan`
  read the tag);
- **a tag moved between `fetch` and `plan`**: the engine `fetch` unpacked belongs to the
  commit the tag named then, and `plan` reads the commit it names now.

The plan is then what another engine decided, and the owner reviews it as the release's.
`fix-upgrade-trial-findings` removed the cause for clones (its D1: `fetch` unpacks the tag
and names the engine there) and left this guard to the maintainer as its question Q4 (D1,
alternative C; the plan review's IC-2 and DE-M4). The maintainer decided on 2026-12-08:
yes, as a warning, in a change of its own.

## What Changes

- **`plan` compares its own engine files with the source's.** The engine files are the
  modules in `.claude/skills/brain-upgrade/scripts/` other than the tests and their
  fixtures: `kbtemplate.py`, `planner.py`, `sources.py` and `upgrade.py`. For each one,
  the file next to the running engine is compared with the same path in the source, by
  the hash every other comparison uses, so CRLF and LF count as the same. The comparison
  runs in an upgrade and in an adoption, always against the source (the release being
  installed), never against release R of an adoption.
- **A difference is a warning, never a refusal.** The plan gets one warning, the first
  one, that names the running engine's folder, each file that differs from the source's
  and each file the source does not ship, and the way to plan with the source's own
  engine: run the `upgrade.py` that `fetch` names for this source, fetching again if the
  tag moved. A source that ships no engine at all gets one sentence that says so. The
  check runs after the plan is built, so the actions, the instruction files, the
  questions, whether the plan is up to date and the exit code are what they would be
  without it. It is a warning like the others: in the plan file, and in the summary
  before the "Up to date" line.
- **The skill relays it.** Phase 3: a plan whose engine is not the source's own came from
  other code than the release it installs; the agent checks that it ran `ENGINE` from
  Phase 1 with the same source and `--to`, and plans again with it. If the warning stays,
  the agent shows it to the owner first among the Phase 4 warnings; the skill does not
  stop on it. (A tag moved after `fetch` already stops Phase 3 through its commit check.)

Decisions taken here, each the smaller choice:

- **The engine files are a fixed list, pinned by a test** that fails when the scripts
  folder gains a module the list does not name. Not every file in the folder: a stray
  file there runs nothing, and a module only the source has is reached only through an
  `upgrade.py` that then differs too.
- **No new plan key.** The warning is a string in `warnings`, as the others are. A key
  would be a new part of the plan format, which `apply` and the skill would have to read.
- **`SKILL.md` and the other files of the skill are not compared.** The guard is about the
  code that decides the plan; the skill text arrives with the release like any owned
  file.

Non-goals:

- Refusing to plan, or changing the plan, on a mismatch (the maintainer's decision: a
  warning).
- Proving where the source comes from. `fetch`'s provenance, the owner's consent and the
  commit check of Phase 3 stay what they are.
- A change to `fetch`, `apply` or `commit`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `template-upgrade`: the dry run warns when the engine that runs it is not the source's
  own, naming each engine file that differs or is missing, and changes nothing else.

## Impact

- `.claude/skills/brain-upgrade/scripts/upgrade.py`: `ENGINE_DIR`, `ENGINE_FILES`,
  `engine_warning`, its call in `cmd_plan`; `cmd_fetch` names its engine path with
  `ENGINE_DIR`. Tests: `test_safety.py` (`EngineCheckTest`), `test_adopt.py`.
- `.claude/skills/brain-upgrade/SKILL.md`: Phase 3 and Phase 4.
- `CHANGELOG.md`: an `[Unreleased]` section with the entry.
- No new placeholder, no change to the manifest's classes or version, no release.
- The guard acts only in an engine that has it: this release or later. In the skill's
  route, `plan` runs the engine of the release being installed, so the upgrade to this
  release already checks itself and finds the source's own engine. From then on it
  catches a hand run with this engine or a later one, a base's own engine (once it is on
  this release) run by an old skill against a newer source, and a tag moved after `fetch`
  to a commit whose engine changed. An engine older than this release has no check.
