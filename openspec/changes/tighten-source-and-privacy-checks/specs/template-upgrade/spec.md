## ADDED Requirements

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
