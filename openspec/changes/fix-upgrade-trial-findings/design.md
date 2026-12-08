# Design

## Context

A trial upgrade of one of the oldest bases (onboarded before `0.1.0`) from a local clone
of the template found four weaknesses (`proposal.md` has the account):

1. `fetch` named the engine in the clone's working tree while `plan` read the tag, so the
   engine that planned the upgrade was not the one of the release it installed (D1).
2. `fetch` reported `tag: null` for the clone, so the owner agreed to run it without
   seeing its tag (D2).
3. The base had no `.kb-onboard.json`. `CLAUDE.md` and `AGENTS.md` could not be
   re-rendered, the plan only said "changes can only be proposed", and after the upgrade
   both still named the old commands (`/ingest`) and a script path the release had
   renamed. The plan gave no route (D3, D4, D5).
4. graft's folder `graft/` is in the manifest's `exclude` but not in the template's
   `.gitignore`, so graft appends its own lines to a base's `.gitignore`, a template-owned
   file, and the next release that changes `.gitignore` asks about them as the owner's
   edit (D6).

Terms:

- A **base** is a knowledge base made from this template. Its **owner** runs
  `/b:upgrade`, the skill (`.claude/skills/brain-upgrade/SKILL.md`) that an agent follows
  in phases: 1 `fetch` (the source, its provenance, the owner's consent), 2 adopt or
  upgrade, 3 `plan` (the dry run, read-only), 4 one review table, 5 `apply` (with a
  decisions file), 6 merges, 7 `commit` and follow-up, 8 delete the temporary folders.
  **Bootstrap** replaces Phase 1 for a base too old to have the skill. The **engine** is
  `upgrade.py`, at `.claude/skills/brain-upgrade/scripts/upgrade.py` in a template tree;
  the skill calls the one `fetch` names `ENGINE`.
- **Instruction files** (`CLAUDE.md`, `AGENTS.md`, `content/WRITING_STYLE.md`) are rendered
  from `*.template.md` with the owner's onboarding answers in `.kb-onboard.json`.
- The **stamp** (`.kb-template.json` in the base root, written by `apply`) records the
  template version and commit, the hash of each template-owned file, and for each
  instruction file its template, the template's hash and the **output hash**: the hash of
  the file as last rendered. A file whose hash equals its output hash is **proven
  untouched** and may be re-rendered (**writable**); `--rerender`, or for `AGENTS.md` a
  changed template, **requests** it. A `null` output hash proves nothing, so such a file
  only gets a proposal: the plan's `payload/render/<path>` and a diff.
- **Adoption** (`plan --adopt`) gives a base without a stamp its first one. It aligns the
  base with the nearest release, **R**, writes no instruction file, and records an output
  hash only for a file that equals R's rendering, `null` otherwise.
- The **manifest** (`.kb-manifest.json`) gives every template path a class (author,
  rendered, owned, seeded) and lists in `exclude` the paths no release ships.

Facts checked on 2026-12-07 at `e11ed99` (0.6.0):

- **Sources** (`sources.py`). A git clone is read with `git archive <ref>`: the ref is
  `--ref`, else `v<--to>`, else the tag `v<version of HEAD's manifest>` when that tag
  exists and carries the same version, else `HEAD` with a "not a release" warning.
  `Source.release` is true when the tag `v<version>` names the commit that was read.
  Untracked and ignored files never enter the tree. `Source.materialize(dest)` writes a
  tree to disk.
- **`fetch`** (`upgrade.py`, `cmd_fetch`) runs from the base's own copy of the engine. It
  resolves the source, checks provenance and consent, then for a zip or a download writes
  the tree to a new folder `kb-upgrade-…` in the temp directory and prints
  `root`, `engine` (`<root>/.claude/skills/brain-upgrade/scripts/upgrade.py`) and
  `temp_folders`. For a git clone it sets `root` to the clone itself: `engine` is the file
  in the clone's working tree.
- **Provenance** (`provenance`). Only an HTTPS download from GitHub is verified. Since
  `604c2ad` (a security review: a clone's origin remote proves nothing), a clone falls into
  the same branch as a folder or a zip: `repository`, `tag` and `verified` are `null`. Its
  `commit` is still reported (read with git), and so is its claimed repository.
- **Rendered files** (`planner.plan_rendered`). Without `.kb-onboard.json` an entry gets
  status `no-values`. Nothing is rendered, so the plan has no `payload/render/<path>` and
  `--diff` has nothing to show. The summary line is "`.kb-onboard.json` is missing, so
  changes can only be proposed". A `no-values` entry never makes the plan "not up to
  date" (`test_changed_template_without_render_inputs_stays_up_to_date`): otherwise a base
  without render inputs would never be up to date.
- **The way out the skill offers** for a file with a `null` output hash: copy the plan's
  `payload/render/<path>` over the file, commit, plan again; the file is then `current`
  and `apply` records its hash. The spec scenario "Proposal taken whole" promises this.
  It holds only while the plan is not up to date. On a base that is already on the
  source's version, the plan for a `current` file is up to date, `apply` stops at "Up to
  date: nothing to apply", and the hash is never recorded.
- **`summary()`** prints the warnings, then returns at "Up to date" before the block of
  instruction files.
- **The history index** (`known-hashes.json`, `Source.index`) lists every path each owned
  and author-class file has had in every commit; the stamp's `files` lists the owned
  paths of the base's version. `planner.renamed_to` guesses a new name (one folder gained
  a prefix, or one folder was inserted).
- **graft**, a code-index tool some owners run in their base, was checked on 2026-12-07
  with `graft build` in two scratch repositories. It writes `graft/` and `.ignore`. When
  no line in `.gitignore` ignores `/graft/`, it appends these three lines (a blank line,
  its comment with an em dash, the rule) after the file's final newline:

  ```text

  # graft's local graph cache — regenerable, not committed (run `graft build`).
  /graft/
  ```

  A `.gitignore` that already has `/graft/` stays as it is. A rule in
  `.git/info/exclude` does not stop it from appending.
- **`.gitignore`** has the same content in every release since `0.4.0`.
- **The skill.** Phase 1 runs `fetch --source <folder or zip>` and Phase 3
  `plan --source SOURCE --allow-repository <repo>`, both without `--to`. Both read the tag
  of the version in `HEAD`'s manifest when the tag exists, so when the clone's `HEAD` is
  past that tag, or its working tree holds edits, `plan` reads the tag's tree while the
  engine that runs is the working tree's. Bootstrap step 2 reads a clone's provenance with
  `git describe --tags` and `git rev-parse HEAD`, and step 3 runs the engine "of the
  unpacked copy".
- **Consent.** `fetch` stops on an unverified source (a folder, a zip or a clone) and
  prints its claims. The agent shows them to the owner, and only on an explicit yes runs
  `fetch` again, and later `plan`, with `--allow-repository <the claimed repository>`.

## Goals / Non-Goals

**Goals:**

- The engine that plans an upgrade from a clone is the engine of the tag the plan
  installs, whatever the clone has checked out.
- The owner sees a clone's tag before agreeing to run its engine.
- A base without `.kb-onboard.json` learns, from the plan alone, which instruction files
  cannot be re-rendered (and which of them have a template that changed since the stamp
  recorded it), which values (keys) would let the engine render them, and the steps to
  refresh them. An owner who takes the proposals ends with a stamp that records the files, so
  later upgrades can re-render them while they stay untouched (`AGENTS.md` by default
  when its template changes, the others on request).
- An instruction file that still names, as a full file path or a `/command`, something the
  template once shipped and no longer ships is named in the plan.
- graft finds its folder ignored in a base made from this release on and leaves
  `.gitignore` alone; a base on `0.4.0` or newer whose only change to `.gitignore` is
  graft's lines becomes current, so a later change of the template's file reaches it
  without a question; and the release check catches the next folder that is excluded but
  not ignored.

**Non-Goals:**

- A new way for `apply` to overwrite an instruction file that cannot be proven untouched
  (see D3, alternative B, and question Q1).
- Guessing values for `.kb-onboard.json` in the engine. The agent proposes them to the
  owner; the engine only lists the keys.
- Scanning the base's `README.md` for stale names (it belongs to the base; Phase 7 already
  reminds the owner), and running the steps a `CHANGELOG.md` entry asks for after an
  upgrade (`/b:reindex`, `/b:lint`), which write to `content/`.
- Making a clone, a folder or a zip a verified source.
- A release. The manifest version and `known-hashes.json` stay as they are.

## Decisions

| Decision | Finding | Spec delta | Tasks |
|---|---|---|---|
| D1 | 1 | template-upgrade: ADDED "A clone source runs the engine of the tag it is read from" | 1, 6.5 |
| D2 | 2 | same requirement, scenario "Tag of a clone" | 2 |
| D3 | 3 | template-upgrade: ADDED "A base without render inputs …"; MODIFIED "Rendered files are re-rendered …" (scenario "Render inputs missing") | 3.1-3.2, 3.7-3.9, 6.1, 6.5 |
| D4 | 3 | template-upgrade: MODIFIED "Up-to-date instances and downgrades" | 3.3-3.4, 3.8, 6.3 |
| D5 | 3 | template-upgrade: ADDED "Instruction files that name removed paths or commands are called out" | 3.5-3.6, 3.10, 6.2, 6.4 |
| D6 | 4 | template-manifest: both ADDED requirements | 4, 6.6 |

### D1. `fetch` unpacks the tree it read from a clone and names the engine there

`cmd_fetch` treats a git source like a zip or a download: it writes the tree that
`git archive <ref>` produced into a new `kb-upgrade-…` folder in the temp directory, the
same nested folder a zip gets, and sets `root` and `engine` there. The `kb-upgrade-…`
folder is in `temp_folders`, so Phase 8's `cleanup` deletes it. This happens after the
consent checks, as for a zip: an unaccepted source is still not written anywhere.

- The engine that runs is the engine of the ref that `plan` will read: whatever `--ref`
  or `--to` names, else the tag of `HEAD`'s version, else the committed `HEAD` with the
  "not a release" warning. Uncommitted edits in the clone never run.
- The skill always passes `--to X.Y.Z` with a clone, so `fetch` and `plan` resolve the same
  tag. X.Y.Z is the release the owner asks for; the agent proposes the newest `v*` tag in
  the clone (`git -C <clone> tag --list "v*" --sort=-v:refname`). Without that tag,
  `fetch` stops with "no such git ref" and nothing is written.
- **Alternative A: refuse when the clone's `HEAD` is not the tag.** Rejected: the owner
  would have to check out the tag in their own clone, which changes it, and the tree
  `plan` reads is already exactly the tag.
- **Alternative B: print `git archive` instructions.** Rejected: the skill would carry a
  manual step that `fetch` can do with code it already has.
- **Alternative C: `plan` checks that its own engine files equal the same paths in the
  tree it read, and warns on a mismatch** (review IC-2 and DE-M4). It would cover every
  route, also hand runs, a stale copy of the skill and a tag moved between `fetch` and
  `plan`. Not taken here: it changes the requirement that the engine runs from the source
  being installed into one the engine enforces, it helps only from the release that ships
  it, and D1 removes the cause for clones. Left to the maintainer (Q4).

The skill upgrades from a clone only to a tagged release. The committed-`HEAD` path ("not a
release") stays for hand runs, for example a maintainer trying an unreleased tree.

The skill changes with it. Phase 1 step 1 passes `--to X.Y.Z` with a clone and sets
`VERSION=X.Y.Z`. Phase 3 keeps `--to VERSION` next to `--source SOURCE` for a clone.
Bootstrap, which has no engine to run `fetch`, reads a clone's provenance from the tag
(`git -C <clone> rev-parse vX.Y.Z^{commit}`, the manifest from
`git -C <clone> show vX.Y.Z:.kb-manifest.json`), writes the tag as a zip outside the base
(`git -C <clone> archive --format=zip -o <zip> vX.Y.Z`), unpacks that zip outside the base
and follows the copy of `SKILL.md` in the unpacked tree, with the engine next to it. The
plan keeps the clone as `SOURCE`, with `--to X.Y.Z`: the zip only supplies the engine. An
adoption onto an older R reads R from the clone's tag; with the zip as the source it would
fall back to a download and fail offline. The agent deletes the zip and the unpacked copy in
Phase 8.

### D2. `fetch` reports the tag a clone holds, as git read it

For a git source, `provenance` sets `tag` to `v<version>` when `Source.release` is true:
the tag `v<version>` in that clone names the commit `fetch` read. Otherwise `tag` stays
`null`, as it was. `verified` and `repository` stay `null`. `check_verified` is unchanged,
so `fetch` still stops on the clone until the owner's yes adds `--allow-repository`, and
the warning it stops with lists the tag among the claims: "it says it is `<repo>`, tag
`<tag>`, at commit `<commit>`, and nothing here proves any of it".

- **Alternative: a separate `claimed_tag`, as `claimed_repository` stands next to a `null`
  `repository`.** Rejected: the repository of a clone is a claim of its files, while the
  tag and the commit are read with git in that clone, from the same place; the commit is
  already reported in `commit`, so the tag goes in `tag`, with `verified` saying what is
  proven.

This loosens nothing that `604c2ad` closed. That change stopped a clone from counting as
verified through its origin remote. It dropped the tag along with the repository,
although the tag comes from the same place as the commit `fetch` already reports: git, in
that clone. A folder and a zip keep `tag: null`. A zip carries only a commit, in its
comment.

### D3. A base without `.kb-onboard.json` gets the keys to ask for and the steps to refresh its instruction files

In `plan_rendered`, an entry with status `no-values` also gets `missing`, the keys its
template needs, and `flags`, those of them that are conditional flags. They are found
with the source's own `render.py`: render with no values, give every key it reports
missing a non-empty placeholder, and repeat until it renders. A placeholder is truthy, so
the keys inside conditional blocks count too, and the renderer stays the only code that
knows the template syntax. A function in `render.py` that lists the keys was not taken:
the planner runs the source's `render.py`, and the releases already out have none.

The planner's common last step, `finish()`, adds one warning, so it prints before the
"Up to date" line and in an adoption too:

> `.kb-onboard.json` is missing, so these instruction files cannot be re-rendered:
> `AGENTS.md` (its template changed since the stamp recorded it), `CLAUDE.md`. Without
> values the plan cannot compare a file with its template, so a file not marked may be
> just as old. To refresh them, save values for `HAS_TEAM (true or false)`, `KB_NAME`,
> `KB_OWNER`, … to `.kb-onboard.json` in the base root and run this dry run again. Each
> file is then re-rendered if the stamp proves it untouched, and otherwise a proposal:
> review it with `--diff`, and take it whole (copy the plan's `payload/render/<path>` over
> it, commit, plan again) or merge it by hand.

The mark is only what the plan can know without values: the template the stamp recorded
for the file (its hash) differs from the source's; in an adoption, release R's template
differs from the source's ("changed after release R"). An unmarked file is not shown to be
current: a base adopted straight onto the newest release has no mark at all, although its
`CLAUDE.md` may predate `0.1.0`. So the route is the same for every file listed, and D5's
scan is the only other sign of staleness without values. In an adoption the warning adds
that values saved before `apply` also let the adoption record a file that equals R's
rendering as untouched. The summary line for each such file is "cannot be re-rendered:
`.kb-onboard.json` is missing (needs `KB_NAME`, …)".

The route, with who does each step:

1. A dry run lists the keys (above).
2. The agent proposes a value for each key from the base's current `CLAUDE.md`, `AGENTS.md`
   and `content/WRITING_STYLE.md`, pointing at the source's `brain-onboard` skill for
   what a key means. The owner confirms or corrects each one, and the agent writes them to
   `.kb-onboard.json`. The dry run needs them on disk to render a diff, and `apply` runs
   only after a dry run. This is the one write before the owner approves a plan, and the
   skill's rule "nothing in the base changes until the owner approves a plan" names it as
   its exception. The file holds the owner's confirmed answers and no notes. It stays when
   the owner rejects the plan; `apply` did not write it, so without git it is not in
   `apply`'s backup and `undo` leaves it.
3. A dry run renders the files. Their output hash is `null`, so each one is a proposal
   with `payload/render/<path>` and a diff. In a git base the new `.kb-onboard.json` is
   untracked, so the plan is not up to date (D4).
4. Before approving any plan, per file, the owner either takes the proposal whole (copies
   it over the file and commits it) or merges by hand. A merged file stays the owner's:
   its hash stays `null` and later upgrades keep proposing.
5. A dry run finds a file taken whole `current` but not recorded (D4); `apply` writes the
   stamp, and `commit` commits it with `.kb-onboard.json`: two commits in all, the owner's
   and the upgrade's.

`apply`'s `values` key keeps its meaning: the answers to new placeholders of a file it
writes. `content/WRITING_STYLE.md` is refreshed only when the owner asks, as today.

- **Alternative A: ask the keys as `QUESTION` lines and let `apply` save them.** Rejected:
  the values must exist at the dry run, so that the owner sees each proposal before
  `apply`; on a base already on the source's version the plan is up to date and `apply`
  stops before it saves anything; and once saved, the files keep a `null` output hash,
  which no later release re-renders either.
- **Alternative B: let `apply` write a file with a `null` hash when the owner picks its
  proposal** (one dry run and the hand copy fewer). Not taken here: it changes the rule
  that only a file proven untouched is written (template-upgrade, "Rendered files are
  re-rendered …"). Left to the maintainer (Q1).
- **Alternative C: `plan --values <file outside the base>`** (review DE-M1). The dry run
  renders with those values and records them, "values to save" keeps the plan pending,
  and `apply` writes `.kb-onboard.json` through its `values` key, inside its transaction,
  backup and `commit` check. Nothing in the base would change before approval. Not taken
  here: a new option of `plan` and a new meaning of `values` in a change that fixes a
  trial's findings; with B it makes the route one cycle, so both belong in one change.
  Left to the maintainer (Q1).

### D4. A file that matches its fresh rendering but is not recorded in the stamp keeps the plan pending

In `plan_upgrade`, an instruction file whose status is `current` (the local file equals the
fresh rendering) and whose stamp entry is missing or differs from the entry the plan would
record (template, template hash, output hash) counts as pending, and the plan is not up to
date. `apply` then writes nothing but the stamp, which now records the hash. The summary
line says "matches the new template; the stamp will record it". `commit` gives a plan whose
version equals the stamp's the subject `chore(template): refresh <repo> <version>`, not
"upgrade to".

The same requirement gains a second case (review ZO-2): in a git base, an untracked
`.kb-onboard.json` keeps the plan pending (before, it was a warning only). Only a commit
tracks it, and on a base already on the source's version nothing else would bring one, so
values the owner saved for a file merged by hand would never reach git. `apply` then
writes only the stamp, and `commit` adds the file.

This makes step 5 of D3, and the existing scenario "Proposal taken whole", work on a base
that is already on the source's version, for example a base adopted straight onto the
newest release, where no upgrade cycle follows. A base whose stamp already records its
files is unaffected: there the entries are equal.

- **Alternative: let `apply` refresh the stamp on an up-to-date plan.** Rejected: an
  up-to-date plan means nothing to apply, for the owner and for the skill, which ends at
  "Up to date"; a pending plan shows the one line that will change.
- **Alternative: pending only when the stamp's output hash is `null` or missing** (the
  case that motivates D4). Rejected: a stamp whose template or template hash differs from
  what the plan would record describes a file that is no longer on disk, for example one
  the owner merged by hand to exactly the new rendering. `apply` would record it in any
  other cycle; the narrower rule would leave the stamp wrong until the next release.

### D5. The plan names removed files and commands an instruction file still mentions

For each instruction file the plan leaves as it is (every one in an adoption; in an
upgrade every one that is not `current` and is not re-rendered), the planner reads the
local file and collects:

- **file paths** written in full from the base root (`a/b/c.py`);
- **commands**: `/name` and `/ns:name`, as their files `.claude/commands/name.md` and
  `.claude/commands/ns/name.md`.

An item is stale when the template once shipped it as a template-owned file and the tree
the base gets does not. In an upgrade, "once shipped" means the history index or the stamp
names it, and the tree is the source. In an adoption it means a state of R's history names
it (the index also holds states newer than R, and a path R does not ship yet is not
removed), and the tree is R. A stale item gets its new name when `renamed_to` finds one in
that tree. A starter note is left out: the base keeps it when the template drops it. One
warning per file: "`CLAUDE.md` names what this release no longer
ships: `/ingest` (now `/b:ingest`), `.claude/skills/reindex/scripts/build_indexes.py`
(now `.claude/skills/brain-reindex/scripts/build_indexes.py`)". These are the two kinds
of stale names the trial found.

Only what the template once shipped is checked, so the base's own skills and notes are not
named, unless they sit at a path the template once used (an edited skill the owner kept
when the template removed it). A folder, a path written without a slash, or a command
without its `/` is not checked: `renamed_to` matches files, not folders. The warning is
information: nothing is written because of it. Phase 7 of the skill offers to replace
each item with its new name, item by item on the owner's yes, in a commit of its own. A
file the stamp proves untouched (`writable`) is the exception (stage 9, CD-M4): an edit by
hand would end that proof, so its warning says to re-render it instead, and Phase 4 offers
its re-render in the decisions' `"rerender"`.

- **Alternative: one generic warning when the update range holds a BREAKING entry** (a
  `CHANGELOG.md` entry marked BREAKING between the base's version and the source's).
  Rejected: the owner would have to search the files themselves, and a base adopted onto a
  release past the BREAKING one would get no warning.
- **Alternative: no scan, one sentence in the skill** (the review's ZO-1). Not taken: once
  values exist, the diff shows the stale names, but only to an owner who reads a whole
  diff of a file they edited, and without values there is no diff. Left to the maintainer
  (Q3).

### D6. Ship graft's `.gitignore` lines; the release check requires excluded folders to be ignored

The template's `.gitignore` gets, at its end, graft's three lines exactly (Context). The
file is the same in every release since `0.4.0`, so in a base on `0.4.0` or newer whose
only change to `.gitignore` is graft's lines (committed or not), the file now equals the
template's: the upgrade counts it as current and asks nothing. A pristine `.gitignore` is
updated without a question, as any template-owned file.

This has a price (review DE-M2). Today the template's `.gitignore` has not changed since
`0.4.0`, so a base that edited it gets a silent `keep (yours)`, graft's lines included. D6
changes the file, so a base whose `.gitignore` holds anything else of its own gets a
conflict once, at the upgrade to this release. The answer is `keep`: the stamp then
records the new hash, and later upgrades keep the file silently while the template's file
stays as it is. `CHANGELOG.md` says so. A base with graft's lines only gains: it is
current now, and a later change of the template's file reaches it without a question.

`dev/check_manifest.py` (the release check, which `tests/run_tests.py` runs) gains a
check. The manifest's `exclude` lists paths no release ships; `graft/**` is one. For
every pattern of the form `<folder>/**` (one literal top-level folder), the rule that
ignores a path inside that folder must come from the root `.gitignore`, read with
`planner.ignore_rule`, which also discards a negated rule. A rule from
`.git/info/exclude` or a global ignore file does not count: the maintainer's checkout
ignores `graft/` in `.git/info/exclude`, which hid the gap. One folder is exempt (Q2):
`.kb-upgrade-backup/`, which brain-upgrade creates only in a base without git.
`CONTRIBUTING.md`'s description of the check names the new rule.

- graft's `.ignore` (which re-admits `graft/` to ripgrep) is not shipped. A base where
  graft already made one would get a conflict at the file's first upgrade. Without it, an
  untracked `.ignore` matches no class, and upgrades never look at it.
- **Alternative: our own comment above `/graft/`.** Rejected: the file would differ from
  graft's version by the comment, so bases whose `.gitignore` already has graft's lines
  would still get a question.
- **Alternative: a test that only `graft/` is ignored.** Rejected: the gap is a class (a
  folder the manifest never ships and a base still shows), and the rule costs one probe
  per pattern.

## Risks / Trade-offs

- [D1 adds a temporary folder to every `fetch` of a clone] → it is listed in
  `temp_folders` like the folder of a zip, and Phase 8 deletes it.
- [D1 and D2 act one release late] → see the Migration Plan.
- [D2 shows an unverified tag in the field a download verifies] → `verified` stays `null`,
  the warning lists the tag among the claims nothing proves, and `--allow-repository` is
  still required.
- [D3 has the agent write `.kb-onboard.json` outside `apply`, before any plan is
  approved] → only the keys the plan lists, each confirmed by the owner, in a file that
  holds no notes; the skill names it as the one exception to "nothing changes until the
  owner approves a plan". A rejected plan leaves it, and without git `undo` does not
  remove it. `apply` refuses to run when `.kb-onboard.json` changed after the dry run (it
  is among the files it checks), so the plan the owner approves is the one made with
  those values. Q1 offers a route without the exception.
- [D3 takes three dry runs and two commits for a file taken whole] → accepted for the
  oldest bases (onboarded before `.kb-onboard.json` existed) and bases whose
  `.gitignore` kept the file out of git. Q1 offers a shorter route.
- [D3's key discovery reads `render.py`'s error text] → the two messages are the same in
  every release that has `render.py`; a renderer that changes them yields no keys, and the
  warning still names the files.
- [D3 and D4 can make a plan "not up to date" where it used to be up to date] → only when
  `.kb-onboard.json` is untracked in a git base, or the stamp's entry for a file that
  matches its fresh rendering is missing or differs; then `apply` writes only the stamp,
  and `commit` adds the values. A git base that keeps the file untracked on purpose is
  not up to date until it commits it once.
- [D3 marks too few files] → without values the mark is only "the template changed since
  the stamp recorded it", so it misses a file that was already old when the stamp was
  written, every file of a base adopted onto the newest release among them. The warning
  says that an unmarked file may be just as old, and gives every file the same route.
- [D5 misses a stale reference without a slash, with `./` or with backslashes, and can
  name a template path a base mentions on purpose, or one under `~/` (the owner's own
  folder)] → it is a warning shown to the owner, and never blocks.
- [D5 skips a file the plan re-renders, and the owner can decline that re-render in the
  decisions (`"rerender": []`)] → the re-render's diff shows each stale name as a removed
  line before the owner declines it, and the next dry run scans the file again.
- [D6 asks every base with its own lines in `.gitignore` about it once] → `CHANGELOG.md`
  tells the owner to answer `keep`; the stamp then records the new hash.
- [D6 copies a third-party tool's comment] → if graft changes its wording, new bases get
  the template's version and nothing breaks; such bases are asked about `.gitignore`, as
  today.
- [D6 holds only while `.gitignore` stays as it is] → once a later release changes
  `.gitignore`, a base that has graft's lines and skips this release gets a conflict. The
  note for that release sits where its author will see it: next to the test that pins
  graft's lines (`dev/test_check_manifest.py`).
- [The release check makes every future `<folder>/**` exclude need a `.gitignore` rule]
  → that is its purpose; a folder only a base without git has joins the exemption.

## Migration Plan

No migration in this repository. Existing bases:

- **D3–D5 and D6's `.gitignore` lines** act in the upgrade to this release: `plan` runs
  the engine of the release being installed, and `.gitignore` is a template-owned file.
  The release check is author-class and never reaches a base. The skill text of D3 and D5
  (Phases 3, 4 and 7) is read from the base's own `SKILL.md`, so a stamped base gets it
  one upgrade later; until then the plan's warning carries the route itself.
- **D1 and D2** take effect in the first upgrade that starts from a base already on this
  release, because `fetch` runs the base's own engine. The upgrade to this release still
  runs the old `fetch`. Until then, a base that upgrades from a clone takes `ENGINE` from
  the tag as Bootstrap does (D1: a zip of the tag, unpacked outside the base), or upgrades
  by the default path (a verified download).

## Open Questions

The maintainer answered all four on 2026-12-08, each as recommended, and accepted the
cost of changing `.gitignore` (Risks, D6).

- **Q1. Should the route of D3 become one cycle, with `plan --values <file outside the
  base>` (D3, alternative C) and `apply` writing a file with a `null` output hash when the
  owner picks its proposal in the decisions (alternative B)?** The review (IC-1, DE-M1)
  showed that the route D3 keeps writes `.kb-onboard.json` before any plan is approved,
  and that the hand copy gets none of `apply`'s guards: the check that nothing changed
  since the dry run, the link check, the refusal on uncommitted work, the backup and
  `undo` without git, one transaction, and the hash recorded in the same stamp. The values
  through `apply`, and a per-file choice, default keep, offered only after the diff, would
  keep all of them. B changes the requirement "Rendered files are re-rendered on request,
  or when the template of AGENTS.md changed, and only if untouched"
  (`openspec/specs/template-upgrade/spec.md`). Recommendation: yes, both, in one change of
  its own after this one; this change keeps the rule. Alternative: keep this change's
  route for good. *Decided:* yes, both, in a change of their own after this one.
- **Q2. Should the template's `.gitignore` list `.kb-upgrade-backup/`?** Recommendation:
  no. Only a base without git has the folder, so the exemption in the check stays, and the
  template's `.gitignore` stays equal to graft's version of it (D6). Alternative: add it,
  and bases with graft's lines get a question about `.gitignore` once. *Decided:* no.
- **Q3. Keep D5's scan of instruction files?** The review split on it (ZO-1 against,
  IC-4 for connecting it to Phase 7). Recommendation: keep it, narrowed to files and
  commands, because the trial's stale names were exactly these. Alternative: drop it for
  one sentence in Phase 7, and rely on the diff once values exist. *Decided:* keep it,
  narrowed.
- **Q4. Should `plan` check that its own engine files equal the source's** (D1,
  alternative C; the review's IC-2 and DE-M4)? It is the one guard that also covers hand
  runs, a stale copy of the skill and a moved tag. Recommendation: yes, as a warning, in a
  change of its own; this change fixes the cause for clones. Alternative: rely on D1 and
  the skill. *Decided:* yes, as a warning, in a change of its own.
