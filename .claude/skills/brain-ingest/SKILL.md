---
name: brain-ingest
description: 'Use when user says "ingest", "process inbox", "przetworz nowe pliki", or when files appear in `content/_raw/inbox/`. Turns raw sources into wiki notes across every note they touch: shows one plan before writing, marks contradictions instead of overwriting, records the archive path as the source, updates all 3 indexes and the log. `--backlog [N]` takes the N oldest sources (10 by default) and stops, for a large inbox; `--batch` skips the plan; inbox file paths take only those files.'
---

# INGEST

## When to use

Trigger phrases: "ingest", "process inbox", "przetworz nowe pliki". Files have appeared in `content/_raw/inbox/` and need to be turned into wiki notes.

**Also accepts YouTube URLs as arguments:** `/b:ingest https://youtu.be/X https://www.youtube.com/watch?v=Y`. URLs and files can be mixed in one batch — they cluster together under the same logic.

**Batch mode:** `/b:ingest --batch` (or the user explicitly asks to ingest without review) skips the plan question. It is never switched on by you, whatever the number of sources.

**Backlog mode:** `/b:ingest --backlog [N]` takes N sources per run (10 when N is omitted): every YouTube URL given as an argument, then the oldest sources in the inbox until the run holds N. It runs the normal plan and write for those only, then stops and says how many wait. Run it again for the next batch. The inbox is the checkpoint: whatever a run did not archive is still there, so a stopped run loses nothing, with or without git. With `--batch` it takes the same N per run without the plan question; `--batch` alone still takes the whole inbox.

**Without either flag, an inbox of more than 10 sources is taken as `--backlog 10`**, and the plan message says so: a plan over dozens of sources is too long to correct, and reading them all in one go is where the reading gets shallow.

**Named files:** `/b:ingest content/_raw/inbox/<file> …` takes only the named inbox files (and the attachments they reference); every other inbox file stays where it is. The named files are this run's inbox: the rules above apply to them alone. Gap research (`/b:qa`, `/b:gaps`) uses this to ingest the sources it wrote.

**Web research sources:** a source whose frontmatter has `origin: agent-research` is an agent's web research for a gap, not a source the owner chose. It is ingested only with the plan: batch mode leaves it in the inbox. What you write from it is marked (Phase 2 step 3).

Cluster detection runs within one batch. Two related sources that fall into different batches become two notes linked as usual; the owner can merge them with `/b:refactor`.

## Workflow

Four phases. Phase 0 runs only when YouTube URLs are present as arguments. Phase 1 reads every source, maps it against the vault and ends with **one** message to the user: the plan, together with the cluster question if there are clusters. Nothing is written before the reply. Phase 2 writes autonomously. Phase 3 verifies and reports.

A source does not become one summary note. It becomes a main note plus an addition to every existing note it has something to say about — and the user sees that map before anything is written, because a misreading caught in the plan costs one reply, while a misreading written into five notes comes back in every later answer.

### Phase 0 — Arguments and YouTube fetch

1. Validate args. `--batch` switches on batch mode. `--backlog` switches on backlog mode, and a whole number of 1 or more right after it is N. Any token matching `^https?://(www\.|m\.)?(youtube\.com|youtu\.be)/` is a YT URL. A path that starts with `content/_raw/inbox/` (written from the repository root, `\` read as `/`) and names an existing file there is a named file. Any other non-empty argument (a number not right after `--backlog`, a bare file name, a path outside the inbox or to a missing file included) aborts the whole call with a clear error naming it, before any work begins.

The rest of Phase 0 is skipped entirely when there are no URLs.

2. Verify prerequisites:
   - `yt-dlp` (required). Don't pre-check it with `which`: `yt_fetch.py` finds it itself, trying `$YT_DLP_CMD`, then a `yt-dlp` on PATH that actually starts, then the `yt_dlp` module under Python. If the script exits 3 with `yt-dlp not found`, abort the whole call with the install hint (`pip install yt-dlp`).
   - `ffmpeg` on PATH (needed only for Whisper fallback).
   - `$WHISPER_CPP_BIN` + `$WHISPER_MODEL` env vars (needed only for Whisper fallback).
3. For each URL, run:

   ```bash
   python .claude/skills/brain-ingest/scripts/yt_fetch.py <url> --out-dir content/_raw/processed/
   ```

   On success, stdout is one-line JSON: `{video_id, title, archive_path, transcription, duration}`.
   On failure, exit code is 2 (bad URL) or 3 (fetch failure), with the reason on stderr. **Skip that URL and continue with the rest.** Collect failures for the final report.

4. Build a `Source` object per URL (in-memory, for Phase 1/2):

   ```
   Source { origin: "youtube", title, body=<archive file contents>, tokens (from title + chapters + first 2000 chars), meta (from frontmatter), raw_path=archive_path }
   ```

5. Inbox files (if any) also yield `Source` objects with `origin: "file"`. Phase 1 operates on the union.

**Idempotency check.** Before fetching, scan `content/_indexes/catalog.md` and the topic-folder notes for any frontmatter with the same `video_id`. If a match exists, skip Phase 0 fetch for that URL and feed the existing source path into Phase 1 as an existing note to update.

The transcripts Phase 0 archives into `content/_raw/processed/` are the only files written before the plan is answered: the plan needs them.

### Phase 1 — Read, map, plan

1. Read `content/_indexes/vault-map.md` to understand current vault structure.
2. List the inbox with the script, and merge in any `Source` objects built by Phase 0:

   ```bash
   python .claude/skills/brain-ingest/scripts/inbox_order.py
   ```

   Its JSON has `sources` (oldest first: a `YYYY-MM-DD` date in the file name, else the frontmatter `date:`, else the modification time; ties by name), `attachments` (image and media files: never a source, they move with the source that references them in Phase 2 step 9), `unusable` (empty or unreadable files) and, per source, `duplicate_of` (a file in `_raw/processed/` with the same content, or null). If there are no sources and no URLs, report "Inbox empty and no URLs provided, nothing to process" (naming any unusable files) and exit.

   **Which sources this run takes.** With named files, keep only the `sources` and `unusable` entries that are named files, and the `attachments` a named file references; the rest of the inbox is not part of this run, and every rule below applies to what is left. In backlog mode, or with more than 10 sources and neither `--backlog` nor `--batch` (then N is 10): every URL, then the first `sources` until the run holds N; with more URLs than N, every URL and no inbox file. Otherwise every source. In batch mode a source whose frontmatter has `origin: agent-research` does not count and stays in the inbox; the report names it. Unusable files never count and stay in the inbox. A source with a `duplicate_of` does not count either, so the run still holds N sources to ingest: an interactive run proposes it as a skip (below); batch mode leaves it in the inbox and names it in the report. A file that a source in this run references (a `.pdf` it embeds, say) is that source's attachment, not a source of its own.
3. **Batch mode only:** before touching the first source, tell the user that batch mode runs without the plan review and that its notes come out thinner than reviewed ones, because nobody corrects your reading of the sources.
4. **Read each source end to end** before forming a view of it. Note what it is (article, transcript, thread, notes) and who wrote it.
5. **Cluster detection.** For each pair of sources (file or YT):
   - Tokenize titles (or YT video titles): split on spaces, hyphens, underscores; lowercase; drop stop-words of the vault language and of the source language.
   - Read the first ~200 characters of each source body (file content or transcript) for additional tokens. YT sources also contribute their channel name and chapter titles as tokens.
   - Group files sharing **≥2 distinctive tokens** OR one strong product-name token appearing in multiple titles.
   - A cluster requires **≥2 files** to form.
6. **Map each source against the vault.** Use `content/_indexes/catalog.md` to find candidate notes, `graph.md` to follow their links, and read every candidate you are about to list. Sort what the source touches into three groups:
   - **Main note** — the one note that carries the source's main subject: an existing note (overlap → it is updated) or a new one.
   - **Existing notes to add to** — notes that exist and to which the source adds a fact, a figure, an example or a counter-claim. Write down, per note, what it gains.
   - **New notes** — subjects the source covers in enough depth to stand alone, that have no note yet.

   A note the source only *mentions* is not an addition and is not in the map (Phase 2 step 8 says how it is linked). There is no quota: a source that adds to no other note is fine, and the report says why.

   **Where each new note goes.** Run `python .claude/skills/brain-lint/scripts/note_types.py show` once per run. For every note to create, choose the topic per CLAUDE.md rules and a type the declaration lists; the note goes to that type's `new_note_folder` in the topic (`.` is the topic folder itself) and starts from its `default_template`. When another template of the same type fits better, use it and the folder it declares. When the type declares no template, or the base has no declaration, start from the closest matching template in `content/templates/`, or from none. YouTube sources take `knowledge-note` with its default template and folder when the declaration has that type; otherwise classify them like any source, from `title + description + channel + chapter titles + first ~2000 chars of transcript`. When `show` reports no declaration (its `source` is not `declaration`), choose the type from the types it lists and the folder within the topic yourself, and the plan says so (step 8).
7. **Check for contradictions.** For the main note (if it exists) and every existing note in the map, compare what the source says with what the note claims. List every conflict: the note, its claim, and the source's claim.
8. **Send the user one message** for the whole run. It holds the cluster block (only if clusters exist), then one plan block per source:

   ```
   Cluster "<name>" (<N> files):
     - <filename>   [parent candidate]   ← only if title lacks team/repo slash pattern but shares cluster tokens
     - <filename>   [repo]
     ...
   Options:
     A) Separate tool notes (CLAUDE.md default — each repo gets own note)
     B) Parent hub note + children (knowledge-note + N tool notes, bidirectional links)
     C) Custom — describe

   1. <source file name or video title>
      Claims:      <what the source argues, one sentence>
      Create:      [[<Main note>]] (main) → <TOPIC>/<folder>/, <type>; [[<New note>]] → <TOPIC>/<folder>/, <type>
      Add to:      [[<Existing note>]] — <what it gains>; [[<Other note>]] — <what it gains>
      Contradicts: [[<Existing note>]]: "<its claim>" vs "<the source's claim>"   (or: none found)
   2. ...

   Reply OK to write this, or correct it: a different reading, a note's folder or type, a note to leave alone, a cluster choice. Reply "cancel" to stop.
   ```

   Mark an existing main note as `(main, update)` instead of `(main)`; a note that exists keeps its place and gets no folder or type. `<folder>` is the folder inside the topic from step 6 (`<TOPIC>/` alone when it is the topic folder). Write the block in the vault language. When the base has no declaration (step 6), the message starts with one line saying that `schema.yml` does not declare where each type lives, so the folders below are your choice.

   For a source whose frontmatter has `origin: agent-research`, add one line after `Claims:`: `Origin:      web research by an agent, <n> sources, for <its answer: path>`. When the map finds an existing note that already answers the source's `question:`, say so on that line (`— [[<Note>]] already answers this`): the gap behind the research may not be real, and the owner can cancel or skip it.

   **When this run takes a part of the inbox** (backlog mode, or more than 10 sources), the message starts with one line: `Batch: <n> of <total> sources, oldest first; <m> wait for the next run.`, followed by `(more than 10 sources in the inbox: taking 10)` when you switched to batches yourself. Add, when there are any:

   ```
   Skip (same content as an archived source): <file> = _raw/processed/<file>
   Unusable (left in the inbox): <file> — empty | unreadable
   ```

   A source with a `duplicate_of` is proposed as a skip, not planned, and is not one of the N. The owner may confirm, plan it after all, or mark other sources to skip in the reply. A confirmed skip moves to `content/_raw/skipped/` (Phase 2 step 10), so the next batch does not offer it again; the owner can move it back to the inbox.
9. **Wait for the reply**, then write according to the plan as confirmed or corrected: a note the reply moves or retypes is written where the reply puts it, and nowhere else. Count the corrections for the log row (Phase 3 step 5). If the user cancels: write no note and no index, leave every inbox file where it is, and report that nothing was ingested (name any transcripts Phase 0 already archived).

**In batch mode** skip steps 8–9: resolve every cluster with option A (separate notes) and go straight to Phase 2 with the plan you built.

### Phase 2 — Execute

For each source (cluster handling per the user's choice from Phase 1), following the plan:

1. **Type, template and folder** of every new note are the ones the plan settled (Phase 1 step 6, as the reply confirmed or corrected them); in batch mode, the ones step 6 chose.

   **Language enforcement:** The canonical vault language is whatever this vault's writing-style document declares as its primary language — `content/WRITING_STYLE.md`, or `content/WRITING_STYLE_ANALYSIS.md` in vaults that predate the onboarding template (AGENTS.md "Writing Style" points at whichever this vault uses). Read whichever exists before writing — never assume a language. If the source content is in another language, **translate it into the vault language while ingesting**. This applies to: body prose, frontmatter `title` / `summary` / `tags`, and any quoted material. Preserve verbatim: proper nouns (vendor/product/person/place names), established technical terms, code blocks, URLs, dates, wikilinks, emoji.
2. **Choose the archive path before writing anything.** File sources: `_raw/processed/YYYY-MM-DD_<originalname>.<ext>` (today's date). If that name is taken, add `-2`, `-3`, … before the extension. YT sources: the `archive_path` from Phase 0. This path, relative to `content/`, is the source reference for every note this source touches. Never write a `_raw/inbox/` path into a note: the file will not be there after this run.
3. **Source fields.** A note records its sources in `source:` (one value) or `sources:` (a list). The note templates may not show these fields; fill them yourself:
   - New note: `sources: ["<archive path>"]`.
   - Existing note with `sources:`: append the archive path.
   - Existing note with `source:`: replace it with `sources:`, the earlier value first, then the archive path.
   - Existing note with neither: add `sources: ["<archive path>"]`.

   Other values (URLs, a description such as "Call with the vendor") stay as they are.

   On every note type these fields hold where the note's content came from, never its subject: on a book note the book is the title and the `Author:` line, and `sources:` holds what you read. When a new note about a work (a book, a film, a talk) is written from a text about that work rather than from the work itself, the first line under its title says so in the vault language, for example "Notes from an article about this book, not from the book.", so that nobody reads `sources:` as the work.

   **Web research is marked where it lands.** Everything you write from a source whose frontmatter has `origin: agent-research` goes in a `> [!research]` callout, in every note, so that the agent's choice of web pages never reads as the owner's knowledge. The callout type is always the English word `research`; the title and the labels are in the vault language:

   ```markdown
   > [!research] <subject> — <"web research", vault language> YYYY-MM-DD
   > <what the source adds, in the vault language>
   > <"Sources", vault language>: [<title>](<url>) (<publication date>), [<title>](<url>)
   ```

   The date is the research date (the source's `date:`). Link only the pages the content rests on, from the source's list. A new note made only from research sources opens with one such callout under its title, saying in the vault language that the note was written from an agent's web research, not from a source the owner chose, and that each claim links its page; each claim in its body then links the page it rests on. Never take content out of a `[!research]` callout into the note's own text, in this run or when adding to a note that already holds one: only the owner removes the callout, after checking the claims. A `[!contradiction]` callout whose new claim comes from research needs nothing more: its source path (`_raw/processed/…_research-…`) already shows it.
4. **Write the main note.** New: create it in the folder from step 1, from the template step 1 names under `content/templates/`, and fill every field `schema.yml` requires for its type. Existing: merge into it, preserving all user-authored content. Fill frontmatter: `title`, `date` (today, new notes only), `tags`, `type`, the source fields from step 3, `agent-created: true` (new notes), `summary:` (one line).

   For YT-origin notes, the following YT-specific fields are appended:

   ```yaml
   source_url: "https://www.youtube.com/watch?v=<video_id>"
   video_id: "<id>"
   channel: "<channel name>"
   duration: "1h23m"
   published: 2026-04-15
   transcription: captions   # or "whisper-large-v3"
   ```

   Note body uses adaptive depth based on transcript duration:
   - `< 15 min` → summary: TL;DR, 5-10 key points, takeaways, Resources.
   - `15-45 min` → standard knowledge-note structure with sections, quotes, takeaways.
   - `> 45 min` → deep note: chapter-by-chapter breakdown with `[mm:ss]` timestamps linking to `https://youtube.com/watch?v=<id>&t=<seconds>s`.
5. **Write the new notes** from the plan the same way.
6. **Add to every existing note in the plan.** Add only what this source adds to that note, keep everything that is there, and record the archive path in its source fields (step 3).
7. **Mark contradictions, never overwrite.** When the source conflicts with a claim a note makes, keep the claim's text as it is and put a callout next to it:

   ```markdown
   > [!contradiction] <short subject>
   > <Earlier>: <the note's claim> (source: <its source, if known>)
   > <New>: <the source's claim> (source: <archive path>)
   ```

   The callout type is always the English word `contradiction`; the title and the labels (`Earlier` / `New`) are in the vault language. Never delete or rewrite the earlier claim to match the new source — only the owner decides which claim holds.
8. **Links.** The main note links to every note of the plan (new notes and the notes added to), and each of them links back to the main note. A note the source only mentions gets a link from the main note and nothing else: it is not in the plan, so it is not changed, gets no backlink and no source path. `graph.md` lists that link as incoming once the indexes are rebuilt (step 11).
9. **Move attachments.** Find image/media files referenced by the source (`.png`, `.jpg`, `.jpeg`, `.gif`, `.svg`, `.webm`, `.pdf`, etc.) that landed in `content/` root or `content/_raw/inbox/`. Move them to `content/ATTACHMENTS/`. Update any `![[filename]]` references in the new note to point to the moved location.
10. Move source:
    - File sources: `content/_raw/inbox/<file>` → the archive path chosen in step 2.
    - YT sources: archive file already lives in `content/_raw/processed/` from Phase 0 — no move needed.
    - Skips the owner confirmed (interactive runs only): `content/_raw/inbox/<file>` → `content/_raw/skipped/<file>`, adding `-2`, `-3`, … before the extension when the name is taken. No note is written from a skipped file. Batch mode moves no skip.
11. **Indexes.** After the last note of the run is written, rebuild them once, as AGENTS.md says, and do not edit `catalog.md` or `graph.md` by hand:

    ```bash
    python .claude/skills/brain-reindex/scripts/build_indexes.py
    ```

    It rewrites `catalog.md`, `graph.md` and the folder table and tag cloud of `vault-map.md` from every note, so every note this run created or changed is in them. It keeps `## Recent Changes` as it is (the section is a change log), so then add one line per note this run created or changed at the top of that section, leaving the lines below it as they are: `- YYYY-MM-DD <folder>/<Note> (<created | updated>: <what changed>)`. If the script fails (PyYAML missing: `pip install -r requirements.txt`), list it under Failures in the report and leave the indexes for `/b:reindex`.

Phase 2 is autonomous. No per-file confirmation. The plan and the cluster decisions were already settled in Phase 1.

### Phase 3 — Final Checklist

1. Re-read `vault-map.md`:
   - Does `total_notes` match the delta (old count + new notes − merges)?
   - Are all new notes present in `Recent Changes`?
2. Spot-check `catalog.md` — every new note has an entry line in its folder section.
3. **Every source path exists.** For every note this run created or changed, check that each `_raw/` path in its `source:` / `sources:` exists under `content/`, and that none points to `_raw/inbox/`. Fix any that does not before reporting; if you cannot, report it as a failure.
4. Print the final report. One block per source lists **every** note it touched:

   ```
   Ingest complete.
   - Processed: X sources (F files, Y YouTube URLs)
   - Notes:     N created, M updated
   - Contradictions marked: K
   - Attachments moved: W
   - YouTube:   captions=A, whisper=B, failed=C
   - Indexes:   rebuilt (vault-map, catalog, graph)

   <source 1> → _raw/processed/<archive name>
     Main:     [[<Main note>]] (created | updated)
     Created:  [[<New note>]]
     Updated:  [[<Existing note>]], [[<Other note>]]
     Marked:   [[<Existing note>]] — contradiction on <subject>
     Only one note changed: <why — e.g. no other note covers this subject yet>
   <source 2> → ...

   Skipped:   <file> → _raw/skipped/<file>        (if any)
   Left in the inbox, not ingested: <file> — empty | unreadable | same content as _raw/processed/<file> | web research, ingest it with its plan: /b:ingest content/_raw/inbox/<file>   (if any)

   Failures (if any):
     - <url or file> — <reason>
   Inbox now empty.
   ```

   When sources still wait in the inbox after this run, the last line is instead: `<n> ingested, <m> still in the inbox. Run /b:ingest --backlog again for the next batch.`
5. **Log the run** in the operation log, one row (a cancelled run writes none):

   ```bash
   python .claude/skills/brain-reindex/scripts/oplog.py append --op ingest --count sources=<n> --count created=<N> --count updated=<M> --count contradictions=<K> --count skipped=<S> --count remaining=<m> --count corrected=<C> --note <each note created or updated>
   ```

   Note paths are relative to `content/`, without `.md`. When `oplog.py` is missing, skip the row and say so.

   `corrected=<C>` counts the planned new notes the owner's reply changed: one it put in another folder or gave another type (both at once count once), one it added (a note split off, a subject the plan missed), one it removed (a note dropped, or merged into another planned note). A plan confirmed as it was gives `corrected=0`. A different reading (`Claims`), a new title, a change to `Add to` or `Contradicts`, a cluster option chosen from those offered, and a skip confirmed or reversed are not corrections. **Batch mode** writes no `corrected` key: nobody reviewed a plan.

   The "Only one note changed" line appears only when it applies. **In batch mode**, replace the per-source blocks with a table — `| Source | Main note | Other notes changed | Status |` — followed by the totals.

If the checklist fails, surface the discrepancy and offer to fix before reporting completion.

## Calibration

Ingest goes wrong when a source becomes one summary note and nothing else, when a large inbox is read in one go and the later sources get a line each, or when a conflict is settled by rewriting the older claim. Right: each source reaches every note it adds to, a run stays small enough to read each source end to end, and every conflict is a callout the owner decides. Web research written into a note as plain text is wrong the same way: right is a `[!research]` callout around everything it adds. A new note in a folder the owner never saw is wrong too: right is a plan that names the folder and type of every note it creates, from `schema.yml`, so the reply can move it.

## Failure Handling

| Failure | Behavior |
|---|---|
| Argument is neither `--batch`, `--backlog` (with an optional number of 1 or more right after it), a YT URL nor the path of an existing file under `content/_raw/inbox/` | Abort whole `/b:ingest` call before Phase 0; name the argument. |
| A source with `origin: agent-research` in batch mode | Leave it in the inbox; it never counts towards N; name it in the report with `/b:ingest content/_raw/inbox/<file>`. |
| A file in the inbox is empty or unreadable | Leave it in the inbox; it never counts towards N; name it in the plan and the report of every run. |
| A run stops after the plan, before writing | Nothing moved: the next run takes the same batch. |
| `yt-dlp` not found (`yt_fetch.py` exits 3: `yt-dlp not found`) | Abort whole call with install hint. |
| Video unavailable / private / removed | Skip that URL, continue rest. Final report flags it. |
| No captions AND Whisper fallback fails | Skip that URL. Final report names which step failed. |
| Captions 429 / per-language failure | `yt_fetch.py` iterates languages individually with 15s back-off retry on HTTP 429, so a rate-limited or missing language no longer aborts the whole captions step. |
| User cancels the plan | Nothing written, inbox untouched; report "nothing ingested" and any transcripts already archived. |
| Classification ambiguous | Best-guess type and folder in the plan + `#todo/classification` tag (existing fallback). |
| Archive name already taken | Add `-2`, `-3`, … before the extension; write that name into the notes. |
| A written source path does not exist at the checklist | Fix it before reporting; if impossible, list it under Failures. |
| `build_indexes.py` fails in step 11 | Do not edit the indexes by hand; list the error under Failures and tell the owner to run `/b:reindex` once it is fixed (often `pip install -r requirements.txt`). |
| Network/timeout during fetch | `yt_fetch.py` returns non-zero; skill skips that URL. |
| Phase 0 succeeds, Phase 2 fails mid-note | Transcript archive already in `_raw/processed/`; rerun targets it for completion. |

## Prerequisites

- `yt-dlp` — required for any YT URL. `pip install yt-dlp` is enough: when the `yt-dlp` executable is missing or won't start, `yt_fetch.py` runs the `yt_dlp` module with the interpreter it runs under, leaving the current folder out of the search. That covers Windows Smart App Control, which blocks pip's unsigned `yt-dlp.exe` but lets the signed `python.exe` run. To force a specific command, set `$YT_DLP_CMD` (for example `"C:\Program Files\yt-dlp\yt-dlp.exe"`; double-quote paths with spaces). It is used as given, without the start-up check.
- `ffmpeg` on PATH — required only when captions are unavailable (Whisper fallback).
- `$WHISPER_CPP_BIN` + `$WHISPER_MODEL` env vars — required only for Whisper fallback. Default model: `ggml-large-v3.bin`.

## See also

CLAUDE.md "Navigation Protocol" — read on every operation before this workflow.
`schema.yml` — the note types, their templates and the folders each lives in; `note_types.py show` prints them.
`LIMITS.md` — why the plan step exists, and what batch mode costs.
