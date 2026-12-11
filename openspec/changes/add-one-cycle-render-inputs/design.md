# Design

## Context

Terms, as `fix-upgrade-trial-findings` defined them:

- A **base** is a knowledge base made from this template. Its **owner** runs `/b:upgrade`,
  the skill (`.claude/skills/brain-upgrade/SKILL.md`) an agent follows in phases: 1
  `fetch` and the owner's consent, 2 adopt or upgrade, 3 `plan` (the dry run, read-only),
  4 one review table, 5 `apply` with a decisions file, 6 merges, 7 `commit` and follow-up,
  8 delete the temporary folders. The **engine** is `upgrade.py` with its modules
  (`planner.py`, `kbtemplate.py`, `sources.py`); the skill runs the engine of the release
  being installed.
- **Instruction files** (`CLAUDE.md`, `AGENTS.md`, `content/WRITING_STYLE.md`) are rendered
  from `*.template.md` with the owner's onboarding answers, the **values**, kept in
  `.kb-onboard.json` in the base root.
- The **stamp** (`.kb-template.json`, written by `apply`) records for each instruction file
  its template, the template's hash and the **output hash**, the hash of the file as last
  rendered. A file whose hash equals its output hash is **proven untouched** and may be
  re-rendered. A `null` output hash proves nothing: an **adoption** (the first stamp of a
  base, aligned with the nearest release **R**) records `null` for a file that does not
  equal R's rendering, whether the owner edited it or it is an older rendering.
- A **proposal** is the plan's fresh rendering of a file it will not write: the payload
  file `payload/render/<path>` and a diff (`plan --diff`).

Facts checked on 2026-12-11 at `becd533`:

- **Rendered entries** (`planner.plan_rendered`). The values come from `read_values`, which
  reads `.kb-onboard.json`. Without it an entry has status `no-values` and lists the keys
  its template needs. With values, an entry is `current` (the file equals the rendering),
  `writable` (proven untouched), `edited` or `missing-values`. `edited` covers two cases
  the summary tells apart: "edited by hand" (a recorded output hash that differs) and
  "not provably untouched" (the stamp records `null`).
- **The up-to-date rule** (`plan_upgrade`). A plan on the stamp's version is up to date
  when no owned file needs action, no executable bit is missing, no requested file is
  writable, the stamp records every `current` file, and, in a git base,
  `.kb-onboard.json` is absent or tracked. A `null`-hash file that differs from its
  rendering does not make it pending. `apply` returns at "Up to date: nothing to apply"
  before it reads any decision but `approve`.
- **`apply`'s values.** The decisions' `values` key answers new placeholders. `apply`
  merges it into `.kb-onboard.json` as read from disk and writes the file as one step of
  its transaction, checked against the hash the dry run read (`onboard_before`). A
  requested re-render reads `.kb-onboard.json` from disk; without it the file is
  "proposal only".
- **`apply`'s guards**, for every path it writes: nothing changed since the dry run
  (`stale_paths`, `.kb-onboard.json` and the stamp included), no link or junction on the
  path (`target_of`, and again right before the write), no uncommitted work in a git base
  (`dirty_paths`), a backup folder with `backup.json` without git (`undo` works from it),
  one transaction that rolls back on any failure, and a postimage that `commit` checks
  before it commits.
- **The dry run's own checks** (`finish`). It stops when a path it might write
  (`write_paths`: actions, `writable` entries, mode rows), the stamp or `.kb-onboard.json`
  is reached through a link, and warns about uncommitted work in those paths. It warns
  about a rule that ignores `.kb-onboard.json` only when the file is on disk and untracked.
- **`commit`** commits the paths in `apply`'s postimage through a temporary index
  (`update-index --add`), so a file a rule ignores is committed too.
- **The stamp** carries an `updated` time, so every `apply` writes a new stamp.
- **An adoption's `apply`** re-renders nothing. Its stamp entry for an instruction file is
  decided against R's rendering; the payload's `render/<path>` is the source's rendering.
- **The route of `0.6.1`** (`fix-upgrade-trial-findings`, D3, and `SKILL.md` Phase 4): the
  agent writes the confirmed values to `.kb-onboard.json` before any plan is approved,
  plans again, the owner copies a proposal over its file by hand and commits it, the
  agent plans a third time, and `apply` records the file (that change's D4). The skill's
  rule "nothing in the base changes until the owner approves a plan" names the values as
  its one exception.

## Goals / Non-Goals

**Goals:**

- A base without `.kb-onboard.json` refreshes its instruction files in one cycle: dry
  runs, one review table, one `apply`, one commit. Nothing in the base changes before the
  owner approves the plan.
- The values and every file written from a proposal go through `apply`, with all of its
  guards, and the stamp that `apply` writes records the output hash of each such file.
- The owner takes a proposal only after seeing its diff, one file at a time; the default
  keeps the file.

**Non-Goals:**

- Writing a file with a recorded output hash that differs (edited by hand).
- Writing an instruction file in an adoption.
- Removing the hand route of `0.6.1` from the engine. The skill stops offering it.
- Guessing or checking the meaning of values in the engine.
- A release. The manifest version and `known-hashes.json` stay as they are.

## Decisions

| Decision | Spec delta | Tasks |
|---|---|---|
| D1 | template-upgrade: ADDED "The dry run takes render inputs from a file outside the base"; MODIFIED "A base without render inputs is told …"; template-adoption: MODIFIED "Rendered files are not written during adoption" | 1, 4, 6 |
| D2 | template-upgrade: ADDED "Apply writes a proposal the owner takes"; MODIFIED "Rendered files are re-rendered …", "Notes are never touched" | 2, 4, 6 |
| D3 | template-upgrade: MODIFIED "Up-to-date instances and downgrades" | 3, 6 |
| D4 | the requirements above (texts); the skill | 4, 5 |

### D1. `plan --values <file>` renders with values from outside the base; `apply` saves them

`plan` takes `--values FILE`, in an upgrade and in an adoption. A helper in `planner.py`
reads the file before anything is planned, and `plan` stops with "Nothing was changed"
when:

- the file, resolved, is the base or inside it: the base changes only through `apply`;
- it is missing, not valid JSON in UTF-8, or not a JSON object;
- the base has anything at `.kb-onboard.json`.

The plan records the values as `values` (an object; `null` without `--values`), and every
rendering of the plan uses them in place of `.kb-onboard.json`: the source's templates,
and in an adoption R's templates too, so the adoption records a file that equals R's
rendering as untouched. The summary names the keys it will save, not their values:
"Values to save (from --values): `.kb-onboard.json` gets `KB_NAME`, `KB_OWNER`, …".

A plan with `values` is not up to date: they wait to be saved. `apply` takes its render
values from one helper, the plan's `values` when they exist and `.kb-onboard.json`
otherwise, with the decisions' `values` on top. It writes `.kb-onboard.json` with those
values as one step of its transaction, checked against `onboard_before` (absent), so the
file has the guards of every other write: `stale_paths` refuses when something created it
after the dry run, the backup and `backup.json` list it without git, `undo` deletes it
while it holds what `apply` wrote, a rollback removes it. `commit` finds it in the
postimage and commits it.

`finish` treats a file the plan will create like an untracked one: it warns when a rule
ignores `.kb-onboard.json` (the old template's `.gitignore` had one, and the bases this
change is for are the oldest), and lists the file among the paths with uncommitted work
when git still tracks it although it is gone from the working tree.

- **Alternative A: the agent writes `.kb-onboard.json`, as in `0.6.1`.** Rejected: it is
  the exception this change removes. A rejected plan leaves the file, and without git
  `undo` does not remove it.
- **Alternative B: values only through the decisions' `values` key.** Rejected: the
  values must exist at the dry run, so that the owner sees each proposal before `apply`;
  and on a base on the source's version the plan would be up to date, so `apply` would
  stop before it saves them.
- **Alternative C: `--values` on top of an existing `.kb-onboard.json`.** Rejected: two
  sources of values need a merge rule, and such a base has its routes: a new key is a
  `QUESTION` answered in the decisions' `values`; a changed answer is the owner's edit of
  the file.

### D2. The decisions' `"take"`: `apply` writes the proposal of a file with a `null` output hash

Each rendered entry of an upgrade plan gets `takeable`: true when its status is `edited`,
its stamp entry records a `null` output hash, and no link or junction is on its path. The
summary line of such a file becomes "not provably untouched (no output hash since
adoption): a proposal (see --diff); written only if the decisions' "take" names it". A
`takeable` file joins `write_paths`, so the dry run warns about uncommitted work in it.

The decisions take a list of paths:

```json
{"take": ["AGENTS.md", "CLAUDE.md"]}
```

`apply` checks the list before anything else: not a list of paths, a path that is not an
instruction file of the plan, or one that is not `takeable` stops it with "Nothing was
written", naming the path and its reason. In an adoption no entry is `takeable`, and the
message says to take the proposal in the upgrade that follows. For each path, `apply`
writes the plan's `payload/render/<path>`, checked against the hash the plan recorded
for it (`verified`), as one step of its transaction with the hash the dry run read
(`L`), and the stamp it writes in the same transaction records `{template,
template_hash, output_hash}` for the file. The file is then proven untouched, and later
upgrades re-render it (`AGENTS.md` by default when its template changes, the others on
request). It is listed under "wrote", not under "proposal only".

- **Only a `null` output hash.** A recorded hash that differs proves an edit after the
  stamp recorded the file. A `null` hash proves nothing either way, and it is the class
  the summary already calls "not provably untouched". The owner decides with the diff in
  front of them; the default keeps the file, which stays a proposal.
- **Not through a link.** The dry run stops on a link in any path it might write. A file
  the owner keeps as a link (`AGENTS.md` pointing to `CLAUDE.md`) is only a proposal
  today; making it `takeable` would stop every such plan. It stays a proposal, and a link
  made after the dry run stops `apply` (`target_of`).
- **`content/WRITING_STYLE.md` can be taken.** Taking its proposal is the owner's explicit
  request for that file, which "Notes are never touched" allows for a re-render; the
  requirement now says so.
- **The bytes the owner saw.** `apply` writes the payload, not a new rendering: it is what
  the diff showed, and the plan's hash proves it is unchanged.
- **Alternative A: reuse `"rerender"`.** Rejected: `"rerender": true` and the default
  request for `AGENTS.md` reach files without naming them, a hand-edited one among them.
  A take names each file.
- **Alternative B: let `"take"` write any `edited` file.** Rejected (Non-Goals): it would
  overwrite edits the stamp can prove.

### D3. `--rerender` keeps a plan pending while it holds a proposal `"take"` can write

In `plan_upgrade`, a plan made with `--rerender` is not up to date while any entry is
`takeable`. Without `--rerender`, nothing changes.

On a base already on the source's version, with tracked values, a `null`-hash file that
differs from its rendering leaves the plan up to date, and `apply` stops before it reads
`"take"`. Two cases reach it: an adoption onto the newest release (R is the source's
version) that recorded `null`, and a base whose owner merged a proposal by hand.
`--rerender` is the owner's request to refresh every instruction file, so it is the
moment to offer the proposal. The skill adds it in the cycle after an adoption onto the
source's version that left a file not provably untouched.

- **Alternative A: any `takeable` file keeps the plan pending.** Rejected: a file the
  owner merged by hand keeps its `null` hash for good, and every later plan would be
  pending.
- **Alternative B: `apply` acts on an up-to-date plan when the decisions take a file.**
  Rejected, as in `fix-upgrade-trial-findings` D4: up to date means nothing to apply, for
  the owner and for the skill, which ends there.
- **Alternative C: the hand copy stays the route on the source's version.** Not taken: the
  base adopted onto the newest release is the case the skill sends there, and it would get
  none of the guards this change is for.

### D4. The route, and what the plan and the skill say

The route for a stamped base without `.kb-onboard.json`, with who does each step:

1. A dry run lists the keys and warns (the warning below).
2. The agent proposes a value for each key from the base's current `CLAUDE.md`,
   `AGENTS.md` and `content/WRITING_STYLE.md`, pointing at the source's `brain-onboard`
   skill for what a key means. The owner confirms or corrects each. The agent writes them
   as JSON to a file in the temp directory or its scratchpad, never in the base.
3. A dry run with `--values <file>` and `--diff` renders each file: proven untouched → as
   any untouched file; not provably untouched → a proposal the owner can take; edited by
   hand → a proposal.
4. One review table. For each file that can be taken, after its diff: take the proposal
   whole? Default no: the file stays as it is and later upgrades keep proposing.
5. `apply` saves the values, writes the files taken, records them; `commit` makes one
   commit.

An unstamped base goes through its adoption with `--values` (the values are saved, a file
equal to R's rendering is recorded) and then the upgrade, where the proposals are taken;
when R is the source's version, that upgrade runs with `--rerender` (D3).

The plan's warning for a base without `.kb-onboard.json` (`render_inputs_warning`):

> `.kb-onboard.json` is missing, so these instruction files cannot be re-rendered:
> `AGENTS.md` (its template changed since the stamp recorded it), `CLAUDE.md`. Without
> values the plan cannot compare a file with its template, so a file not marked may be
> just as old. To refresh them, write values for `HAS_TEAM (true or false)`, `KB_NAME`,
> … as a JSON object to a file outside the base and run this dry run again with
> `--values <file>`; apply saves them to `.kb-onboard.json`. Each file is then
> re-rendered if the stamp proves it untouched, and otherwise a proposal: review it with
> `--diff`, then take it whole (its path in the decisions' "take") or merge it by hand.

In an adoption it adds: "Passed with --values, they also let this adoption record a file
that equals release R's rendering as untouched; take the other proposals in the upgrade
that follows."

The skill:

- **Rules.** "Nothing in the base changes until the owner approves a plan" loses its
  exception. Values files go where plans and decisions go: outside the base.
- **Phase 3** gains the line with `--values VALUES`, used when the dry run says
  `.kb-onboard.json` is missing (steps 2-3 above, before the table).
- **Phase 4.** A file "not provably untouched" gets the question "take the proposal
  whole?" after its diff, default no; on a yes its path goes in `"take"`. The item for a
  missing `.kb-onboard.json` describes steps 2-3. The way out by hand is gone.
- **Phase 5.** The decisions' JSON shows `"take"`; `values` add to the plan's.
- **Phase 7.** `commit` adds `.kb-onboard.json` when `apply` wrote it. After an adoption
  onto the source's version that left a file not provably untouched, the upgrade cycle
  adds `--rerender`; when the owner then takes nothing and nothing else is pending, the
  plan is rejected.

## Risks / Trade-offs

- [The values file stays outside the base after the run] → it holds the owner's confirmed
  answers and nothing else, in the same place as the decisions file; the plan's own copy
  is in the plan's temporary folder, which `commit` or Phase 8 deletes.
- [A `"take"` overwrites a file the owner may have edited (a `null` hash cannot tell)] →
  only a file named in `"take"`, after its diff, default no; git, or the backup and
  `undo` without git, keep the old file.
- [D3: an owner who plans with `--rerender` and takes nothing gets a commit that only
  changes the stamp's `updated` time] → the skill rejects such a plan instead.
- [A base with `.kb-onboard.json` cannot use `--values`] → its routes exist: `QUESTION`
  lines and the decisions' `values` for a new key, the owner's edit for a changed one.
- [A file behind a link is never `takeable`] → as today: a proposal the owner merges by
  hand.
- [A flag written as the string `"false"` turns its block on] → the skill writes flags as
  JSON booleans; the engine checks no value's meaning, as with `.kb-onboard.json` today.

## Migration Plan

No migration in this repository. In a base, `plan --values` and `"take"` act in the
upgrade to this release: Phases 3 and 5 run the engine of the release being installed. The
skill text (Rules, Phases 3, 4, 5 and 7) is read from the base's own `SKILL.md`, so a
stamped base gets it one upgrade later; until then the plan's warning names `--values` and
`"take"`. Bootstrap follows the unpacked copy of the new skill, so a base too old to have
the skill gets the new text at once.

## Open Questions

None. The maintainer's decision of 2026-12-08 sets the scope (both halves of Q1, in a
change of their own); the choices made inside it are D1-D3, each with its alternatives.
