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

### Requirement: A base without render inputs is told what lags behind and how to refresh it

When `.kb-onboard.json` does not exist, the dry run SHALL list, for each instruction file
whose template the source ships, the values that template needs, conditional flags
included. It SHALL warn, also when it reports the base as up to date, that these files
cannot be re-rendered, SHALL name those whose template changed since the stamp recorded
it, and SHALL say how to refresh them: save the values to `.kb-onboard.json`, run the
dry run again, and take each proposal whole or merge it by hand.

#### Scenario: Upgrade of a base without render inputs
- **WHEN** a stamped base without `.kb-onboard.json` plans an upgrade whose `AGENTS.template.md` changed
- **THEN** the plan lists `KB_NAME` and `KB_OWNER` for `AGENTS.md`, and a warning names `AGENTS.md` as lagging behind and gives the steps to refresh it

#### Scenario: Keys inside a conditional block
- **WHEN** a template holds a conditional block whose flag and inner placeholder have no value
- **THEN** both the flag and the inner placeholder are listed

#### Scenario: Up-to-date base without render inputs
- **WHEN** the base is on the source's version, nothing else is pending and `.kb-onboard.json` is missing
- **THEN** the plan is up to date, and its summary still carries the warning

#### Scenario: Values saved, dry run again
- **WHEN** the owner saves those values to `.kb-onboard.json` and plans again
- **THEN** each file is rendered and shown as a proposal with a diff, and none is written

### Requirement: Instruction files that name removed paths or commands are called out

For each instruction file the plan does not write, the dry run SHALL name the paths and
slash commands the file mentions that the template once shipped (the history index or
the stamp names them) and that the tree the base is moving to no longer ships, with
their new names when the template renamed them. Paths and commands the template never
shipped SHALL NOT be named. This SHALL NOT change what is written.

#### Scenario: Old command and old script path
- **WHEN** `AGENTS.md` mentions `/demo` and `.claude/skills/demo/scripts/tool.py`, and the source ships them as `/b:demo` and `.claude/skills/brain-demo/scripts/tool.py`
- **THEN** a warning names both, each with its new name

#### Scenario: The base's own skill
- **WHEN** `AGENTS.md` mentions a skill path that the template never shipped
- **THEN** that path is not named

## MODIFIED Requirements

### Requirement: Up-to-date instances and downgrades

brain-upgrade SHALL report "up to date" and change nothing when the source version equals
the stamp version, no owned file needs action, no executable bit is missing, and the
stamp records every instruction file that equals its fresh rendering. It SHALL refuse a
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
