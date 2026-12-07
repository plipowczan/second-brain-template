## MODIFIED Requirements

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
