## ADDED Requirements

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
