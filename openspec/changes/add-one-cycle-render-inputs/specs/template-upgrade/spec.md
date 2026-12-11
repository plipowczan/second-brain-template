## ADDED Requirements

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

## MODIFIED Requirements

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
