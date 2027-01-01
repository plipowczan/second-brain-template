---
name: brain-lint
description: 'Use when user says "lint", "health check", "audit". Checks the vault for missing frontmatter, unknown types, notes outside the folders their type declares in schema.yml, broken wikilinks, orphans, stubs, inconsistent tags, TODO markers, stale content, source paths that lead nowhere and open contradictions; writes one report to `_outputs/reports/` with a next step per finding and what to fix first. Do NOT use for a look back at what changed (use `/b:review`).'
---

# LINT

## When to use

Trigger phrases: "lint", "health check", "audit". The user wants a health report for the vault.

## Workflow

1. **Run the scanners** (see Scripts). If `lint_scan.py` reports a `total` below **10** notes, tell the user it is too early for a lint — with that few notes there are no patterns to find and every finding is noise — give the count, and stop. Save no report. If `lint_scan.py` exits with an error about `schema.yml` (not valid YAML), report that error with its line and stop: until the file reads again, no type is checked, and the pre-commit hook blocks every commit.
2. Check the vault for the following classes of issues:
   1. Missing or incomplete frontmatter (no `title`, `date`, `tags`, or `type`).
   2. Broken wikilinks (cross-reference `content/_indexes/graph.md` against actual files).
   3. Orphan notes (no incoming wikilinks).
   4. Stub notes (very short body, mostly empty sections).
   5. Inconsistent tags (typos, near-duplicates like `book` vs `books`).
   6. Outstanding TODO markers (`#todo`, `#todo/replace`, `#todo/complete`).
   7. Missing `summary:` field in frontmatter.
   8. Notes that should logically link to one another but do not (semantic neighbors absent from `graph.md`).
   9. Stale content (notes with `date:` older than 1 year and no `agent-reviewed:` within the last year).
   10. Type compliance — every note's `type:` is a type `schema.yml` declares, and the note has that type's `required` fields (`bad_type`, `schema_violation`). The scanner reads the types through `note_types.py`; with a declaration (`format: 2`) an unknown type comes with `closest=`, the declared type it most likely means.
   11. **Warning:** source paths that lead nowhere — a `_raw/` path in `source:` / `sources:` that does not exist (`missing_source_file`).
   12. **Warning:** open contradictions — notes carrying a `> [!contradiction]` callout the owner has not resolved (`contradiction`).
   13. **Warning:** notes outside their type's folders (`outside_type_folder`) — a note of a type that declares folders in `schema.yml`, lying in a topic outside all of them. Lint never moves a note.
   14. Frontmatter that does not read as YAML (`invalid_yaml`) — the index builder and other tools lose the whole header, although the note looks fine. So does one whose aliases repeat more than 10,000 values: no script here loads it, because loading it could take hours.
   15. A frontmatter key written twice (`duplicate_key`) — some tools take the last value without a word, others reject the header.
   16. A note named `index.md` or `log.md` (`reserved_name`) — OKF keeps these names for a folder's list of contents and its history of changes, so an OKF reader never takes the file for a note. A file that has the OKF layout gives no finding, and `_outputs/log.md`, the template's own log, is never scanned.
   17. A `---` line of the frontmatter that other tools read differently (`frontmatter_end`) — a first line with anything after its `---` (`--- `, `----`, `--- # draft`), which a reader that follows OKF does not take for the start: for such a reader the note has no type and no mark such as `publish: false`. Or an indented `---` outside a `|` or `>` block or a quoted value, most likely an end typed with a space in front: YAML, and with it the index builder, reads it as part of the value above it, so `publish: false` turns into `false ---`. Or a closing line with something after its `---` (`--- `, `----`), which a reader that follows OKF does not take for the end. `/b:export --okf` keeps such a note at home.
   18. A value that holds itself through an alias (`alias_loop`), such as `rel: &x [*x]` — PyYAML and the index builder read it, but it cannot be written out again, so `/b:export --okf` keeps the note at home.
   19. A note that is not UTF-8 (`unreadable`), such as one saved in a Windows code page or in UTF-16 — no script here can read it. It counts in `total` and is in no other class, because nothing in it was checked. Links to it work; the links in it are not known, so a note that only it links to shows up as an orphan.
3. **Write the report** to `content/_outputs/reports/YYYY-MM-DD_health-report.md` in the shape below:
   - **Every finding names the note and the next step** — the edit to make or the skill to run. For example:
     - `[[Note]] — no summary: add a one-line summary:`
     - `[[Note]] — stub (120 chars): run /b:enhance [[Note]]`
     - `[[Note]] — source _raw/inbox/talk.md is gone: replace it with _raw/processed/2026-07-02_talk.md`
     - `[[Note]] — 2 open contradictions: decide which claim holds, then remove the callout`
     - `[[Note]] — unknown type recipe-notes: did you mean recipe-note? Otherwise declare recipe-notes in schema.yml` (with `closest=`), or `[[Note]] — unknown type zzz: use a type declared in schema.yml, or declare it there` (without)
     - `[[Note]] — frontmatter does not read as YAML, line 3 (mapping values are not allowed here): put the value in quotes`
     - `[[Note]] — line 12: aliases (*x) that repeat more than 10000 values, so the frontmatter is not read: write out the values you need and delete the rest`
     - `[[Note]] — type is written twice, lines 4 and 6: keep the right one, delete the other`
     - `[[Note]] — line 4 is an indented --- outside a | or > block or a quoted value: delete the space in front if the frontmatter ends there; if the line belongs to a value, put that value under | or in quotes`
     - `[[Note]] — the closing line 6 is not exactly ---: delete what follows the ---`
     - `[[Note]] — the first line is not exactly ---: delete what follows the ---, or put text above the line if it is a rule and no frontmatter`
     - `[[Note]] — the value that starts on line 3 holds itself through an alias: write it out in full, or let the alias (*x) point at a value it is not part of`
     - `[[Note]] — not UTF-8, first at line 8: save the file as UTF-8, then run /b:reindex`. Convert it yourself only when the owner names the encoding; a wrong guess garbles letters without an error.
     - `content/AI/log.md — a note under a name OKF reserves (has frontmatter): rename it with /b:refactor; if it is meant to be a log, give it the OKF layout: no frontmatter, entries under ## YYYY-MM-DD, newest first`. For `index.md` the layout is a list of `[title](path)` links under a heading, with frontmatter only in `content/index.md`.
   - **Placement warnings are grouped**, one line per type and folder, never one line per note: `tool in BOOKS/ — 12 notes in AI, DEV (accepted: TOOLS), e.g. [[A]], [[B]], [[C]]: move them with /b:refactor, or add BOOKS to folders: of tool in schema.yml`. A folder of the owner's own is one line and one edit, however many notes it holds.
   - **Without a declaration**, when the scanner's `types.source` is not `declaration`, add one line under Warnings: `Placement not checked: schema.yml has no declaration of where each type lives. Run python .claude/skills/brain-lint/scripts/note_types.py init to see one built from this vault, and --write to keep it.` When the source is `builtin-no-pyyaml`, say instead that PyYAML is missing, so `schema.yml` was not read and only the built-in types were accepted: install it with `pip install -r requirements.txt`.
   - **Classes that did not run.** When the scanner's `not_checked` is not empty, add one line under Issues: `Not checked: <classes> — PyYAML is missing, install it with pip install -r requirements.txt`. Never count them as clean.
   - **Problems in the declaration** (`types.problems`: a template that does not exist, a folder that is not a path inside a topic, an unknown key) go under Issues, each with the line of `schema.yml` to fix.
   - **Issues and warnings apart.** The classes the scanner names in `warnings` go under a **Warnings** heading: they never block a commit and need no immediate fix. Everything else goes under **Issues**.
   - **Missing source paths:** with `fix=`, give that path as the replacement; with `candidates=`, list them and ask the owner to pick the right one; with neither, the file is gone — say so, and suggest finding the source again or replacing the path with a description.
   - **End with "Fix first"**: up to five items, ordered by what the fix unblocks:
     1. findings that hide a note from other checks and tools — a file that is not UTF-8, missing frontmatter, frontmatter that does not read as YAML, whose `---` lines other tools read differently or that holds a value in itself, unknown type, schema violation;
     2. single fixes that clear many findings at once — one tag rename used across many notes, one moved file cited by many notes, a batch of source paths that all have a `fix=`, one folder added to a type's `folders:`;
     3. findings that concern one note.
   - **A clean report** — no issues and no warnings — says that this means the vault is in order (frontmatter, links, indexes, source paths, places), not that its content is true, and points to `LIMITS.md`.
4. Print to the user the closing message below. Before telling the user the vault is in good shape, read `LIMITS.md` (repository root) and keep "in order" apart from "true"; if the file is missing, say so.

## Report shape

```
# Health report <YYYY-MM-DD>

<total> notes. Types from: <types.source>.

## Issues
### <class> (<count>)
- [[Note]] — <finding>: <next step>
<the "Not checked" line, when not_checked is not empty>

## Warnings
### <class> (<count>)
- [[Note]] — <finding>: <next step>
### outside_type_folder (<count>)
- <type> in <folder>/ — <n> notes in <topics> (accepted: <folders>), e.g. [[A]], [[B]], [[C]]: <move with /b:refactor, or add <folder> to folders: of <type> in schema.yml>
<the "Placement not checked" line, without a declaration>

## Fix first
1. <fix> (clears <n> findings)
```

## Closing message

```
Lint: <total> notes, <issues> issues, <warnings> warnings — <path of the report>
Issues: <class> <count>, …
Warnings: <class> <count>, …
Fix first:
1. <fix>
```

## Calibration

Lint goes wrong when it lists a hundred notes one by one where one folder or one tag explains them all, when it treats a warning as a reason to block or to move notes, or when it reads "no findings" as "the notes are true". Right: one line per cause with its count, the next step on every line, placement findings grouped by type and folder, and "in order" kept apart from "true".

## Scripts

Run the canonical scanners from the vault root instead of ad-hoc greps (all emit JSON, UTF-8 safe):

- `python .claude/skills/brain-lint/scripts/lint_scan.py` — classes 1, 4, 6, 9, 10 (frontmatter, stub, TODO, stale, type/schema) + `title_filename_mismatch`, classes 14 (`invalid_yaml`, as `<path> (line=…, problem=…)`), 15 (`duplicate_key`, as `<path> (key=…, lines=4|6)`), 16 (`reserved_name`, as `<path> (layout=<what differs>)`), 17 (`frontmatter_end`, as `<path> (line=…, problem=…)`, one finding per line), 18 (`alias_loop`, as `<path> (line=…)`, one per note) and 19 (`unreadable`, as `<path> (line=…, problem=not UTF-8)`), and the warning classes 11 (`missing_source_file`, with `fix=` or `candidates=` for inbox paths that ingest has archived), 12 (`contradiction`, with the number of callouts per note) and 13 (`outside_type_folder`, as `<path> (type=…, folder=…, accepted=…)`). Its JSON has `total`, `issues`, `counts`, `warnings` (the list of advisory class names), `not_checked` (the classes this run could not check) and `types` (`source` and `problems` of the declaration).
- `python .claude/skills/brain-lint/scripts/lint_links.py` — classes 2, 3 (broken wikilinks + orphans). Resolves aliases (`[[Note|alias]]`, table-escaped `[[Note\|alias]]`), anchors (`#…`), path links, `templates/`, and asset embeds (png/pdf/jpg/webm/gif/svg/webp/ATTACHMENTS). A path into `_raw/`, `_outputs/` or `_indexes/` names a file there, also when a note has its name: it is broken when there is no such file.
- `python .claude/skills/brain-lint/scripts/note_types.py show` — the declared types, their templates and the folders each accepts, when a finding needs them; `note_types.py init` builds a declaration from the vault as it is (printed; written to `schema.yml` only with `--write`).

Feed their JSON into the report. Classes 5 (tag near-dupes) and 8 (missing semantic links) still need human judgment. Note: `lint_links.py` reports *raw* broken links — triage into asset-embeds / prose examples / skill-refs / genuinely-missing before quoting a headline number.

## See also

CLAUDE.md "Navigation Protocol" — read on every operation before this workflow.
`schema.yml` — the note types, their required fields, templates and folders.
`LIMITS.md` — what a clean lint does not tell you.
