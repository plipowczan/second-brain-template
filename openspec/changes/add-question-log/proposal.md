# Proposal

## Why

To improve a base, its owner has to know what happens in it, and today the base cannot
say. The operation log (`content/_outputs/log.md`) holds a row only for runs that wrote,
moved or retired notes. A question asked with `/b:qa`, a one-line lookup and a
`--no-save` question asked from another tool leave no trace in the base. So nobody can
say how many questions end in a gap, or how many of those gaps are false. A measurement
on a base of about 500 notes found a false statement about the notes in 18 of 64
`/b:qa` answers, mostly "the notes do not cover this" when a note did.

Cost and reading are recorded, but outside the base. Claude Code keeps a trace of every
session on the owner's computer, with each tool call, the token counts, the model and
the times. The traces sit in one folder per base path, they stay on that computer, and
Claude Code deletes them after 30 days by default. No script in the template reads them.
So these questions have no answer today: what an operation costs and how long it takes,
how that changes, and which notes are read most and which are never read.
(PL-998, maintainer's decision of 2026-12-07.)

## What Changes

- **A question log.** Every `/b:qa` question adds one row to a new file,
  `content/_outputs/questions.md`, whether the answer is saved, a one-line lookup or
  asked with `--no-save`. The row holds the time and four counts: notes cited, gaps
  stated, false gaps and saved or not. It holds no question text, no answer text and no
  paths. It is written by the operation-log script (`oplog.py`) with the same rules: the
  file is only appended to and merges by union. The operation log keeps recording only
  runs that changed notes.
- **`--no-save` means "no answer file".** The question row is still written, because it
  holds counts, not the answer. A run that cannot write (another tool calling `/b:qa`
  with read-only tools and no shell) ends its output with the row's counts on one fixed
  line, so the caller can add the row with the same script.
- **A session digest.** A new read-only script,
  `brain-review/scripts/session_digest.py`, finds this base's Claude Code traces on this
  computer. That covers the base's path, its git worktrees and any earlier path the
  owner names. For a period it reports the sessions, the runs per command or skill, the
  input and output tokens and the time. It reports cost only where the trace records it.
  It also lists the notes read most and the notes not read in the sessions it found.
  It writes nothing and sends nothing. It says what it could not find: no traces, traces
  that start after the period begins, traces of other tools.
- **`/b:review` shows the new numbers** for its period, as material without
  conclusions. They are the questions asked, gaps and false gaps; ingest-plan corrections
  when ingest rows carry them; and the digest's cost, time and reading. The three moves
  keep their priority.
- **`ENVIRONMENTS.md` says where the traces are,** how long Claude Code keeps them and
  which setting changes that. It also names OpenTelemetry export as an option for
  advanced users. The template does not switch it on.

Nothing here is **BREAKING**. Bases without the new file or without traces report as
before, and say what is missing.

## Capabilities

### New Capabilities

- `question-log`: the row each question adds, its counts-only content, the fixed line for
  a caller that cannot write, and the file's creation, merging and exclusion from indexes
  and exports.
- `session-digest`: finding this base's traces, the period table, what the digest
  never reads or prints, and how it reports traces that are missing or partly deleted.

### Modified Capabilities

- `answer-capture`: `--no-save` and a one-line lookup write no answer file but still add
  the question-log row.
- `periodic-review`: the review reads the question log and the session digest, and the
  report gains a section on how the base was used.

`operation-log` is not modified. Its requirements cover `log.md`, and the question log
gets its own spec. Two parallel changes modify `operation-log`: gap research (PL-996)
and note-type homes (PL-997).

## Impact

- **Skills (owned, reach instances through `/b:upgrade`):** `brain-qa` (`SKILL.md`: one
  step that logs the question; the description's "`--no-save` answers without writing"),
  `brain-reindex/scripts/oplog.py` (`--log questions`) and its tests, `brain-review`
  (`SKILL.md`, `review_data.py`, the new `session_digest.py`, tests). The `/b:qa`
  command file says "answer without writing" and gets the same wording.
- **Also owned:** `.gitattributes` (union merge for `questions.md`), `ENVIRONMENTS.md`,
  `CHANGELOG.md`, and the Codex stubs (`dev/build_codex_files.py`).
- **Not changed:** `schema.yml`, note templates, `log.md` and its spec, `brain-gaps`.
- **Dependencies:** none new; standard library only, Python 3.11 compatible.
- **Order:** the digest can land first. The question log and the `brain-qa` step land
  after gap research (PL-996) is merged, because the `false_gaps` count comes from its
  gap check.
- **Instances:** nothing until their owner upgrades. The question log starts with the
  first question after the upgrade. The digest reads traces already on the computer,
  back to Claude Code's retention limit.
