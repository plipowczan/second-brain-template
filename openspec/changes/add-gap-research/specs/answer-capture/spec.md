## ADDED Requirements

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

## MODIFIED Requirements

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
