# export-bundle Specification

## Purpose

Defines which notes `/b:export` (`bundle.py pack`) puts into a bundle: only notes that lie
in the base itself. Links and paths that leave `content/` stay out, and the receipt names
the links. What a public bundle cuts from a note is not described here.

## Requirements

### Requirement: A bundle holds only notes that lie in the base

`bundle.py pack` SHALL leave out a note that is a symbolic link or a Windows junction, or that
lies below a folder that is one, and SHALL list it in its output under `skipped_links`. It
SHALL refuse a path that is absolute, holds a `.` or `..` part or a drive letter, and SHALL
then write no bundle. When nothing is left to pack it SHALL write no bundle.

#### Scenario: A linked note
- **WHEN** the selection has one ordinary note, one note that is a symbolic link, and one note below a junction
- **THEN** the bundle holds the ordinary note only, and `skipped_links` names the other two

#### Scenario: A path out of the base
- **WHEN** the selection has the path `../outside.md`
- **THEN** the script exits with an error that names the path, and there is no bundle
