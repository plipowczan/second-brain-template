# Design

## Context

### Terms

Terms as `fix-upgrade-trial-findings` defined them, with the ones this change adds:

- A **base** is a knowledge base made from this template (the specs say **instance**). Its
  **owner** runs `/b:upgrade` (the specs say brain-upgrade): the skill
  `.claude/skills/brain-upgrade/SKILL.md`, which an agent follows in phases:
  1. `fetch` and the owner's consent;
  2. adopt or upgrade;
  3. `plan`, the **dry run** (read-only);
  4. one review table;
  5. `apply` with a decisions file;
  6. merges;
  7. `commit` and follow-up;
  8. delete the temporary folders.

  **Bootstrap** is the skill's section for a base too old to have the skill: the agent
  follows the unpacked source's copy of `SKILL.md`.
- The **engine** is `upgrade.py` with its modules (`planner.py`, `kbtemplate.py`,
  `sources.py`). The **source** is the release being installed; the skill runs the source's
  engine. A base is **on the source's version** when its stamp names that version.
- **Instruction files** (`CLAUDE.md`, `AGENTS.md`, `content/WRITING_STYLE.md`; the specs
  say **rendered files**) are rendered from `*.template.md` with the owner's onboarding
  answers, the **values**, kept in `.kb-onboard.json` in the base root. The specs call the
  values a rendering uses its **render inputs**: `.kb-onboard.json`, or, with this change,
  the values passed with `--values`. A file is **rendered in full** when its template has a
  value for every placeholder it uses.
- The **stamp** (`.kb-template.json`, written by `apply`) records three things for each
  instruction file: its template, the template's hash, and the **output hash** (the hash of
  the file as last rendered). A file whose hash equals its output hash is **proven
  untouched**, and a re-render may overwrite it. An **adoption** (the process that writes a
  base's first stamp, aligned with the nearest release **R**, the release whose files the
  base's files match best) records `null` for a file that does not equal R's rendering.
  The summary of a plan tells the two other cases apart: **edited by hand** (a recorded
  output hash that differs from the file) and **not provably untouched** (a `null` output
  hash: an edit, or an older rendering).
- A **proposal** is the plan's fresh rendering of an instruction file that `apply` does not
  write unless the owner takes it: the payload file `payload/render/<path>` and a diff
  (`plan --diff`). The **plan** is the JSON file the dry run writes, with its payload, in
  the plan's **temporary folder**, outside the base; `commit` or Phase 8 deletes it.
- The **decisions file** is the JSON the agent writes from the owner's answers in the
  review table and passes to `apply`. Its keys: `"approve"` (to **reject** a plan is to
  pass `"approve": false` to `apply`, or not to run `apply` at all; nothing is written),
  `"actions"`, `"rerender"`, `"values"` (answers to `QUESTION` lines, the plan's
  request for a value a new template needs) and, with this change, `"take"`. A re-render is
  requested at plan time with `--rerender` (every instruction file), and at `apply` with
  `"rerender"` (`true`, or a list of paths); without either, `AGENTS.md` is requested by
  default when its template changed.
- A plan is **up to date** when it has nothing to apply: `apply` stops at "Up to date:
  nothing to apply". Otherwise it is **pending**.
- A **cycle** is one pass of the skill: dry runs, one review table, one `apply`, one
  `commit`.
- The **hand copy** is the `0.6.1` route's way to take a proposal: the owner copies
  `payload/render/<path>` over the file by hand, commits, and plans again, and the next
  `apply` records the file. A **hand merge** is an edit of the file by hand towards the
  proposal: the file keeps its `null` output hash, so later upgrades still only propose.

### Facts checked on 2026-12-11 at `becd533`

- **Rendered entries** (`planner.plan_rendered`). The values come from `read_values`, which
  reads `.kb-onboard.json`. Without it an entry has status `no-values` and lists the keys
  its template needs. With values, an entry is `current` (the file equals the rendering),
  `writable` (proven untouched, differs), `edited` (rendered in full, differs, not proven
  untouched) or `missing-values` (not rendered in full).
- **The up-to-date rule** (`plan_upgrade`). A plan is up to date when the source's version
  equals the stamp's, no owned file (a file the template manages and the base does not
  edit as its own) needs action, no executable bit is missing, no file whose re-render was
  requested is proven untouched, the stamp records every `current` file, and, in a git
  base, `.kb-onboard.json` is absent or tracked. A `null`-hash file that differs from its
  rendering does not make the plan pending. `apply` returns at "Up to date: nothing to
  apply" before it reads any decision but `"approve"`.
- **`apply`'s values.** The decisions' `"values"` answer `QUESTION` lines. `apply` merges
  them into `.kb-onboard.json` as read from disk and writes the file as one step of its
  transaction, guarded by the hash the dry run read for it (`onboard_before`). A requested
  re-render reads `.kb-onboard.json` from disk; without it the file is "proposal only".
- **`apply`'s guards**, for every path it writes: nothing changed since the dry run
  (`stale_paths`, which covers every instruction file of the plan, the stamp and
  `.kb-onboard.json`), no link or junction on the path (`target_of`, and again right before
  the write), no uncommitted work in a git base (`dirty_paths`: modified, staged or
  untracked; an ignored file is not listed), in a base without git a backup folder with
  `backup.json` (`undo` works from it), one transaction that rolls back on any failure, and
  a postimage (the paths `apply` wrote, with their hashes) that `commit` checks before it
  commits.
- **The dry run's own checks** (`finish`). It stops when a link leads to the stamp, to
  `.kb-onboard.json`, or to any path in `write_paths` (planned actions, `writable` entries,
  executable-bit rows), and warns about uncommitted work in those paths. It warns about a
  `.gitignore` line that ignores `.kb-onboard.json` only when the file is on disk and
  untracked.
- **`commit`** commits the paths in `apply`'s postimage through a temporary index
  (`update-index --add`), so a file that a `.gitignore` line ignores is committed too.
- **The stamp** carries an `updated` time, so every `apply` writes a new stamp.
- **An adoption's `apply`** re-renders nothing. The adoption sets each instruction file's
  stamp entry by comparing the file with R's rendering; the payload's `render/<path>` holds
  the source's rendering.
- **The route of `0.6.1`** (`fix-upgrade-trial-findings` D3, "a base without render inputs
  is told the route", and `SKILL.md` Phase 4): the agent writes the confirmed values to
  `.kb-onboard.json` before any plan is approved, plans again, the owner makes a hand copy
  and commits it, the agent plans a third time, and `apply` records the file
  (`fix-upgrade-trial-findings` D4, "a file equal to its rendering is recorded"). The
  skill's rule "nothing in the base changes until the owner approves a plan" names the
  values as its one exception. The spec's requirement "Dry run by default" states the rule
  with no exception.

## Goals / Non-Goals

**Goals:**

- A stamped base without `.kb-onboard.json` refreshes its instruction files in one cycle:
  two dry runs (one that lists the keys, one with `--values`), one review table, one
  `apply`, one commit. An unstamped base takes one adoption cycle, then one upgrade cycle.
  Nothing in the base changes before the owner approves a plan.
- The values and every file written from a proposal go through `apply`, with all of its
  guards, and the stamp that `apply` writes records the output hash of each such file.
- The owner takes a proposal only after seeing its diff, one file at a time; by default
  the file stays as it is.

**Non-Goals:** as in the proposal, plus a release: the manifest version and
`known-hashes.json` stay as they are.

## Decisions

| Decision | Spec delta | Tasks |
|---|---|---|
| D1 | template-upgrade: ADDED "The dry run takes render inputs from a file outside the base"; template-adoption: MODIFIED "Rendered files are not written during adoption" | 1, 6 |
| D2 | template-upgrade: ADDED "Apply writes a proposal the owner takes"; MODIFIED "Rendered files are re-rendered …", "Notes are never touched" | 2, 6 |
| D3 | template-upgrade: MODIFIED "Up-to-date instances and downgrades" | 3, 5 |
| D4 | template-upgrade: MODIFIED "A base without render inputs is told …" (the warning); the skill, which no requirement covers | 4, 5 |

### D1. `plan --values <file>` renders with values from outside the base; `apply` saves them

`plan` takes `--values <file>`, in an upgrade and in an adoption. A helper in `planner.py`
reads the file before anything is planned, and `plan` stops with "Nothing was changed"
when:

- the file, resolved, is the base or inside it: the base changes only through `apply`;
- it is missing, not valid JSON in UTF-8 (a byte-order mark is accepted, as Windows
  PowerShell 5 writes one), not a JSON object, or an empty object (`apply` would save an
  empty `.kb-onboard.json` that renders nothing);
- the base has anything at `.kb-onboard.json`;
- git tracks `.kb-onboard.json` although it is gone from the working tree: the owner's own
  values are one `git restore` away, and the message says so.

The plan records the values as `values` (an object; `null` without `--values`). Every
rendering in the plan uses them instead of `.kb-onboard.json`: renderings of the source's
templates and, in an adoption, of R's templates. An adoption therefore records the output
hash of a file that equals R's rendering. In an adoption without values, the keys listed
are those that R's or the source's templates need, so one values file serves both; with
values that leave R's rendering short, the summary names the missing keys. The summary
shows each value `apply` will save ("Values from --values, which apply saves to
.kb-onboard.json: KB_NAME = "My KB", …"): the owner approves what `apply` writes, the values
are rendered into the instruction files anyway, and a flag written as the string `"false"`
shows as a string.

A plan with `values` is pending: the values are unsaved. `apply` renders and saves with the
plan's `values` when they exist, and with `.kb-onboard.json` otherwise; the decisions'
`"values"` may add a key, never change one the plan rendered with (D2 says why), and a
change stops `apply` with "correct the values file and plan again". `apply` writes
`.kb-onboard.json` as one step of its transaction, guarded by `onboard_before` (absent), so
the file has the guards of every other write: `stale_paths` refuses when something created
it after the dry run; in a base without git, the backup's `backup.json` lists it and
`undo` deletes the file if it still holds what `apply` wrote; a rollback removes it.
`commit` finds it in the postimage and commits it.

`finish` treats a file that `apply` will create like an untracked one: it warns when a
`.gitignore` line ignores `.kb-onboard.json` (the old template's `.gitignore` had one, and
the bases this change is for are the oldest). The values may be ones the agent rebuilt
from the files, so the dry run checks them where it can: when a file the stamp proves
untouched, whose template did not change, renders differently with them, the plan warns
that they differ from the values that file was rendered with.

- **Alternative A: the agent writes `.kb-onboard.json`, as in `0.6.1`.** Rejected: it is
  the exception this change removes. If the owner rejects the plan, the file stays, and in
  a base without git `undo` does not remove it.
- **Alternative B: values only through the decisions' `"values"`.** Rejected: the values
  must exist at the dry run, so that the owner sees each proposal before `apply`; and on a
  base on the source's version the plan would be up to date, so `apply` would stop before
  it saves them.
- **Alternative C: `--values` on top of an existing `.kb-onboard.json`.** Rejected: two
  sources of values need a merge rule, and such a base has its routes: a new key is a
  `QUESTION` answered in the decisions' `"values"`; a changed answer is the owner's edit of
  the file.
- **Alternative D: warn about keys no template uses.** Rejected: such a key is saved and
  used by nothing, and the key that was meant is already named, as a missing value of the
  file that needs it. The skill completes the values file and plans again (D4).

### D2. The decisions' `"take"`: `apply` writes the proposal of a file with a `null` output hash

A file **can be taken** when all of these hold, and the plan marks its entry `takeable`:

- the plan is an upgrade;
- the stamp records `null` as the file's output hash;
- the plan rendered the file in full and it differs from that rendering (status `edited`;
  a `null`-hash file equal to its rendering is `current`, and the plan records it without
  a take);
- no link or junction is on its path;
- in a git base, git tracks the file.

The summary line of such a file reads "not provably untouched (no output hash since
adoption): a proposal (see --diff); apply writes it whole only if the decisions list it
under "take"". A file that can be taken joins `write_paths`, so the dry run warns about
uncommitted work in it; `apply`'s own uncommitted-work check covers only the files the
decisions take.

The decisions take a list of paths:

```json
{"approve": true, "take": ["AGENTS.md", "CLAUDE.md"]}
```

`apply` checks the list before it writes anything. Each of these stops it with "Nothing
was written", naming the path and the reason:

- `"take"` is not a list of strings, or names a path twice;
- a path is not an instruction file of the plan, written as the plan writes it;
- a path cannot be taken (the message says which condition fails); in an adoption the
  message says to take the proposal in the upgrade that follows, planned with
  `--rerender` when the adoption brings the base to the source's version (D3);
- the decisions' `"values"` change a key the plan rendered with: a taken file is the
  payload, and `.kb-onboard.json` must still render it.

For each path, `apply` reads `payload/render/<path>` and checks it against the hash the
plan recorded for that rendering. It writes the file as one step of its transaction,
guarded by the hash the dry run read for the local file. The stamp written in the same
transaction records `{template, template_hash, output_hash}` for the file. The file is
then proven untouched, and later upgrades re-render it (`AGENTS.md` by default when its
template changes, the others on request). `apply` lists it under "wrote", not under
"proposal only".

- **Only a `null` output hash.** A recorded hash that differs proves an edit after the
  stamp recorded the file. A `null` hash proves nothing either way, and it is the class
  the summary already calls "not provably untouched". The owner decides with the diff in
  front of them; by default the file stays as it is, and its rendering stays a proposal.
- **Not through a link.** The dry run stops on a link in any path in `write_paths`. A file
  the owner keeps as a link (`AGENTS.md` pointing to `CLAUDE.md`) is only a proposal
  today; making it takeable would stop every such plan. It stays a proposal, and a link
  made after the dry run stops `apply` (`target_of`).
- **Tracked in a git base.** `apply` makes no backup in a git base: a commit keeps the
  file as it was. A file git does not track (ignored, or never added) would be lost, so it
  cannot be taken until it is committed; the summary says so.
- **`content/WRITING_STYLE.md` can be taken.** Taking its proposal counts as the owner's
  explicit request to re-render that file, the one exception "Notes are never touched"
  allows; the requirement now names it.
- **The bytes the owner saw.** `apply` writes the payload, not a new rendering: it is what
  the diff showed, and the plan's hash proves it is unchanged.
- **The spec's names stay.** The requirement "Rendered files are re-rendered …, and only
  if untouched" keeps its title, which still names the default, and its body names the
  take. A MODIFIED block keeps its scenario names too (OpenSpec refuses a block that drops
  one), so the scenarios "Proposal taken whole" and "Hand-edited rendered file" keep their
  names, and their text says that the first is the hand copy and the second a file that is
  not provably untouched.
- **Alternative A: reuse `"rerender"`.** Rejected: if `"rerender": true` or the default
  re-render of `AGENTS.md` also wrote `null`-hash files, it would overwrite files the owner
  never named, and a `null`-hash file may hold hand edits. `"take"` names each file.
- **Alternative B: let `"take"` write any `edited` file.** Rejected (Non-goals): it would
  overwrite edits the stamp can prove.
- **Alternative C: back up a taken file in a git base too.** Rejected: a commit already
  keeps every tracked file, and the one case it misses, a file git does not track, is
  rarer than the cost of a second recovery path next to git's.

### D3. `--rerender` keeps a plan pending while it holds a proposal `"take"` can write

On a base on the source's version, with tracked values, a `null`-hash file that differs
from its rendering leaves the plan up to date, and `apply` stops before it reads
`"take"`. Two kinds of base end up here: one adopted onto the source's version (R is the
source's version) whose adoption recorded `null`, and one whose owner declined a take or
made a hand merge.

- In `plan_upgrade`, a plan made with `--rerender` is pending while any entry can be
  taken. Without `--rerender`, the up-to-date rule stays as it is.
- An up-to-date plan names each file that can be taken, with "to take it whole, plan again
  with --rerender", and `apply` refuses a non-empty `"take"` on an up-to-date plan with the
  same advice instead of ignoring it.
- A plan pending only because of such entries (`take_only`: nothing else to write; a
  requested file that already equals its rendering counts as nothing) writes nothing when
  the decisions take no file: `apply` says "Nothing taken, and nothing else to apply" and
  writes no stamp. So a declined take never makes a commit that changes only the stamp's
  `updated` time.
- An adoption onto the source's version says, in its warning and in its refusal of
  `"take"`, that the upgrade that follows needs `--rerender`.

The plan says when to add `--rerender`; the skill does what the plan says and needs no
memory of an earlier cycle.

- **Alternative A: any file that can be taken keeps the plan pending.** Rejected: a file
  the owner made a hand merge of keeps its `null` hash for good, and every later plan
  would be pending.
- **Alternative B: `apply` acts on an up-to-date plan when the decisions take a file.**
  Rejected, as in `fix-upgrade-trial-findings` D4: up to date means nothing to apply, for
  the owner and for the skill, which ends there.
- **Alternative C: the hand copy stays the route on the source's version.** Rejected: the
  base adopted onto the source's version is the case the skill sends there, and it would
  get none of the guards this change is for.
- **Alternative D: an adoption takes a proposal, at least when R is the source's version.**
  Rejected: the adoption requirement's "SHALL NOT write" keeps an adoption to the stamp
  and the owned files, and D3 is needed anyway for a take that the owner declined and
  wants later.

### D4. The route, and what the plan and the skill say

The route for a stamped base without `.kb-onboard.json`, with who does each step:

1. A dry run lists the keys and warns (the warning below).
2. The agent proposes a value for each key from the base's current `CLAUDE.md`,
   `AGENTS.md` and `content/WRITING_STYLE.md`; for what a key means it consults the
   source's `brain-onboard` skill. The owner confirms or corrects each. The agent writes
   them as a JSON object to a file in the plan's temporary folder, never in the base.
3. A dry run with `--values <file>` and `--diff` renders each file: proven untouched →
   re-rendered as usual (`AGENTS.md` when its template changed, the others on request);
   not provably untouched → a proposal the owner can take; edited by hand → a proposal.
   When the plan still names a missing key, the agent completes the values file and runs
   this dry run again: a file that is not rendered in full cannot be taken.
4. One review table, with the values the plan shows. For each file that can be taken,
   after its diff: take the proposal whole? Default no: the file stays as it is, and
   later upgrades keep proposing.
5. `apply` saves the values, writes the files taken, records them; `commit` makes one
   commit.

An unstamped base goes through its adoption with `--values` (the values are saved, a file
equal to R's rendering is recorded) and then the upgrade, where the owner can take each
proposal; when R is the source's version, the plan says to plan that upgrade with
`--rerender` (D3).

The plan's warning for a base without `.kb-onboard.json` (`render_inputs_warning`):

> .kb-onboard.json is missing, so these instruction files cannot be re-rendered:
> AGENTS.md (its template changed since the stamp recorded it), CLAUDE.md. Without values
> the plan cannot compare a file with its template, so a file without that note may be
> just as out of date. To refresh them, write values for HAS_TEAM (true or false),
> KB_NAME, … as a JSON object to a file outside the base and repeat this dry run with
> --values <file>; apply saves them to .kb-onboard.json. Do not write .kb-onboard.json into
> the base first: that changes the base before any plan is approved. Each file the stamp
> proves untouched is then re-rendered as usual, and every other file is a proposal:
> review it with --diff, then list its path under "take" in the decisions to have apply
> write it whole (a file with no output hash only), or merge it by hand, after which later
> upgrades still only propose.

In an adoption it adds: "Values passed with --values also let this adoption record as
untouched each file that equals release <R>'s rendering; take the other proposals in the
upgrade that follows", and, when R is the source's version, ", planned with --rerender:
this adoption brings the base to the source's version, so without it that plan is up to
date."

The skill:

- **Rules.** "Nothing in the base changes until the owner approves a plan" loses its
  exception. Values files go where plans and decisions go: outside the base.
- **Phase 3** describes the dry run with `--values <file>`, used when the dry run says
  `.kb-onboard.json` is missing (steps 2-3 above, before the table), in prose: the test
  that reads Phase 3's command lines expects exactly the adoption and upgrade lines.
- **Phase 4.** A file the plan says can be taken gets the question "take the proposal
  whole?" after its diff, default no; on a yes its path goes in `"take"`. The item for a
  missing `.kb-onboard.json` describes steps 2-3. The hand copy is no longer offered; a
  hand merge stays, and the skill says what it costs (the file stays a proposal).
- **Phase 5.** The decisions' JSON shows `"take"`; `"values"` only add keys to the plan's.
- **Phase 7.** `commit` adds `.kb-onboard.json` when `apply` wrote it. When a plan says to
  plan again with `--rerender` to take a file, the agent offers that cycle.

- **Alternative A: take by default (default yes).** Rejected: a `null` hash may hide hand
  edits, and only the owner, with the diff, can tell.
- **Alternative B: one take question for all files.** Rejected: each file has its own
  diff and its own history; one answer would take files the owner did not look at.

## Risks / Trade-offs

- [The values file stays after the run] → it holds the owner's confirmed answers and
  nothing else, in the plan's temporary folder, which `commit` or Phase 8 deletes.
- [A take overwrites a file the owner may have edited (a `null` hash cannot tell)] → only
  a file listed under `"take"`, after its diff, default no; git keeps the old file (only a
  tracked file can be taken), or, in a base without git, the backup and `undo` do.
- [Values the agent rebuilt reach a proven-untouched file through the default re-render of
  `AGENTS.md`] → the plan warns when the values do not reproduce a proven-untouched file
  whose template did not change, and the review table shows the diff of every re-render.
- [The first upgrade to a release with this change runs the new engine under the base's
  own `0.6.1` skill text, which still writes `.kb-onboard.json` first] → the plan's warning
  says not to, and gives the new route. An agent that follows the old text still reaches a
  correct result: the engine keeps the hand route, a file the plan can take is taken with
  the values on disk, and only the write before approval remains, for that one upgrade.
- [A base with `.kb-onboard.json` cannot use `--values`] → its routes exist: `QUESTION`
  lines and the decisions' `"values"` for a new key, the owner's edit for a changed one.
- [A file behind a link, or one git does not track, can never be taken] → as today: a
  proposal the owner merges by hand; the summary says why.
- [A flag written as the string `"false"` turns its block on] → the summary shows each
  value as JSON, the skill writes flags as JSON booleans, and the engine checks no
  value's meaning, as with `.kb-onboard.json` today.

## Migration Plan

No migration in this repository. In a base, `plan --values` and `"take"` work in the
upgrade to the first release that ships this change: Phases 3 and 5 run that release's
engine. The skill text (Rules, Phases 3, 4, 5 and 7) is read from the base's own
`SKILL.md`, so a stamped base gets it one upgrade later; until then the plan's warning
gives the route (see Risks). A base too old to have the skill follows Bootstrap, which
reads the unpacked source's `SKILL.md`, so it gets the new text at once.

## Open Questions

None. The maintainer's decision of 2026-12-08 sets the scope (both halves of
`fix-upgrade-trial-findings` Q1, in a change of their own); the choices made inside it are
D1-D4, each with its alternatives.
