---
name: brain-upgrade
description: 'Use when the user says "upgrade", "update the template", "pull template updates", "zaktualizuj szablon", "aktualizacja bazy", or asks which template version this base runs. Pulls a newer template release into this base: dry run, one review table, apply, one commit (an unstamped base is adopted first); then offers a declaration of note types built from the base. Never touches notes in `content/`. Do NOT use for setting up a fresh clone (use `/b:onboard`).'
---

# UPGRADE

Brings template improvements (skills, hooks, workflows, docs) into this base. The engine
is `scripts/upgrade.py` (Python standard library only, no git required). The scripts
make every decision that can be computed; you drive the order and talk to the owner.

## Rules

- **Consent before code runs.** The engine of a downloaded or named source is code from
  that source. Show the owner where it comes from and get an explicit yes before running
  it (Phase 1, step 5). No yes, nothing runs.
- **Dry run first.** Nothing in the base changes until the owner approves a plan. That
  holds for the values of a base without `.kb-onboard.json` too: they go to a file outside
  the base, the dry run reads them with `--values`, and only `apply` saves them (Phase 3).
- **Run the engine of the version being installed**, not this base's copy: the new
  version knows its own layout. The engine is `<source>/.claude/skills/brain-upgrade/scripts/upgrade.py`.
- **Notes are never touched.** Nothing under `content/` is written, except
  `content/WRITING_STYLE.md` when the owner asks for its re-render or takes its proposal.
- **The base's own files stay its own.** No plan writes a seeded file (`content/`,
  `README.md`, `schema.yml`). The only writes outside a plan are in Phase 7: the
  declaration of note types and the replacement of names the release no longer ships,
  each on the owner's yes and in a commit of its own.
- **One commit per cycle.** An adoption and the upgrade after it are two commits.
- **One review table per cycle**, the same approve-or-edit form as `/b:import`. Ask
  per file only for merges and for taking a proposal whole (Phase 4).
- Plans, decision files and values files go to the temp directory or your scratchpad,
  never into the base. A values file goes in the first dry run's temporary folder, which
  Phase 8 deletes.

## Phase 1 — The source, its provenance and the owner's consent

Run `fetch` with **this base's own copy** of the engine: it only reads and unpacks, and
it reports where the source comes from before any code from the source runs.

1. **The owner named a source** (a clone of the template, an unpacked release, or a
   release `.zip`):
   `python .claude/skills/brain-upgrade/scripts/upgrade.py fetch --source <folder or zip>`.
   `SOURCE=<folder or zip>` (a zip carries the release commit).

   For a **clone**, add `--to X.Y.Z`, the release the owner wants; by default the newest
   tag in the clone (the first line of
   `git ls-remote --refs --sort=-v:refname <clone> "refs/tags/v*"`).
   `VERSION=X.Y.Z`. `fetch` reads that tag from a private copy of the clone, so the clone's
   own git settings take no part, and unpacks it into a temporary
   folder, and the engine it names is the one there: whatever the clone has checked out,
   uncommitted edits included, never runs. Without such a tag `fetch` stops. Do not run
   git inside a clone the owner has not agreed to yet.
2. **No source named:** download the latest release (or `--to X.Y.Z`):
   `python .claude/skills/brain-upgrade/scripts/upgrade.py fetch [--to X.Y.Z]`.
   `VERSION=<provenance.version>`. There is no `SOURCE`: in Phase 3 the engine downloads
   this same release itself, and only such a download counts as verified. Tell the owner
   the archive path (`source.archive`): they can name it as a source later, offline, and
   then it is a zip like any other, which needs their yes in step 5.
3. `fetch` stops when there is no network. Say so, and ask for a release `.zip` or a
   local clone. Nothing has changed.

   Note the folders it lists in `temp_folders` (the download, the unpacked release or
   clone tag), or
   in its `Temporary folder` lines when it stops: Phase 8 deletes them.
4. If `engine_exists` is false, the source is older than `0.2.0` and cannot upgrade a
   base. Stop. Otherwise `ENGINE=<engine>` from the JSON.
5. **Provenance and consent.** Show the owner the `provenance` block in plain words:
   - repository, version, tag (or "not a tagged release"), commit (or "commit unknown":
     the source cannot prove which commit it is). A clone's tag is the one git shows on
     the commit read: a claim of that clone, like its commit;
   - where it came from (`from`: the download URL or the path they gave), and `verified`:
     what this base's engine itself established. Only one thing counts: an HTTPS
     download of that repository's tag from GitHub;
   - every line of `warnings`, in plain words.

   `fetch` itself stops in two cases, says why, and unpacks nothing:
   - **another repository** than the base's stamp names, or than the template's own when
     the base has no stamp: tell the owner outright that
     this base follows that repository, the source is another one, and upgrading from it
     replaces the template files with that repository's;
   - **an unverified source** (`verified` is null: a folder, a zip, or a local clone,
     whatever its origin remote says): it only claims its repository
     (`claimed_repository`) and commit, and nothing proves them; say exactly that.

   Only if the owner accepts it, run `fetch` again with `--allow-repository <the
   repository it names>`, and use the named source with the same option in Phase 3.

   Ask: *"Run the upgrade tool from this source?"* Only an explicit yes goes on; anything
   else ends here, with nothing run and nothing changed.

A base that does not have this skill yet: see **Bootstrap** below.

## Phase 2 — Adopt or upgrade

- No `.kb-template.json` in the base root → run the cycle below with `--adopt` first.
  Adoption aligns the base with the nearest template release R and writes the stamp.
  Then offer the upgrade from R as a second cycle.
- A stamp exists → one upgrade cycle. Never pass `--adopt`.

## Phase 3 — Plan (the dry run)

```bash
python ENGINE plan --instance . --to VERSION            # upgrade
python ENGINE plan --instance . --to VERSION --adopt    # adoption
```

The engine downloads `VERSION` itself and verifies it. The summary names the commit: if
it is not the commit the owner saw in Phase 1, stop and say so. A `WARNING` that the
engine making the plan is not the source's own means this plan came from other code than
the release it installs: check that you ran `ENGINE` from Phase 1 with the same source and
`--to`, and plan again with it. If it still warns, show it to the owner first among the
Phase 4 warnings.

For a source the owner named and accepted in Phase 1, replace `--to VERSION` with
`--source SOURCE --allow-repository <repository>`; for a clone, keep `--to VERSION` next
to them, so `plan` reads the same tag `fetch` unpacked. A folder, a zip or a clone without
that option is refused, the archive `fetch` saved included.

When the release changed `AGENTS.template.md` since the base's `AGENTS.md` was rendered,
an untouched `AGENTS.md` is re-rendered by default, because the agent reads it in every
session. Add `--rerender` when the owner
wants all of `CLAUDE.md`, `AGENTS.md` and `content/WRITING_STYLE.md` refreshed from the
new templates. Add `--diff <path>` or
`--diff all` to see changes; the plan is read-only, so re-running it is safe. An
adoption that is offline and needs an older release stops and names it; ask for that
release's `.zip` and add `--base <zip>`.

Read the summary and the plan file it names (`Plan: …`). Note every `Temporary folder
(…): <path>` line, of every dry run: the download and the folder of the plan and its
payload. A new dry run makes a new plan folder and supersedes the old one.

**`.kb-onboard.json` is missing** (the oldest bases, onboarded before the file existed, or
a clone of a base that kept it out of git): the warning names the instruction files that
cannot be re-rendered and the keys their templates need. Collect the values before the
review table. Propose a value for each key from the base's current `CLAUDE.md`,
`AGENTS.md` and `content/WRITING_STYLE.md` (name, owner, language, topics); a key marked
`(true or false)` turns a block of the template on or off: write it as JSON `true` or
`false`, never as a string, which always turns it on. The source's `brain-onboard` skill
holds the question behind each key. The owner confirms or corrects every value. Write the
confirmed values as one JSON object to a file in this dry run's temporary folder, never
into the base, and run the dry run again with the same options plus `--values <that
file>` and `--diff` for the named files. The base is not touched: the plan shows each
value, and `apply` saves them to `.kb-onboard.json`. When that plan still names a missing
value, add it to the file and run the dry run again: a file without a full rendering
cannot be taken. Review this last plan in Phase 4. Never write `.kb-onboard.json` into the
base yourself, not even when an older text of this skill says so.

If the summary says **Up to date**, report that, with every `WARNING` line above it in
plain words (a missing `.kb-onboard.json` is handled as above). When it names a file with
"to take it whole, plan again with --rerender", offer that: on a yes, run the dry run
again with `--rerender` and go on with Phase 4. Otherwise go to Phase 8.

## Phase 4 — One review table

Show the owner, in one message:

1. The version range and the `CHANGELOG.md` entries from the summary, **BREAKING**
   entries first, each with its "Existing bases" note.
2. Any warnings (not a release, an engine that is not the source's own, untracked
   `.kb-onboard.json` and an ignore rule that still hides it, uncommitted files, a missing
   `.kb-onboard.json`, instruction files that name what the release no longer ships). For
   such a file that the warning calls untouched, offer its re-render: on a yes it goes in
   the decisions' `"rerender"`.
3. One table of the actions: path, action, default (`[x]`/`[ ]`), note. Group them by
   action. Up-to-date files are a count, not rows.
4. The decisions that need an answer, with defaults:
   - each **CONFLICT** (changed in the template and in this base): keep, overwrite or
     merge;
   - **restore?** rows (files the owner deleted): default stays deleted;
   - unchecked **delete** rows (edited files the template removed): default keep. When
     the summary's **Renamed by the template** section names the file, say that its
     edits stay at the old name and do not move to the new one: the owner carries them
     over by hand, and the skill at the old name stays in use until they do;
   - **Executable bit** rows (files the template ships as executable): default yes, and
     on a `keep (yours)` file only the bit changes, the owner's text stays. Declining
     keeps the file as it is, and the row comes back at the next upgrade. A git hook
     that was skipped until now starts to run;
   - instruction files: re-render untouched ones? (default no, except `AGENTS.md` when
     the plan says it will be re-rendered: there the default is yes; an edited file is
     only a proposal either way);
   - each file the plan says `apply` can write whole ("a proposal (see --diff); apply
     writes it whole only if the decisions list it under "take""): it is **not provably
     untouched**, with no output hash since adoption. After its diff, ask on its own:
     take the proposal whole? Default no: the file stays as it is, with any edits in it,
     and later upgrades keep proposing. On a yes its path goes in the decisions'
     `"take"`; `apply` writes the proposal the owner saw and records the file, and later
     upgrades re-render it by default. A file that cannot be taken (edited by hand,
     behind a link, not tracked by git) stays a proposal: the owner may merge it by hand,
     after which later upgrades still only propose. Never copy a proposal over a file by
     hand: a take does it inside `apply`, with all of its checks;
   - **QUESTION** lines: a value for each new placeholder;
   - the values a `--values` dry run passed (Phase 3): show each one as the summary lists
     it, and the diff of every file the plan re-renders with them too: they were rebuilt
     from the files, and a warning that they do not reproduce an untouched file means one
     is wrong (correct the values file and run the dry run again). `apply` saves them to
     `.kb-onboard.json`, and the commit adds it. `content/WRITING_STYLE.md` is refreshed
     only when the owner asks for it or takes its proposal.
5. Seeded changes (starter content, `README.md` and the template's default
   `schema.yml` upstream) as information only, and the files the summary names as
   **Now your base's own** (at the release that hands `schema.yml` over): kept exactly
   as they are, pristine, edited or deleted, and never written by an upgrade again.

The owner approves, edits defaults, or rejects. A rejection ends the cycle: nothing was
written. Go to Phase 8.

## Phase 5 — Apply

Write the decisions to a JSON file outside the base:

```json
{
  "actions": {"path/of/file": true, "other/file": false, "conflicting/file": "merge"},
  "rerender": ["AGENTS.md"],
  "take": ["CLAUDE.md"],
  "executable": true,
  "values": {"NEW_PLACEHOLDER": "the owner's answer"}
}
```

Selectable rows take `true`/`false`; conflicts take `"keep"`, `"overwrite"` or
`"merge"`; rows you leave out keep their default. `rerender` is a list of paths or
`true` for all, and when you leave it out the plan's default holds (`"rerender": []`
keeps `AGENTS.md` as it is); `executable` is `true`, `false` or a list of paths, and
left out it means yes; `take` lists the files whose proposal the owner took whole, as the
plan names them; `values` are saved to `.kb-onboard.json`. Use `values` to add keys
only: a value the plan already rendered with is corrected in the values file (or in
`.kb-onboard.json`) and planned again, and `apply` refuses such a change when the plan
came from `--values` or the decisions take a file.

```bash
python ENGINE apply --plan PLAN --decisions DECISIONS
```

When `apply` says that nothing was taken and nothing was written (a plan made with
`--rerender` only so that a proposal could be taken, and the owner took none), there is
nothing to commit: go to Phase 8.

`apply` checks every planned file first and writes nothing if one changed since the
dry run (run the plan again), if a planned file has uncommitted work (ask the owner to
commit or stash it), or if a conflict has no choice. Without git it always creates
`.kb-upgrade-backup/<version>-<time>/`, copies every file it replaces or deletes there,
writes `backup.json` (every path it wrote or deleted, with its hash before and after),
and names the folder: `undo` works from it (see **Without a terminal**). `apply` deletes
no temporary folder: Phase 6 reads the plan's payload.

## Phase 6 — Merges

For each file `apply` lists as waiting for a merge: show the diff
(`plan … --diff <path>` from a fresh dry run is fine, or compare with the plan's
`payload/src/<path>`) and the `CHANGELOG.md` entry, then edit the file together with the
owner. The scripts never merge on their own.

## Phase 7 — Commit and follow-up

```bash
python ENGINE commit --plan PLAN
```

It stages only the applied files, the stamp and `.kb-onboard.json` (when `apply` wrote
it or it becomes tracked) and makes one commit: `chore(template): adopt <repo> <R>` or
`chore(template): upgrade to <repo> <version>`. Other uncommitted work stays as it was.
Without git it reports the backup folder instead. Last, it deletes the plan's own
temporary folder (the plan and its payload); the download stays. A step that fails
deletes nothing.

Then:

- walk the owner through each **BREAKING** entry's migration steps;
- when an entry renamed commands, remind the owner that their `README.md` still shows the
  old names: it is theirs, and the engine never writes it;
- when the plan warned that an instruction file names what the release no longer ships,
  offer to replace each item it lists with the new name it gives, item by item and only
  on the owner's yes, in a commit of its own (`docs: update renamed paths in AGENTS.md`).
  An item without a new name is for the owner to fix or keep. A file the warning called
  untouched is not edited by hand, even if the owner declined its re-render in Phase 4:
  an edit makes it the base's own, and later upgrades only propose its template;
- run what the entries ask for, typically `/b:reindex`;
- when the plan warned that a rule ignores `.kb-onboard.json`, run
  `git check-ignore -v --no-index -- .kb-onboard.json`. If it still names a line of the
  base's own `.gitignore`, offer to remove that one line in a commit of its own
  (`chore: stop ignoring .kb-onboard.json`). When the line is a pattern that also covers
  other files (`*.json`), offer instead to add `!.kb-onboard.json` after it. Do either
  only on the owner's yes: the engine does not change the rule itself. A rule in
  `.git/info/exclude` or a global ignore file is outside the base: tell the owner where
  it is;
- after an adoption, offer the upgrade cycle (Phase 3 without `--adopt`); when the
  adoption's warning said to plan it with `--rerender`, add it, so that the owner can
  take the proposals;
- **once per run, after the last cycle's commit** (the upgrade, or an adoption no upgrade
  follows), offer a declaration of note types when the base now has
  `.claude/skills/brain-lint/scripts/note_types.py` and its `schema.yml` is missing or
  has no `format: 2` line. Run, from the base root:

  ```bash
  python .claude/skills/brain-lint/scripts/note_types.py init
  ```

  Show its preview as it is: the declaration built from the base (the types it accepts
  today, their required fields as they are, their templates, the folders where at least
  two of a type's notes already sit), and the notes `/b:lint` would then warn about,
  grouped by type and folder. Say what it changes: lint starts checking where notes of a
  type with folders live (a warning, never a blocked commit), and ingest, compile and
  import place new notes by it. Ask once. On a yes run `init --write`; with git, commit
  `schema.yml` alone (`chore: declare note types`); without git, name the backup copy it
  printed. On a no, nothing changes: lint keeps the types and fields it had and checks no
  place, and the owner can run the same command later. When `init` refuses (PyYAML
  missing, or no type to declare), pass on its message and do not retry.

## Phase 8 — Clean up the temporary folders

Every run ends here, also one that stopped early (up to date, rejected, refused). After
the last cycle (after an adoption, the upgrade cycle that follows it), pass the folders
the run noted to **this base's own engine** (after the upgrade, the new one), in one
call:

```bash
python .claude/skills/brain-upgrade/scripts/upgrade.py cleanup --path <folder> <folder> ...
```

The folders are the `temp_folders` of every `fetch`, and every `Temporary folder` line of
every dry run: the downloads, and the folders of superseded plans and of plans that
ended without a commit. The folder of a committed plan is already gone (`Already gone`).
`cleanup` deletes only `kb-upgrade-…` folders directly in the temp directory that are not
links, and when one path is anything else it refuses and deletes nothing. It never
deletes by pattern, so another base's upgrade in progress keeps its folders. Keep the
download instead when the owner wants it for an offline upgrade later. A base whose own
engine is older than `0.5.0` has no `cleanup`: use `ENGINE`'s.

## Closing message

```
<Adopted <repo> <R> | Upgraded to <repo> <version> | Refreshed <repo> <version> (same version: the stamp, .kb-onboard.json or a taken proposal)>: <commit or backup folder>
Changed: <n> files (<added> added, <updated> updated, <deleted> deleted); kept yours: <k>
Now your base's own: <paths> | —
Note types: <declared in schema.yml (commit <sha>) | not declared: placement not checked; run note_types.py init later | already declared>
Next: <the migration steps of BREAKING entries, /b:reindex, …>
```

## Calibration

An upgrade goes wrong when it overwrites a file the owner edited without a question,
when it writes a file the base owns (a note, `README.md`, `schema.yml`), or when the
owner sees the changes only after the commit. Right: one dry run, one table, one commit
per cycle; every edit of the owner kept or asked about; the declaration of note types
offered once, as a preview, and written only on a yes.

## Bootstrap: a base without this skill

Bases created before `0.2.0` have neither this skill nor a stamp. Run the release's
engine directly against the base:

1. Get the release: a local clone of the template, or the release `.zip` from the
   repository's Releases page ("Source code (zip)"). The agent can download it with
   Python if the owner has no browser at hand:
   `python -c "import urllib.request as u; u.urlretrieve('https://github.com/plipowczan/second-brain-template/archive/refs/tags/vX.Y.Z.zip', 'kb-template.zip')"`
   (save it outside the base).
2. **Provenance and consent first.** The base has no engine to run `fetch`, so read the
   facts without running anything from the release: for a zip,
   `python -c "import json,sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); m=[n for n in z.namelist() if n.count('/')==1 and n.endswith('/.kb-manifest.json')][0]; d=json.loads(z.read(m)); print(d['repository'], d['version'], z.comment.decode() or 'commit unknown')" <zip>`
   (for a clone, from the tag of the release, not from what the clone has checked out, and
   from a copy, so that the clone's own git settings take no part:
   `git clone --no-local --mirror --config core.useReplaceRefs=false <clone> <copy>` with
   `<copy>` a new folder outside the base, then `git -C <copy> rev-parse vX.Y.Z^{commit}` and
   `git -C <copy> show vX.Y.Z:.kb-manifest.json` for the repository and version). Show
   the owner the repository, version, tag, commit and where it came from, as in Phase 1
   step 5, and ask for an explicit yes. No yes, stop.
3. Unpack it outside the base (a clone's tag first as a zip, outside the base, from the
   copy of step 2: `git -C <copy> archive --format=zip -o <zip> vX.Y.Z`) and follow **that copy** of
   this file, with
   `ENGINE=<unpacked>/.claude/skills/brain-upgrade/scripts/upgrade.py`, starting at
   Phase 2 (`--adopt`). A release you downloaded takes the default lines of Phase 3 with
   `VERSION=<the version from step 2>`: the zip only supplied the engine. A zip or clone
   the owner gave you, for example offline, takes `SOURCE=<zip or clone>`, and their yes
   from step 2 is the `--allow-repository <repository>` of Phase 3. A clone also takes
   `VERSION=X.Y.Z`, the tag of step 2, and keeps `--to VERSION` in Phase 3 whatever the
   unpacked copy of this file says, so the plan reads the tag; the zip of the tag only
   supplied the engine. Delete that zip, the copy of the clone and the unpacked copy in
   Phase 8.
4. When the nearest release R is `0.2.0` or newer, the adoption commit brings this skill
   into the base, and later upgrades start at Phase 1. With an older R it does not: the
   skill arrives with the upgrade commit, so run that cycle straight after the adoption,
   with the same `ENGINE`.

## What you trust

The trust anchor is the template repository on GitHub, reached over HTTPS: the one in the
base's stamp (`plipowczan/second-brain-template` by default). The upgrade tool you run is
code from the same source as the skills and hooks it installs, which run in every
session after the upgrade anyway. Releases are not signed; that is a deliberate decision
(2026-10-13). What protects the owner is seeing the provenance and agreeing before
anything from the source runs, the dry run, and one reviewable commit.

## Without a terminal

Every step is a command the agent runs for the owner. In tools without native
`/slash` commands, ask: *"follow `.claude/skills/brain-upgrade/SKILL.md`"*. With git,
`git revert` undoes an update. Without git, `undo` does, from the update's backup folder:

```bash
python .claude/skills/brain-upgrade/scripts/upgrade.py undo --backup .kb-upgrade-backup/<version>-<time>
```

It puts back every file the update replaced or deleted and deletes the files it added,
the stamp included, but only while a file still holds what the update wrote: a file
changed since is kept and named, for the owner to compare with the backup by hand. It
writes nothing under `content/` except `content/WRITING_STYLE.md`, and nothing through a
link. Two updates are undone newest first: `undo` refuses the older one and names the
newer backup. A backup from before `0.5.0` has no `backup.json`; put its copies back by
hand.

To undo both the upgrade and the adoption before it, revert the newest commit first:
the upgrade, then the adoption. Reverting the adoption alone runs into conflicts,
because the upgrade changed the same files. An adoption or an upgrade that added
`.kb-onboard.json` (from `--values`, or a file git did not track before) removes it
again when reverted, and `git status` does not say so. Get the values back with:

```bash
git restore --source=<the commit that added it> -- .kb-onboard.json
```
