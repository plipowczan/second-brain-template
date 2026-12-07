## ADDED Requirements

### Requirement: The limits file covers knowledge from the web

`LIMITS.md` SHALL name knowledge from the web as a failure mode: research is an agent's
choice of pages, one page is one view, pages change or disappear, and the agent can
misread a passage. It SHALL tell the owner to open the URL and passage in the research
source under `_raw/processed/` before a decision, and the agent never to research without
the owner's choice nor fold a `[!research]` callout into a note's own text.

#### Scenario: Reader looks up web research
- **WHEN** a reader opens `LIMITS.md` after the template ships gap research
- **THEN** it names knowledge from the web, with at least one action for the owner and one for the agent
