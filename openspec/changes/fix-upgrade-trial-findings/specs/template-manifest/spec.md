## ADDED Requirements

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
