# ingest-plan Specification

## Purpose
Makes `brain-ingest` show what it understood from each source, and what it is about to
write, before it writes anything, so that a misreading is caught at its cheapest point.

## Requirements

### Requirement: Ingest presents a plan before it writes

Before it creates or changes any note or index, and before it moves any file out of
`content/_raw/inbox/`, brain-ingest SHALL present a plan with one entry per source:

- what the source claims, in one sentence;
- the notes it will create;
- the existing notes it will add to;
- each claim in the base that the source contradicts, with the note that makes it, or an
  explicit statement that it found none.

It SHALL then wait for the user's reply and write according to the plan as the user
confirmed or corrected it. YouTube transcripts that Phase 0 archives into
`content/_raw/processed/` before the plan are the only files it MAY write before the
reply, because the plan needs them.

#### Scenario: One file, no clusters
- **WHEN** the inbox holds one file that forms no cluster and the user runs `/b:ingest`
- **THEN** brain-ingest shows a plan entry for that file and stops, and no note, index or inbox file has changed until the user replies

#### Scenario: The user corrects the reading
- **WHEN** the user replies to the plan that the source argues something else, or that a listed note must not be touched
- **THEN** brain-ingest writes according to the corrected plan and leaves the excluded note unchanged

#### Scenario: The user cancels
- **WHEN** the user replies to the plan with a cancellation
- **THEN** no note or index is written, every inbox file stays in the inbox, and brain-ingest reports that nothing was ingested

### Requirement: Ingest asks at most once per run

brain-ingest SHALL put the plan and the cluster question in one message for the whole
run. After the user's reply it SHALL NOT ask further questions, except to report a
failure that stops the run.

#### Scenario: Clusters and plan together
- **WHEN** a run has five sources, three of which form a cluster
- **THEN** brain-ingest sends one message that holds the cluster options and the plan entries for all five sources, and asks nothing more after the reply

### Requirement: Batch mode is explicit and says what it costs

brain-ingest SHALL skip the plan question only in batch mode. Batch mode starts when the
user passes `--batch` or explicitly asks to ingest without review. It SHALL NOT start on
its own, whatever the number of sources. In batch mode brain-ingest SHALL:

- say, before it processes the first source, that batch notes come out thinner because
  nobody corrects the reading;
- still build the plan and use it to write;
- resolve each cluster as separate notes (the default option);
- end with a table that gives, for each source, its main note and the number of other
  notes it changed.

#### Scenario: Batch run
- **WHEN** the user runs `/b:ingest --batch` with twenty files in the inbox
- **THEN** brain-ingest first states that batch notes are thinner, asks no question, and ends with one table row per source

#### Scenario: Many files without batch
- **WHEN** the user runs `/b:ingest` without `--batch` with twenty files in the inbox
- **THEN** brain-ingest still presents the plan and waits for the reply

### Requirement: The batch flag is a valid argument

brain-ingest SHALL accept `--batch`, `--backlog` with an optional whole number of 1 or
more right after it, YouTube URLs, and paths of existing files under
`content/_raw/inbox/` written from the repository root. Any other argument, including a
number that does not follow `--backlog`, a bare file name and a path outside the inbox,
SHALL abort the call before any work begins, and brain-ingest SHALL name that argument.

#### Scenario: Flag with a URL
- **WHEN** the user runs `/b:ingest --batch https://youtu.be/abc123`
- **THEN** brain-ingest fetches the video and processes it in batch mode

#### Scenario: Backlog with a number
- **WHEN** the user runs `/b:ingest --backlog 5`
- **THEN** brain-ingest accepts both arguments and takes a batch of 5 sources

#### Scenario: A number without the backlog flag
- **WHEN** the user runs `/b:ingest --batch 5`
- **THEN** brain-ingest aborts before any fetch or write and names `5` as the argument it does not accept

#### Scenario: Unknown argument
- **WHEN** the user runs `/b:ingest notes.md`
- **THEN** brain-ingest aborts before any fetch or write and names the argument it does not accept

#### Scenario: Inbox file path
- **WHEN** the user runs `/b:ingest content/_raw/inbox/research-tea.md` and that file exists
- **THEN** brain-ingest accepts the argument

#### Scenario: Path outside the inbox
- **WHEN** the user runs `/b:ingest content/_raw/processed/2026-12-01_talk.md`
- **THEN** brain-ingest aborts before any fetch or write and names that path

### Requirement: The plan says where each new note goes

For every note it will create, the plan SHALL name the folder it will be written to and
its type, both taken from the declaration in `schema.yml`. The owner SHALL be able to
correct the folder or the type in the one reply the plan asks for, and brain-ingest SHALL
write the note where the reply puts it. Notes the plan only adds to SHALL keep their
place. When the base has no format-2 declaration, the plan SHALL say so and that the
folder is the agent's choice.

#### Scenario: Plan entry with a new tool note
- **WHEN** a source leads to a new `tool` note in the `AI` topic, and `tool.md` maps to `TOOLS`
- **THEN** the plan's `Create` line shows the note with `AI/TOOLS/` and `tool`

#### Scenario: Base without a declaration
- **WHEN** `schema.yml` has no `format: 2`
- **THEN** the plan says that the base declares no folders for its types and that the folders it shows are the agent's choice

#### Scenario: The owner moves a note in the reply
- **WHEN** the owner replies that the new note belongs in `DEV/TOOLS/`
- **THEN** brain-ingest writes it to `content/DEV/TOOLS/` and nowhere else
