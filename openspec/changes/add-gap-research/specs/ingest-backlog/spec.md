## MODIFIED Requirements

### Requirement: Batch mode keeps its meaning

`--batch` alone SHALL take the whole inbox, as before, except a source whose frontmatter
has `origin: agent-research`: batch mode SHALL leave it in the inbox and SHALL name it in
the report with the command that ingests it with the plan. `--backlog` together with
`--batch` SHALL take N sources per run without the plan question. Which arguments
`/b:ingest` accepts is defined once, in the `ingest-plan` capability.

#### Scenario: Script with --batch
- **WHEN** a script runs `/b:ingest --batch` on an inbox of 37 sources
- **THEN** all 37 are ingested in that run

#### Scenario: Research source in a batch run
- **WHEN** a script runs `/b:ingest --batch` on an inbox of 37 sources, one of which has `origin: agent-research`
- **THEN** 36 are ingested, the research source is still in the inbox, and the report names it

## ADDED Requirements

### Requirement: Named inbox files limit the run

When `/b:ingest` is given paths of inbox files, the run SHALL take only those sources and
the attachments they reference, and SHALL leave every other inbox file where it is. The
rules for N and for an inbox of more than 10 sources SHALL apply to the named files as if
they were the whole inbox.

#### Scenario: Two named files in a full inbox
- **WHEN** the inbox holds 30 sources and the user runs `/b:ingest` with the paths of two of them
- **THEN** the plan covers those two, and after writing the other 28 are still in the inbox
