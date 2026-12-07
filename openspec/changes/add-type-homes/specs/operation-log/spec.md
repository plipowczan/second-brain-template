## ADDED Requirements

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
