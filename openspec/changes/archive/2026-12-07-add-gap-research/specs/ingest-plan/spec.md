## MODIFIED Requirements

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
