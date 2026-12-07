# gap-research Specification

## Purpose
Lets the owner close a gap that `brain-qa` or `brain-gaps` found, by light web research
they choose, routed into the base through the ingest plan and marked as an agent's web
research wherever it lands.

## Requirements

### Requirement: Research is offered for a saved answer whose gaps survived the check

After saving an answer whose gaps section lists gaps that remain after the gap check
(`qa-navigation`), brain-qa SHALL offer web research of those gaps in one question,
together with its compile and enhance offers. It SHALL NOT offer research for an answer it
did not save.

#### Scenario: Answer with two real gaps
- **WHEN** brain-qa saves an answer with two gaps that the gap check did not answer
- **THEN** its closing message holds one question that lists both gaps, numbered, and the compile and enhance offers

#### Scenario: Answer not saved
- **WHEN** the user runs `/b:qa --no-save` and the answer has a gap
- **THEN** brain-qa offers no research

### Requirement: No offer when nobody can reply

brain-qa SHALL NOT offer research in a run where nobody can reply in the session: a run
started by another tool or a schedule, or one in which it cannot ask a question. The
saved answer SHALL stay listed by the gap listing.

#### Scenario: Non-interactive run
- **WHEN** another tool runs brain-qa non-interactively, and brain-qa saves an answer with a gap
- **THEN** the output holds no research offer, and the gaps script lists the answer

### Requirement: Some gaps are never offered for research

The offer SHALL leave out a gap that is an unresolved contradiction, a gap that names a
part of the base the answer did not read, and a gap that only the owner can fill (their
own decisions, plans, people or work).

#### Scenario: Contradiction and real gap
- **WHEN** a saved answer has one unresolved contradiction and one gap about a public fact the base lacks
- **THEN** the offer lists only the gap about the public fact

#### Scenario: Unread catalog section
- **WHEN** an answer's gap says a catalog section was too large to read in full
- **THEN** that gap is not offered for research

### Requirement: The owner chooses, and sees each query first

The offer SHALL show, for each gap, the exact query that would be sent to the web. No
agent SHALL start and nothing SHALL be written for research before the owner names the
gaps to research. A reply that names none SHALL end the procedure with nothing written.

#### Scenario: Owner picks one of three
- **WHEN** the offer lists three gaps with their queries and the owner replies "2"
- **THEN** only the second gap is researched

#### Scenario: Owner declines
- **WHEN** the owner replies "no"
- **THEN** no agent starts and no file is written

### Requirement: A query is built from the gap, without private context

A query SHALL be a self-contained question built from the gap, not from note text. It
SHALL NOT contain a name of a person, client or company that the owner's question did not
contain.

#### Scenario: Gap in an answer that cites a client note
- **WHEN** the answer drew on a note that names a client, and the gap is about a public standard
- **THEN** the query asks about the standard and does not name the client

### Requirement: Queries pass the privacy sweep

Before any agent starts, every chosen query SHALL be checked with the export privacy
sweep, which reads the Always-cut terms of `content/_privacy.md` and
`content/_privacy.local.md` and its hard patterns. A query with any hit SHALL NOT be sent:
the owner SHALL be told which gap was blocked and why, with an Always-cut term masked, and
asked for another query or none.

#### Scenario: Query with an Always-cut term
- **WHEN** `content/_privacy.local.md` lists "Acme Labs" as Always cut and a chosen query contains "acme-labs"
- **THEN** no agent receives that query, and the owner is asked to rephrase it with the term shown as `[private]`

#### Scenario: Query with an email address
- **WHEN** a chosen query contains an email address
- **THEN** no agent receives that query, and the owner is told it holds an email address

### Requirement: One agent per chosen gap returns sources, not files

Each chosen gap SHALL be researched by one web-search agent, given a self-contained prompt
with today's date. The agent SHALL return text with 3 to 5 sources, each with title,
publisher, publication date, URL and the quoted passage its claim rests on, and SHALL
name disagreements between sources. The agent SHALL write no file.

#### Scenario: Research in Codex
- **WHEN** the procedure runs in Codex, which starts its own subagent instead of `web-search-agent`
- **THEN** the subagent gets the whole contract in its prompt and returns the same shape

### Requirement: Research that finds nothing writes nothing

When the agent returns no source, cannot reach the network, fails, or no agent can be
started, the procedure SHALL write no file for that gap, SHALL say why, and the gap SHALL
stay in the answer and in the gap listing.

#### Scenario: Offline
- **WHEN** the owner chooses a gap and the agent cannot reach the network
- **THEN** no file is written under `content/` and the report says the gap was not researched and why

### Requirement: A research source is marked as an agent's web research

For each gap with at least one source, the procedure SHALL write one file
`content/_raw/inbox/research-<slug>.md` (a unique name), whose frontmatter has
`origin: agent-research`, the query, the date, the answer it came from (relative to
`content/`), the gap and the source URLs, and whose first line says, in the vault
language, that it is an agent's web research and not a source the owner chose.

#### Scenario: One researched gap
- **WHEN** the agent returns four sources for a gap of `_outputs/answers/2026-12-07_tea.md`
- **THEN** `content/_raw/inbox/research-<slug>.md` exists with `origin: agent-research`, `answer: "_outputs/answers/2026-12-07_tea.md"` and the four URLs

### Requirement: Research sources are ingested on their own, with the plan

The procedure SHALL run brain-ingest on the research files it wrote, and only on them,
in normal mode. The plan entry of a research source SHALL say that it is an agent's web
research, with its number of sources and the answer it came from.

#### Scenario: Inbox with other sources
- **WHEN** the inbox holds twelve sources of the owner's and the procedure writes one research file
- **THEN** the ingest plan covers only the research file, and the twelve sources stay in the inbox

### Requirement: Web knowledge in a note sits in a research callout

brain-ingest SHALL put what it writes from a source with `origin: agent-research` in a
`> [!research]` callout whose title gives the subject and the research date and that
links the pages the content rests on. A new note made only from research sources SHALL
open with such a callout under its title. The callout type SHALL be the English word
`research`; its title and labels SHALL be in the vault language.

#### Scenario: Addition to an existing note
- **WHEN** a research source adds a figure to an existing note built from the owner's sources
- **THEN** the figure is inside a `> [!research]` callout that links its page, and the note's other text is unchanged

#### Scenario: New note from research
- **WHEN** the plan creates a note from a research source alone
- **THEN** the note's first block under its title is a `> [!research]` callout saying it was written from an agent's web research

### Requirement: Answers present web research as such

brain-qa SHALL present a claim that rests on a `[!research]` callout as an agent's web
research, in the chat answer and in the saved basis section.

#### Scenario: Answer drawing on a research callout
- **WHEN** an answer uses a figure that a note holds inside a `[!research]` callout
- **THEN** the answer says the figure comes from an agent's web research and links the note

### Requirement: A new answer supersedes the old one

After an ingest from research that wrote at least one note, brain-qa SHALL answer the
original question again and save a new answer, never overwriting the old one. The new
answer SHALL have `supersedes:` with the old answer's path relative to `content/`, and
its gaps section SHALL list the gaps still open. The old answer SHALL stay unchanged.

#### Scenario: One of two gaps closed
- **WHEN** the owner researched one of two gaps and the ingest wrote a note that answers it
- **THEN** a new answer is saved with `supersedes:` naming the old one and `gaps: 1`, and the old file is byte for byte unchanged

### Requirement: A cancelled plan leaves the research waiting

When the owner cancels the ingest plan, the research files SHALL stay in
`content/_raw/inbox/`, no new answer SHALL be saved, and the report SHALL say where the
files wait and how to ingest them.

#### Scenario: Cancel at the plan
- **WHEN** the owner replies "cancel" to the plan of a research ingest
- **THEN** the research file is still in the inbox, no answer is added under `content/_outputs/answers/`, and the report names the file

### Requirement: The gaps skill offers research for chosen gaps

When the gap listing holds answers with gaps and the owner can reply, brain-gaps SHALL
offer research for their gaps. For each gap the owner chooses, it SHALL run the gap check
against the current base first: a gap the base now answers SHALL get a new answer that
supersedes the old one, not research.

#### Scenario: Gap answered since
- **WHEN** the owner chooses a gap from an answer saved months ago, and a note added since answers it
- **THEN** brain-gaps starts no research and saves a new answer that supersedes the old one

### Requirement: Research waiting in the inbox is not repeated

For a chosen gap whose research source already waits in the inbox, brain-gaps SHALL NOT
research it again, and SHALL point to ingesting that file.

#### Scenario: Earlier plan cancelled
- **WHEN** the owner chooses a gap whose research file is still in the inbox after a cancelled plan
- **THEN** no agent starts, and brain-gaps names `/b:ingest content/_raw/inbox/<that file>`
