---
name: brain-curate
description: 'Use when the user says "curate", "prune", "cleanup the vault", "retire stale notes", "wyczyść bazę". Scores notes for staleness, isolation, dead links and duplication, writes a triage report and, on confirmation, retires notes to `_graveyard/`, merges or refreshes them and writes one row to the operation log. Do NOT use for a check that changes nothing (use `/b:lint`) or for notes the user wants renamed, moved or merged (use `/b:refactor`).'
---

# CURATE

## When to use

Trigger phrases: "curate", "prune", "cleanup", "retire stale notes", "wyczyść bazę".
The user wants a hygiene sweep that proposes (and, on confirmation, executes)
reversible retirement of stale/unused content. Recommended cadence: quarterly.

`/b:lint` diagnoses; `/b:curate` treats. This skill is action-oriented but every
mutation is gated on explicit user confirmation. Nothing is ever `git rm`'d.

## Workflow

### Phase 1 — Gather (read-only)

1. Read `content/_indexes/vault-map.md`, `catalog.md`, `graph.md` (Navigation
   Protocol — never grep all of `content/`). If any index is missing/stale, run
   `/b:reindex` first.
2. For each note collect: frontmatter `date` and `agent-reviewed`; git last-touched
   date via `git log -1 --format=%cs -- <path>`. Use the most recent of these as
   the "last touched" date.
3. Parse graph edges with `curate_score.parse_graph(open("content/_indexes/graph.md").read())` to get
   per-note (in_edges, out_edges).

### Phase 2 — Score

For every note compute `age_days = curate_score.days_since(last_touched, today)`
then `score, reasons = curate_score.score_note(age_days, in_edges, out_edges, dead_link)`.

- `dead_link` starts False. Only run live checks on the **flagged subset** — notes
  that already have age_points>0 or isolation_points>0, prioritising `tool` notes.
  For those, extract the repo URL from `source:` or `sources:` (a list; take the URL
  entries) and run
  `python .claude/skills/brain-curate/scripts/curate_links.py <url> ...`. A `"dead"`
  result sets `dead_link=True`; `"unverified"` leaves it False and is noted as
  `unverified` in the report (never auto-flag on a network error).
- Detect duplication/superseded: if a newer `compiled-note` (or newer note with the
  same topic per catalog summaries) covers the same ground, set `has_superseder=True`
  for the older note.
- `action = curate_score.recommend_action(score, dead_link, has_superseder)`.

### Phase 3 — Triage report

Write `content/_outputs/reports/YYYY-MM-DD_curate.md`. Group candidates by
recommended action (`archive`, `merge`, `refresh`, `keep`). For each: note path,
score, signals fired (`reasons`), recommended action, one-line rationale, and any
`unverified` flags. Print summary counts per action to the user. This report is
the dry-run; produce it before any mutation.

### Phase 4 — Execute (only after explicit user confirmation)

Present the grouped candidates and ask the user to confirm which actions to run.
Then, per confirmed note:

- **archive** → first the links, then the file (see below).
- **merge** → delegate to `/b:refactor` (merge into the superseding note; it repairs
  wikilinks).
- **refresh** → delegate to `/b:enhance` (re-verify and update the note in place).
- **keep** → no action.

To **archive** a note, here `AI/Old`, keep this order. Once the file is in `_graveyard/`, a link
to it leads to another note with the same name, when there is one. `relink` then finds nothing to
change and ends with code 0, and `/b:lint` does not report the link.

1. **Change the links that lead to the note.**
   - Another note takes its place:
     `python .claude/skills/brain-refactor/scripts/refactor.py relink --old "AI/Old" --new "<that note>"`.
     Always give the path below `content/`, or `./Old` for a note in `content/` itself. When it
     refuses, leave the note where it is and follow "When the script refuses" in `/b:refactor`.
   - No note does: list the links with
     `python .claude/skills/brain-refactor/scripts/refactor.py links --old "AI/Old"`,
     and put the text of each one in its place, `it` for `[[AI/Old|it]]` and `Old` for `[[Old]]`,
     in a frontmatter too. Change only the links in the list: others with the same name lead to
     another note.
2. **Check.** The same `links` command must print `{"links": {}}`. Until then, and when it refuses
   because a note cannot be read, the file stays. Do not check in `graph.md`: it shows no link in a
   frontmatter and none of a note that is not UTF-8.
3. **Move the file** to `content/_graveyard/`, preserving its folder name as a prefix if needed
   to avoid collisions; preserve all frontmatter and add `archived: YYYY-MM-DD` and
   `archived-reason: "<reasons joined>"`.

With several notes, do step 1 for all of them, then steps 2 and 3 for each.

After mutations, update all three indexes per CLAUDE.md auto-update rules (remove
archived notes from counts, catalog entries, graph nodes/edges). Optionally run
`npx quartz build` to confirm the build still succeeds.

Then **log the run** in the operation log, one row for everything this run did,
including the merges and refreshes it handed to `/b:refactor` and `/b:enhance` (they
write no row of their own when curate runs them):

```bash
python .claude/skills/brain-reindex/scripts/oplog.py append --op curate --count archived=N --count merged=N --count refreshed=N --note <each note archived, merged or refreshed>
```

Note paths are relative to `content/`, without `.md`; an archived note by the path it
had before the move. Write no row when the owner confirmed nothing. When `oplog.py` is
missing, skip the row and say so.

## Safety

- Mutation is gated on explicit confirmation. Default is the dry-run report.
- Reversible: retirement = move to `_graveyard/` (build-excluded). Restore with
  `/b:refactor`, which moves the file back to its topic folder and keeps the links to another
  note with that name. The links changed in step 1 are not changed back.
- Network errors / blocked status codes are `unverified`, never `dead`.
- Never modify `.obsidian/`, the `quartz/` engine dir, or `.github/`.

## Calibration

Curate goes wrong when a file is moved before its links are changed, and when a quiet note is
taken for a stale one: old and without links is a reason to look at a note, not proof that it is
wrong. Right: the report says why, the owner confirmed each note, and `links` found none to it
before its file moved.

## Closing message

```
Curated: <n> archived · <n> merged · <n> refreshed · <n> kept
Links: <n> notes repaired · <n> links turned into text
Not done: <note: the reason, or "-">
Indexes: rebuilt · Report: content/_outputs/reports/<YYYY-MM-DD>_curate.md
```

When the owner confirmed nothing: `Report only, nothing changed: <path of the report>`.

## See also

- CLAUDE.md "Navigation Protocol" — read on every operation before this workflow.
- `/b:reindex` — rebuilds indexes if missing or stale. Run before curate if needed.
- `/b:lint` — passive diagnosis. `/b:refactor` — merge + wikilink repair. `/b:enhance` — refresh.
