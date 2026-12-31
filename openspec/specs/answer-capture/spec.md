# answer-capture Specification

## Purpose
Keeps the answers `brain-qa` gives, and the questions the base could not answer, instead
of losing them when the session ends, and makes the open gaps easy to list.

## Requirements

### Requirement: Substantive answers are saved by default

brain-qa SHALL save every substantive answer, without asking, to
`content/_outputs/answers/YYYY-MM-DD_<topic>.md` as `type: answer-note`, and SHALL give
the user the saved path. When that file already exists, it SHALL save under a new name
and SHALL NOT overwrite the existing file. Inside the saved note, citations SHALL be
wikilinks.

#### Scenario: Synthesis from several notes
- **WHEN** the user asks a question whose answer draws on four notes
- **THEN** brain-qa answers, saves the answer under `content/_outputs/answers/` and states the path

#### Scenario: Same topic twice in a day
- **WHEN** brain-qa saves a second answer on the same topic on the same day
- **THEN** the first file is unchanged and the second answer is saved under a different name

### Requirement: One-line lookups are not saved, and the skill says so

brain-qa SHALL NOT save an answer that is a single fact or a yes or no taken from one
note and fits in one or two sentences. It SHALL then say that it did not save the answer,
and why. The question SHALL still add its row to the question log.

#### Scenario: Quick check
- **WHEN** the user asks on what date a note says a tool was released
- **THEN** brain-qa gives the date, writes no answer file, appends one question-log row with `saved=0`, and says that a one-line lookup is not saved

### Requirement: The user can turn saving off

When the user passes `--no-save` or asks not to save, brain-qa SHALL write no answer
file and SHALL say that it did not save the answer at the user's request. This SHALL hold
in non-interactive runs too. The question SHALL still add its row to the question log,
or print it for the caller when brain-qa cannot write.

#### Scenario: Non-interactive query
- **WHEN** another tool runs brain-qa non-interactively with `--no-save`, with read-only tools
- **THEN** no file is written under `content/`, the output says the answer was not saved on request, and it ends with the `question-log:` line

#### Scenario: Interactive question not saved
- **WHEN** the owner runs `/b:qa --no-save` in a session where brain-qa can run scripts
- **THEN** no answer file is written, and the only change under `content/` is one new row in `content/_outputs/questions.md`

### Requirement: A saved answer shows its basis and its gaps

A saved answer SHALL have:

- frontmatter with the fields the schema requires for `answer-note`, and `gaps:` with the
  number of gaps as an integer;
- the answer;
- a section on what the answer rests on, which links every note used and says which
  parts are inference rather than note content;
- a section of gaps, which names each part of the question the base could not answer, or
  states that there are none.

The section headings SHALL be in the base's primary language. `gaps:` SHALL equal the
number of gaps listed, and SHALL be `0` when the section states that there are none.

#### Scenario: Answer with two gaps
- **WHEN** brain-qa saves an answer in a Polish base and the vault covers only part of the question
- **THEN** the note has Polish headings for its basis and its gaps, lists two gaps, and has `gaps: 2` in its frontmatter

### Requirement: Writing back into notes still needs the user's choice

After saving, brain-qa SHALL still offer to promote the answer with brain-compile and to
file its content into existing notes with brain-enhance, and SHALL offer research of its
gaps where `gap-research` allows it. It SHALL NOT change topic notes unless the user
chooses one of these; research changes notes only through an ingest plan the user
confirms.

#### Scenario: Saved answer, no choice made
- **WHEN** brain-qa saves an answer and the user does not take up any offer
- **THEN** no note outside `content/_outputs/answers/` has changed

#### Scenario: Research chosen, plan cancelled
- **WHEN** the user chooses research of a gap and then cancels the ingest plan
- **THEN** no note outside `content/_outputs/answers/` has changed

### Requirement: Gap listing includes saved answers

The gaps script SHALL list every saved answer whose `gaps:` value is greater than zero,
with its path, title, date and number of gaps, newest first. It SHALL skip answers
without a `gaps:` field and answers that another answer names in `supersedes:`, and SHALL
report an empty list when there is no answers folder. It SHALL also list the research
sources waiting in the inbox, with path, date and answer.

#### Scenario: Mixed answers
- **WHEN** the answers folder holds one answer with `gaps: 2`, one with `gaps: 0` and one older answer without `gaps:`
- **THEN** the gaps script lists only the first answer, with the count 2

#### Scenario: Superseded answer
- **WHEN** an answer with `gaps: 2` is named in another answer's `supersedes:`, and that answer has `gaps: 1`
- **THEN** the gaps script lists only the newer answer, with the count 1

#### Scenario: Every gap closed
- **WHEN** an answer with `gaps: 2` is named in the `supersedes:` of an answer with `gaps: 0`
- **THEN** the gaps script lists neither answer

#### Scenario: Superseding answer deleted
- **WHEN** the owner deletes the answer that superseded an answer with `gaps: 2`
- **THEN** the gaps script lists the older answer again

#### Scenario: Research waiting
- **WHEN** `content/_raw/inbox/` holds a file with `origin: agent-research` and `answer: "_outputs/answers/2026-12-07_tea.md"`
- **THEN** the gaps script lists that file as waiting research for that answer

### Requirement: A saved answer counts the gaps the check found answered

A saved answer SHALL have `false-gaps:` in its frontmatter: an integer, the number of
candidate gaps that the gap check (`qa-navigation`) found answered in the notes, `0` when
there were none. `gaps:` SHALL keep counting only the gaps the answer states.

#### Scenario: One false gap, one real gap
- **WHEN** the synthesis proposes two gaps, the gap check finds a note that answers one of them, and brain-qa saves the answer
- **THEN** the answer has `gaps: 1` and `false-gaps: 1`, and its gaps section lists one gap

#### Scenario: No candidate gap
- **WHEN** brain-qa saves an answer that the notes cover in full
- **THEN** the answer has `gaps: 0` and `false-gaps: 0`

### Requirement: The gap listing goes on past an answer that is not UTF-8

The gaps script SHALL leave out a saved answer that is not UTF-8, SHALL name it under
`unreadable` with the line of the first byte that is not, and SHALL list the other answers as
before. Such an answer SHALL supersede nothing, because its `supersedes:` cannot be read. When
every saved answer is UTF-8, the output SHALL have no key `unreadable`.

#### Scenario: One answer in UTF-16
- **WHEN** the answers folder holds an answer with `gaps: 1` and one saved in UTF-16
- **THEN** the script exits with code 0, lists the first answer, and names the second under `unreadable` with `line=1`

#### Scenario: It replaced an older answer
- **WHEN** the answer saved in UTF-16 names an older answer with `gaps: 2` in `supersedes:`
- **THEN** the older answer is listed with the count 2
