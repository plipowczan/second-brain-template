# template-manifest Specification

## Purpose
Defines which files of the template reach an instance and how each class of file behaves
when an instance is created and when it is updated.

## Requirements

### Requirement: The manifest declares four file classes

The template SHALL contain a root file `.kb-manifest.json`, readable with the Python
standard library alone. It SHALL declare:

- the manifest format number, the template version and the source repository;
- glob patterns for the **owned**, **seeded** and **author** classes;
- for the **rendered** class, a map from each output path to its `*.template.md` source;
- an `exclude` list of files that never ship.

A file in a template tree SHALL be classified by the first class that matches it, in the
order author, rendered, owned, seeded. A file that matches `exclude`, or no class at all,
SHALL never be shipped.

#### Scenario: Manifest is read without third-party packages
- **WHEN** a script that imports only the Python standard library reads `.kb-manifest.json`
- **THEN** it obtains the format, the version, the repository, the four classes and the exclude list

#### Scenario: Stray file in a source directory is not shipped
- **WHEN** an update source directory contains `graft/cache.bin`, `.claude/settings.local.json` or a `__pycache__/` folder
- **THEN** none of them is copied to the instance, and the dry run lists any file that matches no class as ignored

### Requirement: Every tracked template file has a class

The template's manifest check SHALL fail when a file tracked in the template repository
matches no class, and it SHALL name that file.

#### Scenario: New file without a class
- **WHEN** a contributor adds a tracked file at the repository root that no pattern matches and runs the manifest check
- **THEN** the check exits non-zero and names the file

### Requirement: Ownership inside an instance is decided by concrete paths

Inside an instance, brain-upgrade SHALL treat a file as template-owned only if its path
is one of these:

- a file the source version ships in the owned class;
- a path recorded in the instance stamp;
- a path in the template's history index.

Class patterns SHALL NOT claim instance files.

#### Scenario: The instance's own skill is left alone
- **WHEN** an instance has `.claude/skills/my-skill/SKILL.md`, a path that no template version ever shipped
- **THEN** brain-upgrade neither changes nor deletes it, and does not list it as a template file

### Requirement: Seeded files belong to the instance

The seeded class SHALL contain `content/**`, `README.md` and `schema.yml`. The upgrade
plan SHALL NOT create, change or delete seeded files. When the new version changes or
adds seeded files, the dry run SHALL list them as information only. The one write
outside the plan is the declaration in `schema.yml` that brain-upgrade offers a base
without one, written only on the owner's yes and in a commit of its own.

#### Scenario: Starter template changed upstream
- **WHEN** the new version changes `content/templates/book.md`
- **THEN** the instance's copy stays as it is, and the dry run lists the change as information

#### Scenario: Template README changed upstream
- **WHEN** the new version changes `README.md`
- **THEN** the instance's `README.md` stays as it is, no question is asked, and the dry run lists the change as information

#### Scenario: New starter file upstream
- **WHEN** the new version adds a file under `content/`
- **THEN** brain-upgrade does not create it in the instance, and the dry run lists it as information

#### Scenario: Default declaration changed upstream
- **WHEN** the new version adds a type to the template's `schema.yml`
- **THEN** the instance's `schema.yml` stays as it is, and the dry run lists the change as information

### Requirement: Author files never reach an instance

The author class SHALL contain at least `openspec/**`, `CONTRIBUTING.md`, `CLAUDE.local.md`
and `dev/**`. Author files SHALL be excluded from every source archive of the template,
SHALL never be copied by brain-upgrade, and SHALL be deleted by onboarding.

#### Scenario: Download ZIP and release archives
- **WHEN** a ZIP or release archive of the template is produced with `git archive` (as GitHub does)
- **THEN** it contains no author-class file

#### Scenario: Upgrade from a full local clone
- **WHEN** the update source is a local clone that contains `openspec/` and `CONTRIBUTING.md`
- **THEN** neither is copied to the instance

#### Scenario: Onboarding a fresh clone
- **WHEN** `/b:onboard` completes in a fresh clone of the template
- **THEN** every author-class file that came with the clone has been deleted

#### Scenario: Pristine leftover in an older instance
- **WHEN** an instance contains `CONTRIBUTING.md` whose content matches a version the template shipped
- **THEN** the dry run proposes deleting it, and an author-class file whose content matches no shipped version is left alone

### Requirement: Onboarding refuses to run in the template source

`/b:onboard` SHALL stop before changing any file when `CLAUDE.local.md` exists in the
repository root, and SHALL explain that the checkout looks like the template source.

#### Scenario: Onboard started in the author's checkout
- **WHEN** `/b:onboard` starts in a checkout that has `CLAUDE.local.md`
- **THEN** no file is rendered, deleted or created, and the user is told to try onboarding in a scratch clone

### Requirement: The manifest lists the files shipped as executable

`.kb-manifest.json` MAY contain an `executable` list of paths. It SHALL be the only source
of the executable bit for brain-upgrade, for every kind of update source. A path that
belongs to the base (under `content/`, `README.md`, the stamp, `.kb-onboard.json`) SHALL
stop the source.

#### Scenario: Same answer on every source
- **WHEN** the same release is read from the GitHub archive, a zip rebuilt without mode information, a folder on Windows and a clone
- **THEN** brain-upgrade treats the same files as executable

#### Scenario: A note listed as executable
- **WHEN** a source's manifest lists a path under `content/`
- **THEN** brain-upgrade stops, says why, and changes nothing

#### Scenario: Engine that does not know the list
- **WHEN** an engine from before this requirement reads a manifest with `executable`
- **THEN** it ignores the key and works as before

### Requirement: The manifest check covers the executable list

The template's manifest check SHALL fail when a file with mode `100755` in the git index is
not in the `executable` list, and when a listed file is not tracked with that mode. It SHALL
name the file.

#### Scenario: New executable file not listed
- **WHEN** a contributor tracks a file with mode `100755` that the list does not name, and runs the manifest check
- **THEN** the check exits non-zero and names the file

#### Scenario: Listed file without the mode
- **WHEN** the list names a file tracked with mode `100644`, and the manifest check runs
- **THEN** the check exits non-zero and names the file

### Requirement: Codex files are template-owned

The owned class SHALL cover `.agents/skills/**` and `.codex/hooks.json`, and no other path
under `.agents/` or `.codex/`. The generated skill stubs and `.codex/hooks.json` SHALL
reach a new base with the clone and an existing base through `brain-upgrade`, like any
owned file.

#### Scenario: Existing base upgrades to the release that adds them
- **WHEN** a base on an earlier release runs `/b:upgrade` to the release that adds `.agents/skills/` and `.codex/hooks.json`
- **THEN** the plan adds them as new template files, and nothing under `content/` changes

#### Scenario: Another Codex file is committed in the template
- **WHEN** a contributor commits `.codex/config.toml` or `.codex/agents/web-search-agent.toml` to the template
- **THEN** `dev/check_manifest.py` fails and names the file, because it matches no class

### Requirement: Folders the manifest never ships are ignored by the template's .gitignore

For every `exclude` pattern that names one top-level folder and everything in it
(`<folder>/**`), the template's root `.gitignore` SHALL hold a rule that ignores the
folder. `.kb-upgrade-backup/` is exempt: brain-upgrade creates it only in a base without
git. The release check SHALL fail and name the folder otherwise, and SHALL NOT count a
rule from `.git/info/exclude` or a global ignore file.

#### Scenario: Excluded folder missing from .gitignore
- **WHEN** the manifest excludes `graft/**` and the template's `.gitignore` has no rule for it
- **THEN** the release check fails and names `graft/`

#### Scenario: Rule only in the checkout's own exclude file
- **WHEN** `.git/info/exclude` ignores `graft/` but the template's `.gitignore` does not
- **THEN** the release check still fails

### Requirement: graft's folder is ignored with graft's own lines

The template's `.gitignore` SHALL end with the lines graft appends when it finds no rule
for its folder: a blank line, graft's comment and `/graft/`.

#### Scenario: Base whose .gitignore got graft's lines
- **WHEN** a base on `0.4.0` or newer, whose `.gitignore` is otherwise unedited and which graft extended with its lines, plans the upgrade to the release with this rule
- **THEN** `.gitignore` counts as already current and no question is asked about it
