# session-digest Specification

## Purpose
Summarises the Claude Code session traces of a base kept on the owner's computer, for a
period, into operations, tokens, time and the notes read, without writing anything,
sending anything or printing any content of the sessions.

## Requirements

### Requirement: The digest reads the traces of this base only

`brain-review/scripts/session_digest.py` SHALL read the trace files, subagent files
included, of the folders under the Claude Code `projects` folder whose records'
working directory is the base root, a path inside it, a worktree that git lists for the
base's repository, or a path the owner passes with `--path`. The `projects` folder is
taken from `CLAUDE_CONFIG_DIR` when set, else the home `.claude` folder, and
`--projects-dir` overrides it.

#### Scenario: Worktree of the base
- **WHEN** the owner worked in a git worktree of the base and runs the digest from the base root
- **THEN** the sessions of the worktree are counted with those of the root

#### Scenario: Folder of another project
- **WHEN** another project's folder name differs from the base's only by a character the folder naming turns into `-`
- **THEN** its sessions are not counted, because their working directory is not the base

#### Scenario: Base without git
- **WHEN** the base is not a git repository
- **THEN** the digest reads the folders of the base root and of `--path` and still reports

### Requirement: The digest names possible earlier locations without reading them

The digest SHALL name every trace folder whose working directory ends in the base root's
folder name but matches none of the base's paths, as a possible earlier location of the
base, and SHALL NOT count its sessions unless the owner passes that path with `--path`.

#### Scenario: Base moved to another folder
- **WHEN** the base was moved from one parent folder to another and traces remain under the old path
- **THEN** the digest names the old path, does not count it, and counts it when run again with `--path <old path>`

### Requirement: The digest reports a period as operations, tokens, time and reading

For a period (`--since` and `--until` UTC dates, or `--days N`), the digest SHALL
report the sessions, interactive and headless. Per operation (the slash command that
opened a turn, else the first skill it called, else "other") it SHALL report runs,
input tokens (uncached, cache read, cache write), output tokens and time. It SHALL
report the notes read most and the notes not read. JSON is the default output, and
`--format table` prints tables.

#### Scenario: Two questions and one ingest
- **WHEN** the period holds two `/b:qa` turns and one `/b:ingest` turn
- **THEN** the digest reports two runs of `/b:qa` and one of `/b:ingest`, each with its tokens and time

#### Scenario: One response written on several lines
- **WHEN** the trace writes one model response as three lines that repeat the same token usage
- **THEN** that usage is counted once

#### Scenario: Reading done by a subagent
- **WHEN** a session starts a subagent that reads two notes
- **THEN** both reads and the subagent's tokens count toward that session

### Requirement: Cost is reported only as the traces record it

The digest SHALL report a cost only from cost totals that the traces themselves record,
and SHALL otherwise report the cost as not recorded. It SHALL NOT compute a cost from
token counts and prices.

#### Scenario: Older traces without cost
- **WHEN** the traces of the period carry token usage but no cost totals
- **THEN** the digest reports the tokens and says the cost is not recorded

### Requirement: Reading counts note reads and says what it saw

A read SHALL be a file-read tool call on a note under `content/`, with notes defined as
lint defines them. The digest SHALL report the notes read most and the notes in the vault
that were not read in the sessions found, and SHALL say "not read in the sessions found",
never "never read". It SHALL state that reads through the shell or a search are not
counted.

#### Scenario: Note opened only with cat
- **WHEN** a note was printed with a shell command and never read with the file-read tool
- **THEN** the note is listed as not read in the sessions found, and the output states that shell reads are not counted

### Requirement: The digest reads only, stays local and prints no content

The digest SHALL write no file, SHALL open no network connection, and SHALL use only the
Python standard library. It SHALL NOT print prompt text, answer text, tool output or file
content. The only paths it SHALL print are notes under `content/` and the working
directories of trace folders. It SHALL NOT open the session folders of other tools.

#### Scenario: Prompt naming a client
- **WHEN** a session of the period holds a prompt that names a client
- **THEN** the digest output holds no part of that prompt

#### Scenario: Run on a base
- **WHEN** the owner runs the digest
- **THEN** no file under the base or the trace folders is created or changed

### Requirement: The digest states its coverage and what it did not find

The digest SHALL report the first and last record it found. When the traces start
after the period begins, it SHALL say that Claude Code deletes traces older than its
`cleanupPeriodDays` setting. Without usable traces it SHALL exit with 0 and say which case
holds: no trace folder, no folder for this base, or no record in the period. When the
session folder of Codex exists, it SHALL say that Codex sessions are not read.

#### Scenario: Base used only in another tool
- **WHEN** the computer has no Claude Code trace folder for the base
- **THEN** the digest exits with 0 and says it found no folder for this base

#### Scenario: Period longer than the retention
- **WHEN** the period starts 60 days ago and the oldest trace is 30 days old
- **THEN** the digest reports the window it covers and says that older traces are deleted after `cleanupPeriodDays`

### Requirement: Unreadable trace lines are skipped and counted

The digest SHALL skip a trace line it cannot parse, and a record of a type it reads
(user, assistant, session cost) whose shape it does not recognise. It SHALL count those
lines, report the count, and still report the rest. It SHALL ignore records of types it
does not read.

#### Scenario: Line from a newer version
- **WHEN** a trace holds one truncated line, one assistant record whose usage is not an object, and a record of a type the digest does not read
- **THEN** the digest reports the period from the other lines and says it skipped two lines
