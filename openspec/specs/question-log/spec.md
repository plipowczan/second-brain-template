# question-log Specification

## Purpose
Records every question asked of the base as one counts-only row, so the owner can see how
many questions end in a gap and how many of those gaps were false, without the base
keeping any question or answer text.

## Requirements

### Requirement: Every question appends one row to the question log

brain-qa SHALL append exactly one row to `content/_outputs/questions.md` for every
question it answers: a saved answer, a one-line lookup and a `--no-save` answer alike,
through the command or the skill. It SHALL append the row by running
`brain-reindex/scripts/oplog.py append --log questions --op qa`, after the save
decision and before the follow-up offers. A question asked again is a new row.

#### Scenario: Saved answer
- **WHEN** the owner asks a question and brain-qa saves the answer
- **THEN** one `qa` row is appended to `content/_outputs/questions.md` with `saved=1`

#### Scenario: One-line lookup
- **WHEN** the owner asks for one date from one note and brain-qa answers in one sentence
- **THEN** no answer file is written and one `qa` row is appended with `saved=0`

#### Scenario: Not saved on request
- **WHEN** the owner runs `/b:qa --no-save` in a session where brain-qa can run scripts
- **THEN** no answer file is written and one `qa` row is appended with `saved=0`

#### Scenario: Question in Codex
- **WHEN** the owner asks a question in Codex and the agent follows the brain-qa skill
- **THEN** one `qa` row is appended, the same as in Claude Code

### Requirement: The re-answer after gap research appends no row

When gap research answers the original question again after its ingest, that answer
SHALL append no question row. It is part of the research the owner chose, not a new
question, and the ingest records it in the operation log. The same SHALL hold when
`/b:gaps` finds a listed gap answered in the notes and answers the question again.

#### Scenario: Gap researched and answered again
- **WHEN** the owner asks a question, chooses research of its one gap, confirms the ingest, and brain-qa saves a superseding answer
- **THEN** the question log holds one row for that question, the one with `gaps=1`

#### Scenario: Gap found answered in `/b:gaps`
- **WHEN** `/b:gaps` checks a listed gap, finds a note that answers it, and saves a superseding answer
- **THEN** no question row is appended

### Requirement: A question row holds four counts and nothing else

A question row SHALL hold the UTC time, the operation `qa`, the What cell
`notes=N gaps=N false_gaps=N saved=0|1` in this order, and `-` in the Notes cell.
`notes` is the number of distinct notes the answer cites, `gaps` the gaps it states,
`false_gaps` the gaps the gap check found answered in the notes and removed, and `saved`
whether an answer file was written. For this log, `oplog.py` SHALL refuse a note path or
any other key and append nothing.

#### Scenario: Answer citing three notes
- **WHEN** brain-qa saves an answer that cites three notes, states one gap and had one gap removed by the gap check
- **THEN** the row reads `notes=3 gaps=1 false_gaps=1 saved=1` and its Notes cell is `-`

#### Scenario: A path passed for a question
- **WHEN** a caller passes `--note` together with `--log questions`
- **THEN** `oplog.py` refuses with an error and appends nothing

#### Scenario: An unknown key
- **WHEN** a caller passes `--count topic=1` with `--log questions`
- **THEN** `oplog.py` refuses with an error and appends nothing

### Requirement: No question or answer text reaches the log

Neither the question, the answer, a note title, a quotation nor the name of a saved
answer file SHALL be written to `content/_outputs/questions.md`.

#### Scenario: Question about a private matter
- **WHEN** the owner asks a question that names a person and brain-qa saves the answer under a slug of that name
- **THEN** the question row holds only the time, `qa` and the four counts

### Requirement: A run that cannot append prints the row for its caller

When brain-qa cannot run `oplog.py`, because it has no shell, may not write, or the
script fails, it SHALL end its output with exactly one line
`question-log: notes=N gaps=N false_gaps=N saved=0|1` and SHALL NOT state a time in it.
`oplog.py append --log questions --op qa` with those counts, run by the caller with
`--root` set to the base, SHALL add the row with the current UTC time.

#### Scenario: Read-only caller
- **WHEN** another tool runs `/b:qa --no-save` in the base with read-only tools and no shell
- **THEN** no file under `content/` changes and the output ends with one `question-log:` line holding the four counts

#### Scenario: Caller appends the line
- **WHEN** the caller runs `oplog.py --root <base> append --log questions --op qa` with the four counts from that line
- **THEN** one `qa` row with those counts and the current UTC time is appended to the base's question log

### Requirement: The question log is created on first use and only ever appended to

`oplog.py` SHALL create `content/_outputs/questions.md` with the fixed header
`# Question log` and the operation log's table header when the file is missing, and SHALL
otherwise only append, with the operation log's rules for a missing final newline and a
single write. `oplog.py read --log questions` SHALL print its rows as JSON sorted by time.

#### Scenario: First question after an upgrade
- **WHEN** a base without `content/_outputs/questions.md` answers its first question after the upgrade
- **THEN** the file is created with its header and one row

#### Scenario: Reading the rows
- **WHEN** a script runs `oplog.py read --log questions --since 2026-12-01`
- **THEN** it gets the question rows from that UTC date on, sorted by time, and no row of `log.md`

### Requirement: The question log merges and stays out of indexes and exports

`.gitattributes` SHALL mark `content/_outputs/questions.md` with `merge=union`.
Indexes, lint and `/b:export --public` SHALL skip it as they skip the rest of
`content/_outputs/`.

#### Scenario: Two clones asked questions
- **WHEN** two clones of a base each appended question rows and one merges the other
- **THEN** git merges the file without a conflict and keeps the rows of both
