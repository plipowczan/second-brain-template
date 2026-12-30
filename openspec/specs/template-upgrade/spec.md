# template-upgrade Specification

## Purpose
Lets the owner of an instance pull a newer template version into it. The owner reviews
the plan first, the update lands as one change, and the owner's notes are never touched.

## Requirements

### Requirement: The update source works without git and offline

brain-upgrade SHALL accept as its source:

- a local directory (a template clone or an unpacked release);
- a local release `.zip`;
- when neither is given, a release archive downloaded over HTTPS from the repository
  recorded in the stamp. `--to <version>` selects the version, and the latest GitHub
  Release is the default.

Downloading SHALL NOT require git. Once the source is local, planning SHALL NOT require
network access. A local source SHALL need the owner's consent.

#### Scenario: Offline with a release archive
- **WHEN** there is no network, `--source` points to a release `.zip`, and the owner accepted it
- **THEN** the dry run completes

#### Scenario: Offline without a source
- **WHEN** there is no network and no `--source` is given
- **THEN** brain-upgrade stops before changing anything and explains how to pass a release `.zip` or a local clone

#### Scenario: Git clone as the source
- **WHEN** `--source` is a git working copy
- **THEN** files are read from the requested ref (by default the tag `v<manifest version>`, else HEAD with a "not a release" warning), and untracked or ignored files in that working copy are never used

#### Scenario: Downloaded archive is kept
- **WHEN** brain-upgrade downloads a release archive
- **THEN** it prints the archive's local path, so that the same file can be passed as `--source` later, offline, with the owner's consent

### Requirement: The upgrade logic runs from the source version

The upgrade logic SHALL be executed from the source being installed, not from the copy in
the instance. It SHALL be runnable against an instance path from an unpacked release.

#### Scenario: Instance that has no brain-upgrade yet
- **WHEN** the engine of an unpacked `0.2.0` release is run with `--instance` pointing to a base created before `0.2.0`
- **THEN** it plans the adoption (or, for a stamped base, the update) exactly as an instance-side run would

### Requirement: Dry run by default

brain-upgrade SHALL NOT change any file in the instance until the owner approves a plan.
The dry run SHALL show:

- the source and its location;
- the version range;
- every `CHANGELOG.md` entry between the two versions, with **BREAKING** entries marked;
- a per-file plan, with a diff for any file on request.

#### Scenario: Plain run
- **WHEN** the owner runs `/b:upgrade` and has not yet approved a plan
- **THEN** every file in the instance is byte-identical before and after, and the plan and changelog entries are shown

### Requirement: Owned files follow a three-way decision

For each template-owned file, brain-upgrade SHALL compare three hashes: the stamp baseline
(B), the new source (S) and the local file (L).

#### Scenario: Pristine file changed upstream
- **WHEN** L equals B and S differs from B
- **THEN** the file is updated to S without a question

#### Scenario: Local edit, upstream unchanged
- **WHEN** S equals B and L differs from B
- **THEN** the local file is kept and reported as locally edited, without a question

#### Scenario: Both sides changed
- **WHEN** B, S and L all differ
- **THEN** the owner chooses keep, overwrite or merge for that file, and nothing is written for it before that choice

#### Scenario: New template file
- **WHEN** S ships a file that has no baseline and does not exist locally
- **THEN** the file is added

#### Scenario: New template file collides with an instance file
- **WHEN** S ships a file that has no baseline, but a different local file exists at that path
- **THEN** it is treated as a conflict and the owner chooses

#### Scenario: Owner deleted a template file
- **WHEN** B and S exist but the local file is absent
- **THEN** the file stays absent unless the owner chooses to restore it

### Requirement: Files removed from the template are proposed for deletion

When a path has a baseline but the new source no longer ships it, the dry run SHALL
propose deleting the local file. The proposal SHALL be selected when L equals B. It SHALL
be unselected, with a warning, when the file was edited locally. A file SHALL be deleted
only if the proposal is still selected when the owner approves the plan.

#### Scenario: Renamed skill directory
- **WHEN** the new version renames a skill directory and the instance's old copy is pristine
- **THEN** the plan adds the new directory and proposes deleting the old one, selected

#### Scenario: Edited file the template removed
- **WHEN** the template removed a file the owner had edited
- **THEN** the deletion is proposed unselected with a warning, and the file stays unless the owner selects it

### Requirement: Rendered files are re-rendered on request, or when the template of AGENTS.md changed, and only if untouched

brain-upgrade SHALL re-render `CLAUDE.md`, `AGENTS.md` and `content/WRITING_STYLE.md` when
the owner asks for it. It SHALL also re-render `AGENTS.md`, and no other file, unless the
owner declines, when the source's template for it differs from the template hash the stamp
records for it, whether or not the update range holds a **BREAKING** entry. It SHALL
render from the source's templates and the render inputs, and SHALL write the result in
exactly two cases: the local file matches the stamp's output hash (a `null` hash never
matches), or the decisions take its proposal as the requirement "Apply writes a proposal
the owner takes" allows. Otherwise it SHALL show a proposal and leave the file unchanged,
and the summary SHALL say whether the file was edited or cannot be proven untouched
because its output hash is `null`.

#### Scenario: Untouched file, re-render requested
- **WHEN** the owner requests a re-render and `AGENTS.md` matches its recorded output hash
- **THEN** `AGENTS.md` is rewritten from the new template and the stamp records the new hashes

#### Scenario: Breaking release, untouched file
- **WHEN** the update range holds a **BREAKING** entry, the source's `AGENTS.template.md` differs from the stamp's template hash for `AGENTS.md`, no re-render was requested, and `AGENTS.md` matches its recorded output hash
- **THEN** the plan says `AGENTS.md` will be re-rendered and why, and without a refusal it is rewritten, while `content/WRITING_STYLE.md` and `CLAUDE.md` stay unchanged

#### Scenario: No breaking entry
- **WHEN** the update range holds no **BREAKING** entry, the template for `AGENTS.md` changed, no re-render was requested, and `AGENTS.md` matches its recorded output hash
- **THEN** `AGENTS.md` is re-rendered by default all the same, and the other rendered files stay unchanged

#### Scenario: Breaking release, owner declines
- **WHEN** the template for `AGENTS.md` changed and the owner declines the re-render
- **THEN** `AGENTS.md` is not written, the stamp keeps its old template hash, and the next dry run offers the re-render again

#### Scenario: Template unchanged
- **WHEN** the template for `AGENTS.md` equals the stamp's template hash and no re-render was requested
- **THEN** no rendered file is written, even when the update range holds a **BREAKING** entry or the rendering would differ

#### Scenario: Hand-edited file
- **WHEN** `AGENTS.md` differs from its recorded output hash
- **THEN** the file is not written, and the difference to a fresh rendering is shown as a proposal

#### Scenario: Output hash not recorded
- **WHEN** the stamp records `null` as the output hash of `AGENTS.md` and its template changed
- **THEN** the file is not written unless the decisions take its proposal, the summary says it cannot be proven untouched, and a fresh rendering is shown as a proposal

#### Scenario: Proposal taken whole
- **WHEN** the owner copies the fresh rendering over a `null`-hash `AGENTS.md` by hand (the hand copy, which the engine still supports), commits it and plans again
- **THEN** the file is reported as current, `apply` records its output hash in the stamp, and a later change to its template re-renders it by default

#### Scenario: New placeholder without a value
- **WHEN** the new template uses a placeholder that `.kb-onboard.json` has no value for
- **THEN** the owner is asked for the value, it is saved to `.kb-onboard.json`, and the render proceeds

#### Scenario: Render inputs missing
- **WHEN** `.kb-onboard.json` does not exist and no values are passed with `--values`
- **THEN** no rendered file is rendered or written, and the plan names each one with the keys its template needs and the steps to refresh it

### Requirement: Notes are never touched

An upgrade SHALL NOT create, change or delete any file under `content/`. The single
exception is `content/WRITING_STYLE.md`, and only when the owner explicitly requested its
re-render or took its proposal.

#### Scenario: Completed upgrade
- **WHEN** an upgrade completes without a requested re-render or a proposal taken
- **THEN** no file under `content/` was created, changed or deleted

#### Scenario: Proposal of content/WRITING_STYLE.md taken
- **WHEN** the stamp records `null` as the output hash of `content/WRITING_STYLE.md` and the decisions take its proposal
- **THEN** `content/WRITING_STYLE.md` holds the proposal, and no other file under `content/` was created, changed or deleted

### Requirement: Only the reviewed plan is applied

brain-upgrade SHALL check every planned path against the plan before the first write. It
SHALL stop without writing anything if any of them changed after the dry run. In a git
instance it SHALL refuse to apply while a planned path has uncommitted changes.

#### Scenario: File edited after the dry run
- **WHEN** a planned file is edited between the dry run and apply
- **THEN** apply stops before its first write and asks for a new dry run

#### Scenario: Uncommitted work on a planned file
- **WHEN** a git instance has uncommitted changes in a file the plan would write
- **THEN** apply refuses until those changes are committed or stashed

### Requirement: One commit per update, or a backup without git

In a git instance, an upgrade SHALL end in exactly one commit that holds only the
planned paths, the stamp and a newly tracked `.kb-onboard.json`; unrelated uncommitted
work SHALL stay uncommitted. Without git, the upgrade SHALL always create
`.kb-upgrade-backup/<version>-<UTC timestamp>/` before writing, copy there every file it
overwrites or deletes, add a `backup.json` with the versions and the hash before and
after of every path apply writes or deletes, and name that folder in its report.

#### Scenario: Git instance with unrelated work in progress
- **WHEN** an upgrade is applied while an unrelated note has uncommitted edits
- **THEN** one new commit holds the upgrade, and the note's edits remain uncommitted

#### Scenario: Instance without git
- **WHEN** an upgrade is applied in a folder that is not a git repository
- **THEN** every replaced or deleted file has a copy in the backup folder, `backup.json` lists every path apply wrote or deleted, added files included, and the report names that folder

#### Scenario: Adoption without git that replaces nothing
- **WHEN** an adoption without git only adds files and the stamp
- **THEN** the backup folder exists, its `backup.json` lists the added files and the stamp, and the folder the report names is that folder

### Requirement: Up-to-date instances and downgrades

brain-upgrade SHALL report "up to date" and change nothing when all of these hold: the
source version equals the stamp version; no owned file needs action; no executable bit is
missing; no instruction file whose re-render was requested is proven untouched; the stamp
records every instruction file that equals its fresh rendering; the plan holds no unsaved
values from `--values`; if the plan was made with `--rerender`, it holds no proposal the
decisions can take; and, in a git base, `.kb-onboard.json` is absent or tracked. An
up-to-date plan SHALL name each proposal that a plan made with `--rerender` could take,
and `apply` SHALL refuse a `"take"` on an up-to-date plan. A plan pending only for such a
proposal SHALL write nothing when the decisions take none. It SHALL refuse a source
version older than the stamp version.

#### Scenario: Already current
- **WHEN** the stamp and the source both say `0.2.0`, every owned file matches and every listed file has its executable bit
- **THEN** brain-upgrade reports that the instance is up to date and writes nothing

#### Scenario: Older source
- **WHEN** the stamp says `0.2.1` and the source is `0.2.0`
- **THEN** brain-upgrade refuses and changes nothing

#### Scenario: Proposal taken whole on the source's version
- **WHEN** the stamp and the source name the same version, the stamp records `null` as the output hash of `AGENTS.md`, and `AGENTS.md` equals its fresh rendering (after a hand copy, for example)
- **THEN** the plan is not up to date, `apply` writes only the stamp, and the stamp then records the output hash of `AGENTS.md`

#### Scenario: Values saved on the source's version
- **WHEN** a git base on the source's version has an untracked `.kb-onboard.json` that the owner wrote by hand, and `AGENTS.md` has a `null` output hash and differs from its fresh rendering
- **THEN** the plan is not up to date, its summary shows `AGENTS.md` as a proposal the decisions can take, and without a take the commit adds `.kb-onboard.json` and leaves `AGENTS.md` unchanged

#### Scenario: Values passed on the source's version
- **WHEN** a git base on the source's version without `.kb-onboard.json`, with nothing else pending, plans with `--values`
- **THEN** the plan is not up to date, and after `apply` and `commit` the next dry run is up to date

#### Scenario: Refresh requested on the source's version
- **WHEN** a git base on the source's version has a tracked `.kb-onboard.json`, and `AGENTS.md` has a `null` output hash and differs from its fresh rendering
- **THEN** a plan without `--rerender` is up to date, names `AGENTS.md` with the advice to plan again with `--rerender`, and a `"take"` of it is refused
- **AND** a plan with `--rerender` is pending, `apply` writes the proposal the decisions take, and with nothing taken it writes nothing, not even the stamp

### Requirement: The default path needs no flag and counts only its own download

When the owner names no source, the path from `fetch` through `plan`, `apply` and `commit`
SHALL work without `--allow-repository`. `plan` SHALL obtain the release by downloading it
itself over HTTPS from the repository in the stamp, at the version `fetch` reported. Only
such a download SHALL count as verified. A folder, a zip or a local clone SHALL count as
unverified, whoever saved it and whatever lies next to it, and SHALL need the owner's
consent at `fetch` and at `plan`.

#### Scenario: The skill's commands in order
- **WHEN** an instance with a stamp runs the commands of the skill's default path, in order, with no `--allow-repository`
- **THEN** `fetch`, `plan`, `apply` and `commit` all succeed, and the plan's source is a verified download of the version `fetch` reported

#### Scenario: Foreign zip without consent
- **WHEN** `--source` names a zip that claims the stamp's repository, at `fetch` or at `plan`, without `--allow-repository`
- **THEN** it is refused and nothing changes

#### Scenario: Foreign zip with a planted record
- **WHEN** that zip comes with a file next to it that claims a verification and carries the zip's correct hash
- **THEN** it is refused all the same, because nothing next to a source is read

#### Scenario: The saved archive passed back
- **WHEN** the archive `fetch` saved is passed to `plan --source` without `--allow-repository`
- **THEN** it is refused, nothing changes, and the message says how to have the release verified with `--to <version>`

#### Scenario: A named source the owner accepted
- **WHEN** the owner accepts a zip, folder or clone and `--allow-repository` names the repository it claims
- **THEN** `fetch` and `plan` proceed as before

### Requirement: The dry run compares the executable bit

For each file that the source ships as owned and lists as executable in its manifest, the
dry run SHALL compare the executable bit as well as the content. The current bit SHALL be
the mode in `HEAD` when git tracks the file, otherwise the file's mode on Linux and macOS.
A missing bit SHALL be a selected row, separate from the file's action, which the owner MAY
decline. Where there is no bit to read, nothing SHALL be planned.

#### Scenario: New mode with equal content
- **WHEN** a listed file has mode `100644` in `HEAD` and its content equals the source
- **THEN** the plan shows a selected row for the bit

#### Scenario: Base already past the update
- **WHEN** the stamp and the source name the same version, every owned file matches, and a listed file has mode `100644`
- **THEN** the instance is not reported as up to date, and the plan offers the bit

#### Scenario: File edited by the owner
- **WHEN** a listed file has local edits and the template did not change it
- **THEN** its action stays `keep (yours)`, its text stays, and the bit row is selected

#### Scenario: Owner declines the bit
- **WHEN** the owner declines the bit row
- **THEN** the mode stays as it was, and the next dry run offers it again

#### Scenario: Windows without git
- **WHEN** the instance is on Windows and is not a git repository
- **THEN** no row for the bit is planned

### Requirement: Apply and commit carry the executable bit

Writing a listed file SHALL give it the bit unless the owner declined it. `apply` SHALL set
the bit on disk where the filesystem has one, and the commit SHALL record mode `100755`. No
write SHALL drop a bit a file already has, and brain-upgrade SHALL NOT remove one.

#### Scenario: Row applied
- **WHEN** the owner keeps the bit row for a file with mode `100644`
- **THEN** after apply and commit the file has mode `100755` in `HEAD`, and `git status` shows no change for it

#### Scenario: File added by the update
- **WHEN** the plan adds a listed file
- **THEN** the commit records it with mode `100755`, and on Linux and macOS the file on disk is executable

#### Scenario: Update of a file that is already executable
- **WHEN** an update replaces the content of a file with mode `100755`, on Linux or macOS
- **THEN** the file on disk stays executable and `git status` shows no mode change

#### Scenario: Rollback
- **WHEN** apply fails after setting a bit
- **THEN** the rollback puts the earlier bit back

### Requirement: Edits that do not follow a rename are called out

When the plan keeps an edited file because the template removed its path, and the source
ships a file that is the same path with one folder renamed or inserted, the dry run SHALL
list both paths on a separate line that says the edits do not move to the new name. This
line SHALL NOT change what is written.

#### Scenario: Edited skill file under an old name
- **WHEN** `.claude/skills/lint/SKILL.md` was edited in the instance and the source ships `.claude/skills/brain-lint/SKILL.md` instead
- **THEN** the deletion is proposed unselected as before, and a separate line names the old and the new path

### Requirement: An update without git can be undone from its backup

`upgrade.py undo --backup <folder>` SHALL refuse unless the current stamp equals the stamp
`backup.json` recorded after apply. It SHALL restore a listed path only while that path
still has the hash apply left, by putting back its copy or deleting a file apply added,
and SHALL keep and name every listed path changed since. It SHALL do this in one
transaction that puts everything back if a write fails.

#### Scenario: Owner edited an added file
- **WHEN** a file the update added was edited after the update and the owner runs `undo`
- **THEN** that file is kept and named, and every other change of the update is undone

#### Scenario: Older backup first
- **WHEN** two updates ran without git and the owner runs `undo` on the older backup
- **THEN** `undo` refuses and names the newer backup

### Requirement: Undo writes only what apply wrote

`undo` SHALL write only paths `backup.json` lists, SHALL refuse a folder without a valid
`backup.json`, and SHALL refuse any path outside the instance, under `content/` other
than `content/WRITING_STYLE.md`, or reached through a link or junction.

#### Scenario: Re-rendered writing style
- **WHEN** the update re-rendered `content/WRITING_STYLE.md` on request
- **THEN** `undo` puts back the previous file

### Requirement: The engine cleans up the folders of its plan

`commit`, as its last step, SHALL delete the temporary folder that holds the plan and its
payload, after the commit in a git instance and after reporting the backup in one without
git, and SHALL keep the download folder. `apply` SHALL delete nothing, and a failed step
SHALL delete nothing. No step SHALL delete folders by pattern. The template's tests SHALL
leave no `kb-upgrade-*` folder in the system temp directory.

#### Scenario: Parallel upgrade in another base
- **WHEN** one base commits its upgrade while another base's upgrade is waiting for review
- **THEN** the second upgrade's plan and payload folders still exist

#### Scenario: Merge before commit
- **WHEN** apply leaves a file waiting for a merge
- **THEN** the plan's payload still exists when the owner merges, and is deleted only by `commit`

#### Scenario: Offline upgrade after an adoption
- **WHEN** the adoption is committed and the owner, now offline, plans the upgrade with the archive the adoption's `plan` downloaded
- **THEN** that archive still exists

### Requirement: A folder is deleted only after the same checks

Every deletion of a temporary folder, by `commit` or by `upgrade.py cleanup --path
<folder>...`, SHALL require that the folder is a direct child of the system temp
directory, that its name starts with `kb-upgrade-`, and that no link or junction is on
its path, and SHALL refuse and name any other. `plan` and `fetch` SHALL print the folders
they created.

#### Scenario: Path outside the temp directory
- **WHEN** the skill passes a folder inside the base to `cleanup`
- **THEN** `cleanup` refuses, names the folder and deletes nothing

### Requirement: The commit message names a local source without its path

For a source that is a zip, a folder or a git clone, the commit body SHALL name the source
by its last path component and its commit. For a download it SHALL keep the URL.

#### Scenario: Release zip from the Downloads folder
- **WHEN** the owner upgrades with `--source C:\Users\<name>\Downloads\second-brain-template-0.5.0.zip`
- **THEN** the commit body says `Source: zip second-brain-template-0.5.0.zip` and the commit, without the folder

### Requirement: The plan warns when the base still ignores its render inputs

When the commit is going to track `.kb-onboard.json` and git reports the file as ignored,
the plan SHALL warn and name the ignore rule. brain-upgrade SHALL NOT edit `.gitignore`;
the skill SHALL offer to remove that rule after the upgrade commit, in a commit of its
own, on the owner's confirmation.

#### Scenario: Edited .gitignore with the old rule
- **WHEN** the owner's edited `.gitignore` still holds `.kb-onboard.json` and the file is untracked
- **THEN** the plan warns and names the line, the upgrade commit tracks the file, and `.gitignore` is unchanged until the owner agrees to the extra commit

### Requirement: A file the template hands over to the base stays

When a path has a baseline in the stamp and the new source ships it in the seeded class,
the upgrade plan SHALL neither change, delete nor restore the local file, whether it is
pristine, edited or absent. It SHALL leave the path out of the stamp's owned files and
SHALL list it in the dry run as now belonging to the base.

#### Scenario: Pristine schema.yml at the upgrade that makes it seeded
- **WHEN** a base with an unedited `schema.yml` from `0.5.1` upgrades to the release that moves `schema.yml` to the seeded class
- **THEN** the plan proposes no deletion or update of `schema.yml`, the file is unchanged after the commit, and the new stamp no longer lists it among the owned files

#### Scenario: Edited schema.yml
- **WHEN** the owner had added a type to `schema.yml` before that upgrade
- **THEN** the file keeps the owner's type, and no question is asked about it

#### Scenario: Deleted schema.yml
- **WHEN** the owner had deleted `schema.yml` before that upgrade
- **THEN** the plan lists no restore of it, and the file is still absent after the upgrade commit

### Requirement: A clone source runs the engine of the tag it is read from

When the source is a git clone, `fetch` SHALL write the tree it read from the clone (the
requested ref, by default the tag `v<version>`) to a new temporary folder, and SHALL name
`engine` and `root` inside that folder, never in the clone's working tree. It SHALL list
that folder among the temporary folders it created. It SHALL report as `tag` the tag
`v<version>` when that tag in the clone names the commit it read, and `null` otherwise.
The clone SHALL stay an unverified source.

#### Scenario: Clone checked out past the release
- **WHEN** `fetch --source <clone> --to 0.3.0` runs with the owner's consent, the tag `v0.3.0` holds one engine, a later commit changed it and the working tree holds an uncommitted edit of it
- **THEN** `engine` names a file outside the clone whose content is the engine of `v0.3.0`, and its folder is in `temp_folders`

#### Scenario: Tag of a clone
- **WHEN** `fetch` reads a clone at the tag `v0.3.0`
- **THEN** the provenance names `tag` `v0.3.0` and the commit of that tag, `verified` stays `null`, and the source still needs `--allow-repository`

#### Scenario: Clone without a release tag
- **WHEN** `fetch` reads a clone whose `HEAD` is not the tag of its manifest's version
- **THEN** the provenance names no tag and the warnings say it is not a release

### Requirement: A base without render inputs is told what cannot be re-rendered and how to refresh it

When `.kb-onboard.json` does not exist and no values are passed with `--values`, the dry
run SHALL list the keys each instruction file's template needs, with each flag marked as
true or false; in an adoption, the keys of R's templates and of the source's. It SHALL
warn, also on an up-to-date base, that these files cannot be re-rendered, SHALL mark those
whose template changed since the stamp recorded it and say that an unmarked file may be
just as old, and SHALL give the way to refresh them: write the values to a file outside
the base and repeat the dry run with `--values`, without writing `.kb-onboard.json` into
the base first; then take each proposal in the decisions or merge it by hand.

#### Scenario: Upgrade of a base without render inputs
- **WHEN** a stamped base without `.kb-onboard.json` plans an upgrade whose `AGENTS.template.md` changed
- **THEN** the plan lists `KB_NAME` and `KB_OWNER` for `AGENTS.md`, and a warning marks `AGENTS.md` as changed since the stamp recorded it and gives the steps to refresh it

#### Scenario: Keys inside a conditional block
- **WHEN** a template holds a conditional block whose flag and inner placeholder have no value
- **THEN** both the flag and the inner placeholder are listed, and the warning marks the flag as true or false

#### Scenario: Up-to-date base without render inputs
- **WHEN** the base is on the source's version, nothing else is pending and `.kb-onboard.json` is missing
- **THEN** the plan is up to date, and its summary still carries the warning

#### Scenario: Values saved, dry run again
- **WHEN** the owner writes those values to `.kb-onboard.json` by hand, the route the engine still supports, and plans again
- **THEN** each file is rendered and shown as a proposal with its diff, the dry run writes nothing, and a file whose output hash is `null` can be taken

#### Scenario: Values passed, dry run again
- **WHEN** the owner's values are passed with `--values` and the stamp records `null` as the output hash of each file
- **THEN** each file is rendered and shown as a proposal with its diff, which the decisions can take, and the dry run writes nothing

### Requirement: Instruction files that name removed paths or commands are called out

For each instruction file the plan does not write, the dry run SHALL name the file paths
(written in full from the base root) and slash commands the file mentions that the
template once shipped as template-owned files (the history index or the stamp names them)
and that the tree the base is moving to no longer ships, with their new names when the template renamed them.
Paths and commands the template never shipped SHALL NOT be named. This SHALL NOT change
what is written.

#### Scenario: Old command and old script path
- **WHEN** `AGENTS.md` mentions `/demo` and `.claude/skills/demo/scripts/tool.py`, and the source ships them as `/b:demo` and `.claude/skills/brain-demo/scripts/tool.py`
- **THEN** a warning names both, each with its new name

#### Scenario: The base's own skill
- **WHEN** `AGENTS.md` mentions a skill path that the template never shipped
- **THEN** that path is not named

#### Scenario: A starter note the template dropped
- **WHEN** `AGENTS.md` mentions a starter note under `content/` that the new release no longer ships
- **THEN** that note is not named, because the base keeps it

### Requirement: The dry run warns when its engine is not the source's own

`plan` SHALL compare the files of the engine that runs it (its modules, tests aside) with
the same paths in the source, in an upgrade and in an adoption, and SHALL warn, naming
each engine file that differs from the source's or that the source does not ship. Line
endings SHALL NOT count. The warning SHALL NOT change the plan, whether it is up to date,
or the exit code.

#### Scenario: The source's own engine
- **WHEN** `plan` runs the engine whose files equal the ones the source ships
- **THEN** the plan has no warning about its engine

#### Scenario: A changed and a missing engine file
- **WHEN** the source's `planner.py` differs from the running engine's and the source does not ship `sources.py`
- **THEN** a warning names `planner.py` as differing from the source's and `sources.py` as not in the source, and says to run the `upgrade.py` that `fetch` names for this source
- **AND** apart from the engine's own files, the actions, the instruction files, the other warnings and whether the plan is up to date are the ones the source's own engine plans

#### Scenario: A tag moved after fetch
- **WHEN** the engine was taken from the tag `v0.3.0` of a clone, and the tag then moved to a commit whose `upgrade.py` differs
- **THEN** `plan --source <clone> --to 0.3.0` warns that `upgrade.py` differs from the source's

#### Scenario: Line endings only
- **WHEN** the source's engine files equal the running engine's except that they use CRLF
- **THEN** the plan has no warning about its engine

#### Scenario: A source without an engine
- **WHEN** the source ships no file of the engine, and the plan is up to date
- **THEN** the warning says that the source ships no engine, and the summary prints it before the "Up to date" line

#### Scenario: An adoption
- **WHEN** `plan --adopt` runs an engine that is not the source's own
- **THEN** the warning compares the engine with the source, not with the release the base is aligned with, and the adoption plan is the same as without the check

### Requirement: The dry run takes render inputs from a file outside the base

`plan --values <file>` SHALL render the instruction files with the values in a file outside
the base, in an upgrade and in an adoption, SHALL show each value, and SHALL change nothing
in the base; the scenarios name what it refuses. The plan SHALL NOT report "up to date"
while its values are unsaved. `apply` SHALL save them to `.kb-onboard.json` with the guards
of every other write, and `commit` SHALL add the file. The decisions' `"values"` SHALL NOT
change them.

#### Scenario: Values passed with --values
- **WHEN** a stamped git base without `.kb-onboard.json`, on the source's version and with nothing else pending, plans with `--values <file outside the base>`
- **THEN** every file in the base is byte-identical to before the dry run, the plan is not up to date, and its summary shows each value `apply` will save
- **AND** `apply` writes `.kb-onboard.json` with those values, `commit` adds it, and the next dry run is up to date

#### Scenario: Values file inside the base
- **WHEN** the file passed with `--values` is inside the base
- **THEN** `plan` refuses and nothing is changed

#### Scenario: Values file without a JSON object
- **WHEN** the file passed with `--values` is missing, is not valid JSON, holds a JSON value that is not an object, or holds an empty object
- **THEN** `plan` refuses and nothing is changed

#### Scenario: Base that already has .kb-onboard.json
- **WHEN** the base has `.kb-onboard.json` and `--values` is passed
- **THEN** `plan` refuses and nothing is changed

#### Scenario: Tracked .kb-onboard.json deleted from the working tree
- **WHEN** git tracks `.kb-onboard.json`, the file is gone from the working tree, and `--values` is passed
- **THEN** `plan` refuses, says to restore the file, and nothing is changed

#### Scenario: .gitignore line that ignores .kb-onboard.json
- **WHEN** a line of the base's `.gitignore` ignores `.kb-onboard.json` and `apply` will create the file from `--values`
- **THEN** the plan warns and names that line, and the commit tracks the file

#### Scenario: Values saved without git
- **WHEN** `apply` saves the values in a base without git, and the owner runs `undo` with its backup
- **THEN** `backup.json` lists `.kb-onboard.json` as added, and `undo` deletes the file if it still holds what `apply` wrote

#### Scenario: Rejected plan
- **WHEN** the owner rejects a plan made with `--values`
- **THEN** `.kb-onboard.json` does not exist and every file in the base is byte-identical to before the dry run

#### Scenario: Values that do not reproduce an untouched file
- **WHEN** a file the stamp proves untouched, whose template did not change, renders differently with the values passed with `--values`
- **THEN** the plan warns that the values differ from those the file was rendered with

#### Scenario: Values in the decisions with --values
- **WHEN** a plan made with `--values` is applied with decisions whose `"values"` change a key the plan rendered with
- **THEN** `apply` refuses, names the key, says to correct the values file and plan again, and writes nothing

### Requirement: Apply writes a proposal the owner takes

`apply` SHALL write the plan's rendering of an instruction file listed under the
decisions' `"take"` only in an upgrade, when the stamp records `null` as its output hash,
the plan rendered it in full and it differs, no link is on its path, and git tracks it in
a git base. It SHALL write the bytes the diff showed, with the guards of every other
write, and its stamp SHALL record the output hash. Any other `"take"` SHALL stop `apply`
before it writes anything.

#### Scenario: Proposal taken in the decisions
- **WHEN** the stamp records `null` as the output hash of `AGENTS.md`, the plan renders a proposal for it, and the decisions say `"take": ["AGENTS.md"]`
- **THEN** `AGENTS.md` holds that proposal, `apply` lists it among the files it wrote, the stamp records its output hash and template hash, and a later change to its template re-renders it by default

#### Scenario: One cycle for a base without render inputs
- **WHEN** a stamped git base without `.kb-onboard.json` plans with `--values`, the decisions take `AGENTS.md`, and the owner approves
- **THEN** one `apply` saves `.kb-onboard.json` and writes `AGENTS.md`, one commit holds both and the stamp, and the next dry run is up to date

#### Scenario: Hand-edited file under "take"
- **WHEN** `AGENTS.md` differs from the output hash the stamp records and the decisions list it under `"take"`
- **THEN** `apply` refuses, names the file, and writes nothing

#### Scenario: Path outside the plan under "take"
- **WHEN** the decisions list `README.md` under `"take"`
- **THEN** `apply` refuses, names the path, and writes nothing

#### Scenario: File without a full rendering under "take"
- **WHEN** the plan could not render `AGENTS.md` in full because a value is missing, and the decisions list it under `"take"`
- **THEN** `apply` refuses, names the file, and writes nothing

#### Scenario: File changed after the dry run
- **WHEN** a file listed under `"take"` changes between the dry run and `apply`
- **THEN** `apply` stops before its first write and asks for a new dry run

#### Scenario: Uncommitted work in a file under "take"
- **WHEN** a git base has uncommitted changes in a file listed under `"take"`
- **THEN** the dry run warns, and `apply` refuses until they are committed or stashed

#### Scenario: Instruction file behind a link
- **WHEN** `AGENTS.md` is a link at the dry run and the stamp records `null` as its output hash
- **THEN** the plan completes and shows `AGENTS.md` as a proposal that cannot be taken, and listing it under `"take"` stops `apply`
- **AND** a link made at `AGENTS.md` after the dry run stops `apply` too

#### Scenario: File that git does not track
- **WHEN** in a git base `AGENTS.md` is ignored or was never added, and the stamp records `null` as its output hash
- **THEN** the plan shows it as a proposal that cannot be taken until it is committed, and listing it under `"take"` stops `apply`

#### Scenario: Proposal taken without git
- **WHEN** `apply` writes a proposal under `"take"` in a base without git
- **THEN** the backup folder holds the file as it was, and `undo` restores that copy if the file still holds what `apply` wrote

#### Scenario: Take in an adoption
- **WHEN** the decisions of an adoption plan list a file under `"take"`
- **THEN** `apply` refuses, says to take it in the upgrade that follows (planned with `--rerender` when the adoption brings the base to the source's version), and writes nothing

### Requirement: Reading a clone does not use the clone's settings

When `--source` or `--base` is a git clone, brain-upgrade SHALL read its files, tags and
commits, none of them replaced (`git replace`), from a private temporary copy that git makes of
it, and SHALL NOT run a command that the clone's own configuration, attributes or hooks name. It
SHALL delete the copy before the subcommand ends, also when it refuses the source. A clone that
cannot be copied SHALL be refused with the reason, and nothing SHALL change.

#### Scenario: A clone with settings of its own
- **WHEN** `fetch` or `plan` reads a clone whose configuration names commands for reading files
- **THEN** none of these commands runs, with and without the owner's consent

#### Scenario: Nothing is left behind
- **WHEN** `fetch --source <clone>` is refused because the owner has not agreed
- **THEN** no temporary folder of brain-upgrade is left

#### Scenario: A linked working tree
- **WHEN** `--source` is a linked working tree (`git worktree add`) of a clone
- **THEN** it is read like the clone, at the ref asked for or at its own `HEAD`

#### Scenario: A branch the clone only tracks
- **WHEN** `plan --source <clone> --ref origin/main` runs with the owner's consent
- **THEN** the files are those of `origin/main` as the clone last fetched it

#### Scenario: A commit the clone replaces
- **WHEN** the clone names another commit in the place of the release's commit with `git replace`
- **THEN** the files are those of the release's commit

### Requirement: A folder source is read without following links

brain-upgrade SHALL NOT read what a symbolic link or a Windows junction in a source folder
leads to. When such a link stands at a path that the folder's manifest gives a class, or is a
folder that would hold such paths, brain-upgrade SHALL refuse the source and name the link. It
SHALL ignore any other link.

#### Scenario: A link where the template ships a file
- **WHEN** a source folder has a link in place of a file below `.claude/skills/`
- **THEN** `fetch` and `plan` refuse the source, name the link, and nothing changes

#### Scenario: A link the template does not know
- **WHEN** a source folder has a link in a folder the manifest excludes
- **THEN** the source is read without it

### Requirement: A base without a stamp follows the template's repository

When a base has no stamp, `fetch` SHALL compare the repository of a download with the
template's own repository, and SHALL refuse another one unless `--allow-repository` names it.
The message SHALL say that the base has no stamp. `base_repository` in the provenance SHALL
stay `null`.

#### Scenario: Another repository
- **WHEN** `fetch --repo someone/fork` runs on a base without a stamp and without `--allow-repository`
- **THEN** it is refused before anything is unpacked, and the message names `someone/fork` and the template's repository

#### Scenario: The template's own repository
- **WHEN** `fetch` runs on a base without a stamp and without `--repo`
- **THEN** it succeeds, and the provenance has `same_repository` `true`
