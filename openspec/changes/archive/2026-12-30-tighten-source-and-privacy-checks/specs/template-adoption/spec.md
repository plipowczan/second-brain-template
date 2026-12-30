## ADDED Requirements

### Requirement: A base release is recognised by its files

A tree passed with `--base` SHALL be accepted only when its template files are exactly those
that the source's history index lists for R or, when R is the source's version, those of the
source. Its version number, its tags and its commit SHALL NOT count as proof. Adoption SHALL
run a renderer only from the template files so compared.

#### Scenario: A clone of the template as the base
- **WHEN** `--base` is a clone whose tag `v<R>` holds R's files
- **THEN** it is accepted, and the plan is the one that R's archive gives

#### Scenario: A tag on other files
- **WHEN** `--base` is a clone or an archive that carries R's version, or a tag `v<R>`, and one of its template files is changed, missing or added
- **THEN** it is refused, none of its code runs, and nothing changes

#### Scenario: A renderer outside the template files
- **WHEN** the tree of `--base` has a `render.py` at a path its template files do not include
- **THEN** that file is not run

## MODIFIED Requirements

### Requirement: The nearest release's content is obtained like any source

Adoption SHALL take R's files from one of these:

- the source itself, when the source is R's release (its tag or its archive), not just a
  tree that carries R's version number;
- the tag `v<R>` of a git-clone source;
- a download of R's release archive from the repository;
- an archive, a directory or a clone the owner passes with `--base`.

Without network and without `--base`, adoption SHALL stop before any change and name the
release it needs.

#### Scenario: Git clone source holds the older release
- **WHEN** the source is a git clone of the template checked out at a commit other than the tag `v<R>`
- **THEN** R's files are read from the clone's tag `v<R>`, without network access

#### Scenario: Offline without the older release
- **WHEN** R is older than the source version, there is no network, the source is a release `.zip`, and no `--base` is given
- **THEN** nothing changes and the owner is told which release archive to pass with `--base`
