## ADDED Requirements

### Requirement: The dry run takes render inputs from a file outside the base

`plan --values <file>` SHALL render the instruction files with the values in that file,
in an upgrade and in an adoption, and SHALL change nothing in the base. It SHALL refuse a
file inside the base, a file that is not a JSON object, and a base that has
`.kb-onboard.json`. The plan SHALL NOT be up to date while its values wait to be saved.
`apply` SHALL save them to `.kb-onboard.json` with the guards of every other write, and
`commit` SHALL add the file.

#### Scenario: Values passed with --values
- **WHEN** a stamped git base without `.kb-onboard.json` plans with `--values <file outside the base>`
- **THEN** every file in the base is byte-identical before and after the dry run, the plan is not up to date, and its summary names the keys it will save
- **AND** `apply` writes `.kb-onboard.json` with those values and `commit` adds it to the upgrade commit

#### Scenario: Values file inside the base
- **WHEN** the file passed with `--values` is inside the base
- **THEN** `plan` refuses and nothing is changed

#### Scenario: Base that has render inputs
- **WHEN** the base has `.kb-onboard.json` and `--values` is passed
- **THEN** `plan` refuses and nothing is changed

#### Scenario: Rule that ignores the render inputs
- **WHEN** a line of the base's `.gitignore` ignores `.kb-onboard.json` and the plan will create the file from `--values`
- **THEN** the plan warns and names that line, and the commit tracks the file

#### Scenario: Values saved without git
- **WHEN** `apply` saves the values in a base without git, and the owner runs `undo` with its backup
- **THEN** `backup.json` lists `.kb-onboard.json` as added, and `undo` deletes it

#### Scenario: Rejected plan
- **WHEN** the owner rejects a plan made with `--values`
- **THEN** `.kb-onboard.json` does not exist and every file in the base is byte-identical

### Requirement: Apply writes a proposal the owner takes

`apply` SHALL write the plan's rendering of an instruction file whose path the decisions
list under `"take"`, only in an upgrade, and only when the stamp records `null` as its
output hash, the plan rendered it in full, and no link is on its path. It SHALL write the
bytes the plan's diff showed, with the guards of every other write, and the stamp it
writes SHALL record the file's output hash. Any other path under `"take"` SHALL stop
`apply` before it writes anything.

#### Scenario: Proposal taken in the decisions
- **WHEN** the stamp records `null` as the output hash of `AGENTS.md`, the plan renders a proposal for it, and the decisions say `"take": ["AGENTS.md"]`
- **THEN** `AGENTS.md` holds that proposal, the stamp records its output hash and template hash, and a later change to its template re-renders it by default

#### Scenario: Hand-edited file under "take"
- **WHEN** `AGENTS.md` differs from the output hash the stamp records and the decisions list it under `"take"`
- **THEN** `apply` refuses, names the file, and writes nothing

#### Scenario: File changed after the dry run
- **WHEN** a file listed under `"take"` changes between the dry run and `apply`
- **THEN** `apply` stops before its first write and asks for a new dry run

#### Scenario: Uncommitted work in a file under "take"
- **WHEN** a git base has uncommitted changes in a file listed under `"take"`
- **THEN** `apply` refuses until they are committed or stashed

#### Scenario: Instruction file behind a link
- **WHEN** `AGENTS.md` is a link and the stamp records `null` as its output hash
- **THEN** the plan shows it as a proposal that cannot be taken, and a `"take"` of it stops `apply`

#### Scenario: Proposal taken without git
- **WHEN** `apply` writes a proposal under `"take"` in a base without git
- **THEN** the backup folder holds the file as it was, and `undo` puts it back while it holds what `apply` wrote

#### Scenario: Take in an adoption
- **WHEN** the decisions of an adoption plan list a file under `"take"`
- **THEN** `apply` refuses, says to take it in the upgrade that follows, and writes nothing

## MODIFIED Requirements

### Requirement: Rendered files are re-rendered on request, or when the template of AGENTS.md changed, and only if untouched

brain-upgrade SHALL re-render `CLAUDE.md`, `AGENTS.md` and `content/WRITING_STYLE.md` when
the owner asks for it. It SHALL also re-render `AGENTS.md`, and no other file, unless the
owner declines, when the source's template for it differs from the template hash the stamp
records for it, whether or not the update range holds a **BREAKING** entry. It SHALL
render from the source's templates and the render inputs, and SHALL write the result only
if the local file matches the stamp's output hash, which a `null` hash never does, or when
the owner takes the proposal of a file whose output hash is `null`. Otherwise it SHALL
show a proposal and leave the file unchanged, and the summary SHALL say whether the file
was edited or cannot be proven untouched because its output hash is `null`.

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
- **THEN** the file is not written unless the owner takes its proposal, the summary says it cannot be proven untouched, and a fresh rendering is shown as a proposal

#### Scenario: Proposal taken whole
- **WHEN** the owner replaces a `null`-hash `AGENTS.md` with the fresh rendering, commits it and plans again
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

### Requirement: Up-to-date instances and downgrades

brain-upgrade SHALL report "up to date" and change nothing when the source version equals
the stamp version, no owned file needs action, no executable bit is missing, the stamp
records every instruction file that equals its fresh rendering, no values passed with
`--values` wait to be saved, a plan made with `--rerender` holds no proposal the decisions
can take, and, in a git base, `.kb-onboard.json` is absent or tracked. It SHALL refuse a
source version older than the stamp version.

#### Scenario: Already current
- **WHEN** the stamp and the source both say `0.2.0`, every owned file matches and every listed file has its executable bit
- **THEN** brain-upgrade reports that the instance is up to date and writes nothing

#### Scenario: Older source
- **WHEN** the stamp says `0.2.1` and the source is `0.2.0`
- **THEN** brain-upgrade refuses and changes nothing

#### Scenario: Proposal taken whole on the source's version
- **WHEN** the stamp and the source name the same version, the stamp records `null` as the output hash of `AGENTS.md`, and `AGENTS.md` equals its fresh rendering
- **THEN** the plan is not up to date, `apply` writes only the stamp, and the stamp then records the output hash of `AGENTS.md`

#### Scenario: Values saved on the source's version
- **WHEN** a git base on the source's version has an untracked `.kb-onboard.json` the agent just saved, and `AGENTS.md` has a `null` output hash and differs from its fresh rendering
- **THEN** the plan is not up to date, its summary shows `AGENTS.md` as a proposal, and the commit adds `.kb-onboard.json` without writing `AGENTS.md`

#### Scenario: Refresh requested on the source's version
- **WHEN** a git base on the source's version has a tracked `.kb-onboard.json`, and `AGENTS.md` has a `null` output hash and differs from its fresh rendering
- **THEN** a plan without `--rerender` is up to date, and a plan with `--rerender` is not, so that `apply` can write the proposal the decisions take

### Requirement: A base without render inputs is told what cannot be re-rendered and how to refresh it

When `.kb-onboard.json` does not exist and no values are passed with `--values`, the dry
run SHALL list the values each instruction file's template needs, flags included and
marked. It SHALL warn, also on an up-to-date base, that these files cannot be re-rendered,
SHALL mark those whose template changed since the stamp recorded it and say that an
unmarked file may be just as old, and SHALL give the way to refresh them: write the values
to a file outside the base, run the dry run again with `--values`, and take each proposal
in the decisions or merge it by hand.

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
- **WHEN** the owner saves those values to `.kb-onboard.json` and plans again
- **THEN** each file is rendered and shown as a proposal with a diff, and none is written

#### Scenario: Values passed, dry run again
- **WHEN** the owner's values are passed with `--values` and the stamp records `null` as the output hash of each file
- **THEN** each file is rendered and shown as a proposal with a diff that the decisions can take, and none is written by the dry run
