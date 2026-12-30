# operation-log Specification

## Purpose
Defines the append-only record of what the agent did to a base: where it lives, who
writes it, what a row may contain, and how it behaves without git and across clones.

## Requirements

### Requirement: Skills that write or move notes append one row per run

`brain-ingest`, `brain-compile`, `brain-enhance`, `brain-curate`, `brain-refactor`,
`brain-import` and `brain-watch`, when run by the owner, SHALL append exactly one row to
`content/_outputs/log.md` after a run that wrote, moved or retired at least one note,
with `oplog.py append`. A skill run by another skill SHALL append no row of its own,
except an ingest after gap research. `brain-review` and `brain-learn` SHALL append one
row per completed run. A run that wrote nothing SHALL append no row.

#### Scenario: Ingest of three sources
- **WHEN** `/b:ingest` creates two notes and updates five from three sources
- **THEN** one row is appended, with the operation `ingest`, the counts and the paths of the seven notes

#### Scenario: Cancelled ingest
- **WHEN** the owner cancels at the plan
- **THEN** no row is appended

#### Scenario: Curate hands a merge to refactor
- **WHEN** `/b:curate` retires two notes and has `brain-refactor` merge two others
- **THEN** one `curate` row is appended and no `refactor` row

#### Scenario: Ingest started by gap research
- **WHEN** the owner chooses research of a gap in `/b:qa`, and the ingest that follows updates one note
- **THEN** one `ingest` row is appended, and no other row for that research

### Requirement: The log file is created on first use and only ever appended to

`oplog.py` SHALL create `content/_outputs/log.md` with its table header when the file is
missing, and SHALL otherwise only append: it SHALL add a final newline when the file
lacks one, then write the row as bytes with an LF ending in one write. It SHALL NOT
rewrite, reorder or truncate existing content.

#### Scenario: Base upgraded from 0.4.1
- **WHEN** a base that has no `content/_outputs/log.md` runs its first `/b:enhance` after the upgrade
- **THEN** the file is created with the header and one row

#### Scenario: Owner added a line without a final newline
- **WHEN** the file ends with a line the owner wrote and no newline
- **THEN** the next row starts on its own line and the owner's line is unchanged

### Requirement: A row holds counts and paths only

A row SHALL hold the UTC time, the operation name, a "What" cell made only of `key=N`
tokens (lowercase keys, integer values), and the paths of the notes or archived sources
the run touched, as code spans, at most ten followed by the number of the rest. `oplog.py`
SHALL refuse any other text and append nothing. `|` in a path SHALL be escaped.

#### Scenario: Large run
- **WHEN** a run touched 14 notes
- **THEN** the row lists 10 paths and "and 4 more"

#### Scenario: Free text passed
- **WHEN** a skill passes `--count summary=great`
- **THEN** `oplog.py` refuses with an error and appends nothing

### Requirement: Private terms never reach the log

`oplog.py` SHALL check every path against the "Always cut" terms of `content/_privacy.md`
and `content/_privacy.local.md`, read through `brain-export/scripts/privacy_sweep.py`,
and SHALL write a matching path segment as `[private]`. When that script cannot be loaded, it
SHALL say so on stderr and SHALL write every path as `[private]` and every slug as `private`,
unless no privacy file has a list item outside an HTML comment.

#### Scenario: Folder named after a client
- **WHEN** `_privacy.local.md` lists `Acme Labs` and a note lives in `CLIENTS/acme-labs/`
- **THEN** the row shows `CLIENTS/[private]/…` for that note

#### Scenario: The privacy script is missing
- **WHEN** `_privacy.local.md` lists a term and `privacy_sweep.py` cannot be loaded
- **THEN** the row has its time, operation and counts, `[private]` for the notes, `slug` prints `private`, and stderr names the script

#### Scenario: Nothing to protect
- **WHEN** `privacy_sweep.py` cannot be loaded, and the privacy files are missing or hold only commented-out examples
- **THEN** the row has the paths as they are, and stderr names the script

#### Scenario: A privacy file that cannot be read
- **WHEN** a privacy file exists and is not valid UTF-8, with or without `privacy_sweep.py`
- **THEN** the command fails and nothing is written

### Requirement: The log merges and stays out of indexes and exports

`.gitattributes` SHALL mark `content/_outputs/log.md` and `content/_outputs/metrics.md`
with `merge=union`. Indexes, lint and `/b:export --public` SHALL keep skipping the file
as they skip the rest of `content/_outputs/`. A reader of the log SHALL sort rows by time.

#### Scenario: Two clones appended rows
- **WHEN** two clones of a base each appended a row and one merges the other
- **THEN** git merges the file without a conflict and both rows are kept

### Requirement: The ingest row counts corrections of the plan

When the owner replied to an ingest plan, the `ingest` row SHALL carry `corrected=N`: the
number of planned notes the reply moved to another folder, gave another type (both at
once count once), added (a note split off, a subject the plan missed) or removed (a note
dropped, a note merged into another planned note). A plan confirmed as it was SHALL give
`corrected=0`.

#### Scenario: Plan confirmed as it was
- **WHEN** the owner replies OK to a plan that creates two notes
- **THEN** the row carries `created=2` and `corrected=0`

#### Scenario: One note moved and retyped, one dropped
- **WHEN** the owner's reply gives one planned note another type and folder, and drops another planned note
- **THEN** the row carries `corrected=2`

#### Scenario: Ingest started by gap research
- **WHEN** the owner confirms as it was the plan of the ingest that gap research starts for one research source
- **THEN** its `ingest` row carries `corrected=0`, like any ingest with a reviewed plan

### Requirement: Only placement counts as a correction

A corrected reading of a source, a new title, a change to the notes the plan adds to or
to its contradictions, a cluster option chosen from those offered, and a skip confirmed
or reversed SHALL NOT count as corrections.

#### Scenario: Only the reading corrected
- **WHEN** the owner's reply corrects what a source claims and changes no note's folder, type or existence
- **THEN** the row carries `corrected=0`

### Requirement: An ingest without a reviewed plan has no correction count

A run without a plan (batch mode) SHALL carry no `corrected` key, and a cancelled plan
SHALL append no row.

#### Scenario: Batch run
- **WHEN** `/b:ingest --batch` writes notes
- **THEN** its row carries no `corrected` key
