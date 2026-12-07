## ADDED Requirements

### Requirement: Each gap is searched for on its own before the answer states it

Before an answer states a gap, saved or not, brain-qa SHALL search for that gap on its
own words: a case-insensitive pattern over `content/_indexes/catalog.md`, with synonyms
and the words a note title would use, then the same pattern over the note text under
`content/`, leaving out `_raw/` and `_outputs/`. A note that answers the gap SHALL be read
and used, and the gap SHALL NOT be stated.

#### Scenario: Gap answered under other words
- **WHEN** the synthesis leaves a gap about "steeping time", and a note titled for brewing guidelines gives it as "infusion length"
- **THEN** the search finds that note, the answer uses it, and the gaps section does not list the gap

#### Scenario: Real gap
- **WHEN** neither the catalog nor the note text matches the gap's pattern
- **THEN** the answer states the gap
