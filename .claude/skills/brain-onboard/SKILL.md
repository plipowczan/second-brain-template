---
name: brain-onboard
description: 'Use when starting a fresh knowledge base from this template, or when the user says "onboard", "set up my KB", "initialize", "rozpocznij". Interviews the owner and personalizes the brain: renders CLAUDE.md, AGENTS.md and WRITING_STYLE.md, writes the note types with their templates and folders into schema.yml, scaffolds topic folders and builds the indexes. Do NOT use for pulling a newer template release into a base (use `/b:upgrade`).'
---

# ONBOARD

## When to use

A fresh clone of the KB template. Detect by the presence of `CLAUDE.template.md`
in the repo root.

**Stop first if `CLAUDE.local.md` exists in the repo root.** Only the template's own
source checkout has that file, and onboarding would turn the source into a knowledge
base (it deletes the templates and the template-development files). Change nothing, and
tell the user this checkout looks like the template source: to try onboarding, clone it
to a scratch folder first (`git clone . ../kb-onboard-test`) and run `/b:onboard` there. If `CLAUDE.template.md` is absent, the vault is already
initialized — report "already initialized" and offer to **reconfigure** by
re-running the interview from the saved `.kb-onboard.json` (Phase 4), rather than
clobbering existing files.

## Workflow

Four phases. Phase 1 interviews (one question at a time). Phases 2–4 run with the
collected answers.

### Phase 1 — Interview (use AskUserQuestion, ONE question at a time)

Collect, in order:
1. **KB name** and **owner** (free text).
2. **Primary language** (e.g. English / Polish / other).
3. **Topics/domains** — the top-level subject folders (e.g. `AI`, `BUSINESS`,
   `HEALTH`). Capture a short list.
4. **Note types** in use. Run `python .claude/skills/brain-lint/scripts/note_types.py show`
   and show the template's declaration as one table:

   ```
   | type | template → folder inside a topic | required fields |
   |------|----------------------------------|-----------------|
   | knowledge-note | knowledge_note_info.md → KNOWLEDGE/INFO, knowledge_note_how_to.md → KNOWLEDGE/HOWTO | title, date, type, tags, summary |
   | answer-note | — (saved in _outputs/answers/) | title, date, type, summary |
   ```

   The owner may remove types, change or clear a type's folders (no folder: its notes
   may live anywhere in a topic), and add types of their own. For each own type ask
   for one name, a template from `content/templates/` or none, and a folder inside a
   topic or none; it gets `required: [title, date, type]`, the fields every note ingest
   writes already has.
5. **Voice**: person (first-person vs neutral) and formality (e.g. "direct and
   practical"); and whether to keep the **emoji-in-headings** convention (yes/no).
6. **Main branch** name (default `main`).

### Phase 2 — Prereq check (non-blocking)

Probe and print a ✅/⚠️ table:
- `python --version` (required for reindex/lint/render).
- `yt-dlp --version`, and when that fails `python -m yt_dlp --version` (optional — only
  for YouTube ingest; either one passing is ✅, because `yt_fetch.py` falls back to the
  module when the executable is missing or blocked).
- `ffmpeg -version` (optional — Whisper fallback).
Warn on missing; do not abort.

### Phase 3 — Scaffold (deterministic)

1. **Build the values file** `.kb-onboard.json` at the repo root from the answers.
   Map answers to the canonical variables:
   - `KB_NAME`, `KB_OWNER`, `PRIMARY_LANGUAGE`, `MAIN_BRANCH`, `VOICE_PERSON`,
     `VOICE_FORMALITY` — direct strings.
   - `emoji_headings` — boolean from the emoji answer.
   - `TOPIC_TABLE` — pre-render the topic rows as markdown table lines, one per
     topic, in the exact form:
     `| `/content/TOPIC/` | <one-line purpose> | Yes |`
     (newline-separated; this whole block becomes the value of `TOPIC_TABLE`).

2. **Render the three brain files** with `render.py`:
   ```bash
   python .claude/skills/brain-onboard/scripts/render.py --template CLAUDE.template.md \
         --values .kb-onboard.json --out CLAUDE.md
   python .claude/skills/brain-onboard/scripts/render.py --template AGENTS.template.md \
         --values .kb-onboard.json --out AGENTS.md
   python .claude/skills/brain-onboard/scripts/render.py --template content/WRITING_STYLE.template.md \
         --values .kb-onboard.json --out content/WRITING_STYLE.md
   ```
   If any render exits non-zero, STOP and show the error (a missing value means an
   interview answer wasn't captured) — fix the values and re-render. Do not delete
   the templates until all three renders succeed.

3. **Write the template stamp** once all renders succeed, while the templates still
   exist (the stamp records their hashes):
   ```bash
   python .claude/skills/brain-upgrade/scripts/upgrade.py stamp
   ```
   It writes `.kb-template.json`: the template version from `.kb-manifest.json`, the
   hashes of the template files as shipped, and the commit only when this clone sits on
   the release tag. `/b:upgrade` needs it later to tell template files from the
   owner's edits.

4. **Delete the templates and the template-development files:**
   `CLAUDE.template.md`, `AGENTS.template.md`, `content/WRITING_STYLE.template.md`, then
   every author-class file listed in `.kb-manifest.json` (`openspec/`, `dev/`,
   `CONTRIBUTING.md`):
   ```bash
   python .claude/skills/brain-upgrade/scripts/upgrade.py prune-author
   ```

5. **Create the topic folders** from the answers under `content/` (e.g.
   `content/AI/`, `content/BUSINESS/`), each with a `.gitkeep` so it is tracked.

6. **Offer to delete the example** `content/REFERENCE/` folder and the sample
   `content/_raw/inbox/sample-source.md` (ask: keep as a tutorial, or remove). Act
   on the answer.

7. **Write the note types into `schema.yml` and prune the templates** (after the
   stamp, which records the files as the template shipped them):
   - Edit `schema.yml` to the answers of question 4: remove the dropped types, add the
     owner's own types, change or clear `templates:` folders and `folders:`. Keep
     `format: 2` and the header comment. An own type with no template and a folder
     reads `recipe-note:` / `required: [title, date, type]` / `folders: [RECIPES]`.
   - Delete every file in `content/templates/` that no declared type names (e.g.
     `book.md` when `book-note` was dropped), and name no deleted template in
     `schema.yml`.
   - Run `python .claude/skills/brain-lint/scripts/note_types.py show` and fix every
     entry of its `problems` before going on. `schema.yml` is the base's one list of
     types: write no `NOTE_TYPES` anywhere.

8. **Rebuild the indexes** so they match the new structure (run from the repo
   root — the script resolves `content/` relative to the current directory):
   `python .claude/skills/brain-reindex/scripts/build_indexes.py`.

### Phase 4 — Handoff

Print a short "what now":
- Drop a file in `content/_raw/inbox/` then run `/b:ingest`.
- Ask a question with `/b:qa`.
- Run `/b:lint` for a health check.
- Run `/b:upgrade` later to pull new template releases (it reads `.kb-template.json`).
- Your note types, their templates and where each lives inside a topic are in
  `schema.yml`; edit it there, and `/b:lint` warns about a note outside its type's
  folders.
- If the base will live on GitHub: allow the weekly `kb-maintain` workflow to open its
  index-refresh pull request, once, in **Settings → Actions → General → Workflow
  permissions → Allow GitHub Actions to create and approve pull requests**. It is off
  by default; without it the workflow pushes the branch `kb-maintenance/reindex` and
  its run summary says how to open the pull request by hand.
Summarize the created topic folders and the personalized files in this closing message:

```
<KB name> is set up.
Topics: content/<TOPIC>/, …
Note types (schema.yml): <type> → <folder>, …
Personalized: CLAUDE.md, AGENTS.md, content/WRITING_STYLE.md
Next: drop a file in content/_raw/inbox/ and run /b:ingest.
```

Commit `.kb-onboard.json`, `.kb-template.json` and `schema.yml` with the rest: they
travel with the base.

## Calibration

Onboarding goes wrong when it asks everything at once, when it keeps a second list of
types next to `schema.yml`, or when a declared template no longer exists after the
pruning. Right: one question at a time, every type with its template and folder in
`schema.yml` alone, and `note_types.py show` reporting no problem before the handoff.

## Idempotence

`.kb-onboard.json` is the saved answer set. On a re-run when `CLAUDE.template.md`
is gone, offer **reconfigure**: re-read `.kb-onboard.json`, let the user adjust
answers, and re-render — but warn before overwriting an existing `CLAUDE.md`,
`AGENTS.md`, or `content/WRITING_STYLE.md`. Reconfigure leaves `schema.yml` alone: note
types are edited there. An older base may still have `NOTE_TYPES` in its
`.kb-onboard.json`; only a base without a declaration reads it.
