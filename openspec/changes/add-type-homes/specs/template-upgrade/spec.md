## ADDED Requirements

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
