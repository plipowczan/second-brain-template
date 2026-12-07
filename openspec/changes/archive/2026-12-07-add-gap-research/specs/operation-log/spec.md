## MODIFIED Requirements

### Requirement: Skills that write or move notes append one row per run

`brain-ingest`, `brain-compile`, `brain-enhance`, `brain-curate`, `brain-refactor`,
`brain-import` and `brain-watch`, when run by the owner, SHALL append exactly one row to
`content/_outputs/log.md` after a run that wrote, moved or retired at least one note, by
running `brain-reindex/scripts/oplog.py append`. A skill run by another skill SHALL
append no row of its own, except an ingest after gap research. `brain-review` and
`brain-learn` SHALL append one row per completed run. A run that wrote nothing SHALL
append no row.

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
