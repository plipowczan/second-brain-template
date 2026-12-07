---
name: brain-qa
description: 'Use when user says "research X", "what do my notes say about X", "co mam w notatkach o X". Answers from the vault citing notes, checks every gap before stating it, saves substantive answers to `_outputs/answers/` with their basis and gaps, and offers web research of real gaps, which starts only on the owner''s reply. `--no-save` answers without saving the answer. Do NOT use for researching a topic on the web from scratch (use `/b:research`).'
---

# Q&A

## When to use

Trigger phrases: "research X", "what do my notes say about X", "co mam w notatkach o X". The user wants an answer drawn from existing vault content.

Substantive answers are saved by default, because a good answer — and the part of the question the vault could not answer — is lost when the session ends. Pass `--no-save`, or ask not to save, to answer without saving the answer. Every question, saved or not, adds one row of counts to the question log (step 11), never its text.

A gap that survives its own search (step 8) can be researched on the web, on the owner's choice (step 12): one search agent per gap, the result ingested with the plan, then a new answer. The procedure is in `gap-research.md` next to this file, read only when the owner chooses research.

## Workflow

1. **Search the catalog with a pattern.** Search `content/_indexes/catalog.md` case-insensitively for the question's key terms and read the matching lines. Do not read the catalog or its sections whole at this step. Build the pattern in the vault's primary language and in the question's language, with synonyms and the words a note title would use: for "przepis na ciasto", search `cake|baking|recipe`. Each matching line is one note: title, type, date, tags, one-line summary, outgoing links. If the first pattern finds nothing useful, try a broader one. Note each candidate's repo-root-relative file path (`content/<TOPIC>/.../<Note>.md`), found by its title (for example a file search for `content/**/<Title>.md`) — you'll need it for citations.
2. **Only when the patterns find nothing:** read the folder table in `content/_indexes/vault-map.md` (skip the read if the map is already in your context), read the matching folder sections of `catalog.md`, then search the notes under `content/` directly. Say that the vault does not cover the question only after all three found nothing. If a catalog section was too large to read in full, remember which parts you skipped: they go into the answer's gaps.
3. **Links, only when the question needs them** — how notes connect, or a candidate that rests on another note: search `content/_indexes/graph.md` for the candidate's title and follow the chain. Do not read `graph.md` whole.
4. Read the actual note files — only the ones identified, not the whole vault.
5. **Contradictions.** If a note you use carries a `> [!contradiction]` callout that bears on the question, present both claims with their sources. Do not pick one without saying so. Each contradiction the answer cannot resolve is a gap (step 10).
6. **Limits.** In every answer, a claim from one note that cites one source is that source's view, two notes that agree may rest on the same source, and a relevant note you did not read is a gap, not support. A claim that rests on a `> [!research]` callout is an agent's web research, not the owner's source: say so, as one page's view. **Read `LIMITS.md`** (repository root) **only before you say the vault is sure, complete or consistent about something**, or when the user asks how far to trust the answer; then name the limits that apply. If it is missing then, say so and make no claim of certainty.
7. Synthesize the answer. **Cite every vault-drawn claim as a markdown link**, not a wikilink: `[Note Title](<percent-encoded repo-root path>)`. Rules:
   - **Label** = the plain note title, readable, spaces and parens left as-is.
   - **URL** = the repo-root-relative path from step 1, **percent-encoded**: space → `%20`, `(` → `%28`, `)` → `%29`. An unencoded space or `)` breaks the link.
   - Example: `[Open Knowledge Format (OKF)](content/AI/KNOWLEDGE/INFO/Open%20Knowledge%20Format%20%28OKF%29.md)`
   - Do **NOT** use wikilink `[[ ]]` syntax and do **NOT** wrap the URL in quotes.
   - This renders as a clean clickable label that opens the file in **Claude Desktop** and **VSC markdown preview**. Note: the **VS Code integrated terminal cannot make spaced file paths clickable** (upstream VS Code OSC-8 bug) — citations won't be clickable there regardless of format; this is a known external limitation, not a citation error.

   Clearly distinguish wiki content from inference. Flag gaps where the vault has no coverage.
8. **Check each gap before you state it.** Answers too often say the notes do not cover something a note covers under other words. For each gap the answer is about to state, search for the gap on its own words, not the question's: a case-insensitive pattern over `content/_indexes/catalog.md`, built as in step 1 with synonyms and the words a note title would use, then the same pattern over the note text under `content/`, leaving out `_raw/` and `_outputs/`. Read a note that matches. If it answers the gap, use it in the answer with its citation, and do not state the gap. State a gap only when this search found nothing. Do this whether or not the answer will be saved, and count the gaps this search answered: a saved answer records the count as `false-gaps:` (step 10), the question log as `false_gaps` (step 11).
9. **Decide whether to save:**
   - **The user passed `--no-save` or asked not to save** → write no answer file, and end the answer by saying it was not saved at their request. This holds in non-interactive runs too (another tool calling `/b:qa --no-save`). The question is still logged (step 11).
   - **One-line lookup** — a single fact, or a yes or no, taken from one note and fitting in one or two sentences → write no answer file, and end the answer by saying it was not saved because it is a one-line lookup.
   - **Anything else is substantive** → save it (step 10) without asking.
10. **Save** to `content/_outputs/answers/YYYY-MM-DD_<topic>.md`, where `<topic>` is a short kebab-case slug. If that file exists, add `-2`, `-3`, … — never overwrite an earlier answer. Tell the user the path. The note:

   ```markdown
   ---
   title: "<the question, or a short title for it>"
   date: YYYY-MM-DD
   type: answer-note
   summary: "<the answer in one line>"
   gaps: <number of items in the gaps section; 0 when it says there are none>
   false-gaps: <number of gaps step 8 found answered in the notes; 0 when none>
   agent-created: true
   ---

   # <title>

   <the answer>

   ## <"What this rests on", in the vault language>

   - [[<Note A>]] — <what it contributed>
   - [[<Note B>]] — <what it contributed>
   - <Inference>: <which parts of the answer are your reasoning, not note content>

   ## <"Gaps", in the vault language>

   - <a part of the question the vault could not answer>
   - <Unresolved contradiction>: [[<Note C>]] — <subject>
   ```

   - **Inside the saved vault note, cite with `[[wikilinks]]`, not markdown links** — wikilinks are the vault convention, render in Obsidian, and feed `graph.md`. The markdown-link form is for the chat answer only.
   - The headings and labels are in the vault's primary language (from `content/WRITING_STYLE.md`); `gaps:` is a number, so scripts can count gaps whatever the language. When the vault answered everything, the gaps section says so in one line and `gaps: 0`. `false-gaps:` is a number too: the gaps the synthesis proposed that step 8 then found answered in the notes. `gaps:` plus `false-gaps:` is how many gaps the synthesis proposed.
   - `content/_outputs/` is outside the indexes, so saving needs no index update. `/b:gaps` lists saved answers whose `gaps:` is above zero.
11. **Log the question**, whatever step 9 decided: one row of counts, never the question, a title or a path.

    ```bash
    python .claude/skills/brain-reindex/scripts/oplog.py append --log questions --op qa --count notes=<N> --count gaps=<N> --count false_gaps=<N> --count saved=<0|1>
    ```

    `notes`: the distinct notes the answer cites. `gaps`: the gaps it states. `false_gaps`: the gaps step 8 found answered. `saved`: `1` when step 10 wrote the answer file. If you cannot run the script (no shell, no permission to write, or it fails), end your output instead with exactly one line, with no time: `question-log: notes=<N> gaps=<N> false_gaps=<N> saved=<0|1>`. The caller appends it (`ENVIRONMENTS.md`).
12. **Offer the follow-ups**, and change no topic note unless the user chooses one:
    - Promote the answer to a full wiki article via the `brain-compile` skill.
    - File the new content back into existing notes via the `brain-enhance` skill.
    - **Research the gaps on the web**, only for a saved answer whose gaps section still lists gaps, and only when the user can reply in this session. No research offer when the answer was not saved, or when nobody can reply (another tool or a schedule started the run, or you cannot ask a question): `/b:gaps` lists the answer for later. Leave out of the offer an unresolved contradiction (the owner decides it, not the web), a part of the vault you did not read (read it instead), and a gap only the owner can fill: their own decisions, plans, people or work (say that a note from them would close it).

    For each gap you offer, write the web query: a self-contained question built from the gap, never from note text, in the language that searches best (usually English), with no name of a person, client or company that the user's question did not contain. Put the offer in one question, in the vault language:

    ```
    Gaps the base does not answer (searched in the catalog and the notes):
      1. <gap> → web query: "<query>"
      2. <gap> → web query: "<query>"
    Research any of them on the web? One search agent per gap, 3–5 sources each. The result
    goes to content/_raw/inbox/ and through /b:ingest, which shows its plan before writing.
    Reply with numbers, or "no".
    Also: /b:compile turns this answer into a wiki note, /b:enhance files it into notes.
    ```

    On a reply that names gaps, read `.claude/skills/brain-qa/gap-research.md` and follow it with this answer, these gaps and their queries. On "no" or no reply, nothing more happens.

## Closing message

Every answer ends in this shape, in the vault language:

```
<the answer, every vault-drawn claim cited as a markdown link (step 7)>

Gaps: <one line per gap that survived step 8> | none
Saved: content/_outputs/answers/<file> | Not saved: at your request | Not saved: one-line lookup
<the follow-up offer of step 12>
question-log: notes=<N> gaps=<N> false_gaps=<N> saved=<0|1>   (only when step 11 could not run the script)
```

## Calibration

Q&A goes wrong when it says the notes do not cover something they cover under other words, when it presents one note's single source as settled, and when a gap goes to the web without the owner's choice. Right: every stated gap survived its own search (step 8), every claim names what it rests on, and research starts only on the owner's reply to the step 12 offer.

## See also

CLAUDE.md "Navigation Protocol" — read on every operation before this workflow.
`LIMITS.md` — read before telling the user the vault is sure of anything.
`gap-research.md` (this folder) — the research procedure, read only when the owner chooses research of a gap.
