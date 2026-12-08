## ADDED Requirements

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

When `.kb-onboard.json` does not exist, the dry run SHALL list the values each instruction
file's template needs, flags included and marked. It SHALL warn, also on an up-to-date
base, that these files cannot be re-rendered, SHALL mark those whose template changed
since the stamp recorded it and say that an unmarked file may be just as old, and SHALL
give the way to refresh them: save the values, run the dry run again, take each proposal
whole or merge it by hand.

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

## MODIFIED Requirements

### Requirement: Rendered files are re-rendered on request, or when the template of AGENTS.md changed, and only if untouched

brain-upgrade SHALL re-render `CLAUDE.md`, `AGENTS.md` and `content/WRITING_STYLE.md` when
the owner asks for it. It SHALL also re-render `AGENTS.md`, and no other file, unless the
owner declines, when the source's template for it differs from the template hash the stamp
records for it, whether or not the update range holds a **BREAKING** entry. It SHALL
render from the source's templates and `.kb-onboard.json`, and SHALL write the result only
if the local file matches the stamp's output hash, which a `null` hash never does.
Otherwise it SHALL show a proposal and leave the file unchanged, and the summary SHALL say
whether the file was edited or cannot be proven untouched because its output hash is
`null`.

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
- **THEN** the file is not written, the summary says it cannot be proven untouched, and a fresh rendering is shown as a proposal

#### Scenario: Proposal taken whole
- **WHEN** the owner replaces a `null`-hash `AGENTS.md` with the fresh rendering, commits it and plans again
- **THEN** the file is reported as current, `apply` records its output hash in the stamp, and a later change to its template re-renders it by default

#### Scenario: New placeholder without a value
- **WHEN** the new template uses a placeholder that `.kb-onboard.json` has no value for
- **THEN** the owner is asked for the value, it is saved to `.kb-onboard.json`, and the render proceeds

#### Scenario: Render inputs missing
- **WHEN** `.kb-onboard.json` does not exist
- **THEN** no rendered file is rendered or written, and the plan names each one with the keys its template needs and the steps to refresh it

### Requirement: Up-to-date instances and downgrades

brain-upgrade SHALL report "up to date" and change nothing when the source version equals
the stamp version, no owned file needs action, no executable bit is missing, the stamp
records every instruction file that equals its fresh rendering, and, in a git base,
`.kb-onboard.json` is absent or tracked. It SHALL refuse a source version older than the
stamp version.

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
