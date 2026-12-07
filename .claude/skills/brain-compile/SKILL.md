---
name: brain-compile
description: 'Use when user says "compile X", "write article about X", "napisz artykuł o X". Synthesizes a new wiki article from existing notes on a topic, citing them as wikilinks, type `compiled-note`; shows its title, type and folder and waits for the owner before writing; keeps disagreements between notes visible as contradiction callouts. Do NOT use for a question answered from the notes (use `/b:qa`).'
---

# COMPILE

## When to use

Trigger phrases: "compile X", "write article about X", "napisz artykuł o X". The user wants a synthesized wiki article on topic X, drawing from notes already in the vault.

## Workflow

1. Read `content/_indexes/vault-map.md` → `catalog.md` → relevant notes for topic X.
2. Follow `graph.md` link chains for related content.
3. **Find where the article goes.** Run `python .claude/skills/brain-lint/scripts/note_types.py show`. The type is `compiled-note`. The topic is the one most of the notes you draw on share. The folder is that type's `new_note_folder` (`.` means the topic folder itself), and its `default_template`, when there is one, is the template you start from; otherwise use the closest matching template in `content/templates/`. When `show` reports no declaration (its `source` is not `declaration`), choose the folder within the topic yourself and say so in the plan.
4. **Show the plan and wait.** Send this one message, then stop until the owner replies:

   ```
   Compile: [[<Title>]]
     Type:      compiled-note
     Folder:    <TOPIC>/<folder>/     (from schema.yml | chosen within the topic: this base has no declaration)
     Draws on:  [[<Note>]], [[<Note>]], … (<n> notes)
     Contradictions: <k> | none
   Reply OK to write it, or correct the title, type or folder. Reply "cancel" to stop.
   ```

   Write as confirmed or corrected. On "cancel", write no article, change no note and log nothing. A run where nobody can reply (a scheduled or scripted run) stops after this message, with no article, no changed note and no log row: compile has no batch mode. Indexes you rebuilt before the message because they were out of date (Navigation Protocol) stay rebuilt.
5. Write the synthesized article, citing sources as `[[wikilinks]]`.
   **Mark contradictions, never smooth them over.** When the notes you compile from disagree, keep both claims in the article and put a callout where they meet:

   ```markdown
   > [!contradiction] <short subject>
   > <Earlier>: <one claim> (source: [[<note>]])
   > <New>: <the other claim> (source: [[<note>]])
   ```

   The callout type is always the English word `contradiction`; the title and labels are in the vault language. Carry over any `> [!contradiction]` callout from a source note that bears on the article. Do not pick a side for the owner, and list every callout in your summary to the user.
6. Set frontmatter: `type: compiled-note` (or the type the owner gave), `agent-created: true`, and a one-line `summary:`. If you cite raw source files directly, list their `_raw/processed/` paths in `sources:`. Fill every field `schema.yml` requires for the type.
7. Save the article at `content/<TOPIC>/<folder>/<Title>.md`, the place the owner confirmed.
8. Update cited notes to link back to the new article. Update all three indexes (`vault-map.md`, `catalog.md`, `graph.md`) per the auto-update rules in CLAUDE.md.
9. **Log the run** in the operation log, one row:

   ```bash
   python .claude/skills/brain-reindex/scripts/oplog.py append --op compile --count created=1 --count updated=<notes that got a link back> --note <the new article> --note <each updated note>
   ```

   Note paths are relative to `content/`, without `.md`. Write no row when the run was cancelled or wrote no article. When `oplog.py` is missing, skip the row and say so.

## Closing message

```
Compiled [[<Title>]] → content/<TOPIC>/<folder>/<Title>.md
Draws on <n> notes; <m> link back to it now.
Contradictions: <one line per callout> | none
```

## Calibration

Compile goes wrong when the article lands in a folder nobody saw (the owner finds it later, or lint flags it), when it reads as a summary of one note rather than a synthesis of several, or when it settles a disagreement between notes by picking a side. Right: the owner sees title, type and folder before anything is written, every claim cites the note it came from, and every disagreement stays a callout.

## See also

CLAUDE.md "Navigation Protocol" — read on every operation before this workflow.
`schema.yml` — where each note type lives; `note_types.py show` prints it.
