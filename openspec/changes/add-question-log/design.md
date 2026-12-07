# Design

## Context

See `proposal.md` for the reasons. The scope comes from the maintainer's brief for PL-998
(2026-12-07). It set the direction: a question log plus a digest of session traces. It
left four decisions on the question log to this design: where it lives, whether a row
holds paths, what `--no-save` means, and who writes the row for a caller that cannot
write. It also asked for three more things: a decision on Codex sessions, the facts
about Claude Code's own metrics export and trace retention, taken from its
documentation, and a change that only measures. Facts checked on 2026-12-07 at
`acf53bc` (0.5.1):

- **Operation log.** `oplog.py append` writes one row
  `| time | op | key=N … | paths |` to `content/_outputs/log.md`. It accepts only
  `key=N` tokens (`[a-z_]+`), at most ten paths, and masks private terms in paths. It
  creates the file with a fixed header, and after that it only appends. `oplog.py read`
  prints the rows as JSON, sorted by time. `.gitattributes` merges `log.md` and
  `metrics.md` by union. The spec allows a row only after a run that wrote, moved or
  retired a note, and says "a run that wrote nothing SHALL append no row".
- **`brain-qa`.** `/b:qa` includes `SKILL.md` in full on every question. Step 8 decides
  whether to save: `--no-save` or a one-line lookup writes nothing, and anything else is
  saved with `gaps:` (step 9). Step 10 offers the follow-ups. `answer-capture` says that
  `--no-save` writes no file, and its scenario says "no file is written under
  `content/`".
- **`/b:review`.** `review_data.py` reads the log through `oplog.py read` and sums every
  `key=N` per operation (`log.by_op`). It reads the saved answers with their `gaps:`.
  It runs other scripts as subprocesses and lists a missing one under `unavailable`.
  The report has seven sections in a fixed order.
- **Session traces,** checked on the traces of a demo base. Each session is one JSON-lines
  file. Its records carry `type`, `timestamp`, `sessionId`, `cwd` and `entrypoint`. The
  entrypoint values seen were the CLI, the desktop app and the Python SDK. An assistant
  record carries `message.id`, `message.model` and `message.usage`: input, output,
  cache-read and cache-creation tokens. One API response is written as one line per
  content block, and every one of those lines repeats the same `usage`. A slash command
  appears as `<command-name>` in a user record. A skill appears as a `Skill` tool call,
  and many records name it as an attribution. Some records, written by newer versions
  only, carry a session cost total. The folder of a base is named after its path, with
  every character other than a letter or a digit written as `-`. That naming is **not
  documented**. It is lossy: two paths can map to one name.
- **Confirmed in task 1.3, on traces of other projects on the same computer** (structure
  only, no content). Subagent transcripts sit under `<session>/subagents/`, as
  <https://code.claude.com/docs/en/claude-directory> says. The demo traces held none.
  - A subagent record carries the parent's `sessionId`, and its user records carry the
    `promptId` of the parent turn that started it. Prompts and tool results carry
    `promptId` in the main file too; assistant records do not.
  - Besides `cli` and `claude-desktop`, the entrypoints seen were `sdk-cli` and `sdk-py`.
    The digest treats an entrypoint starting with `sdk-` as headless. The trial (6.1)
    found that a `claude -p` started from inside another session (a tool's shell in the
    desktop app) inherits that session's entrypoint, here `claude-desktop`, with
    `entrypointInherited: true`; its prompts carry `turnOrigin: "sdk"`. A desktop session
    whose first message the app sent through the SDK (a session started from another
    session) also has an `sdk` prompt, but no inherited entrypoint, and typed turns
    follow. So a session is headless when its entrypoint is `sdk-*`, or when it is
    inherited and a prompt has `turnOrigin: "sdk"`. Checked on every trace folder of this
    repository and the demo base: no interactive session meets the second condition.
  - The session cost is a `cost-state` record with a running `totalCostUSD` that never
    decreases. It has no timestamp.
- **Parallel changes,** as their branches stood on 2026-12-07, both not yet merged.
  - Gap research (PL-996, implemented) adds a step 8 to `brain-qa` that checks every gap
    before the answer states it, and counts the gaps it found answered, whether or not
    the answer is saved. A saved answer records that count as `false-gaps:` (its D13).
    Saving moves to steps 9 and 10, and the follow-up offers to step 11.
  - In `operation-log`, PL-996 modifies "Skills that write or move notes append one row
    per run". In `answer-capture`, it adds the `false-gaps:` requirement and modifies the
    follow-up offers and the gap listing.
  - Note-type homes (PL-997, design only) adds `operation-log` requirements: an `ingest`
    row carries `corrected=N` after a plan the owner replied to, and no `corrected` key
    in batch mode.
  - Neither touches the `answer-capture` requirements this change modifies.

## Goals / Non-Goals

**Goals:**

- One row per question, in every way a question is asked: saved, one-line lookup,
  `--no-save`, through the command or the skill, in Claude Code or in Codex.
- Nothing in the base that could rebuild a question or an answer.
- Cost, time and reading read from traces already on the computer, with no new
  recording, no service and no network.
- Each number says what it could not see.

**Non-Goals:**

- Any change of behaviour driven by the numbers: no research started by a gap, no
  move in `/b:review` chosen from them.
- Rows for lint, `/b:gaps` or research. The brief asked for questions only.
- Reading Codex sessions (D10).
- Cost computed from a price table (D8).
- Setting up OpenTelemetry for an instance (D11).

## Decisions

### D1. The question log is its own file, written by `oplog.py` *(brief 1, "where")*

Rows go to `content/_outputs/questions.md`. They are written by `oplog.py append --log
questions --op qa …`, in the same row format, with the same append-only write, the same
masking and the same reader (`oplog.py read --log questions`). The file has its own
header, "# Question log", is merged by union and is skipped by the indexes, lint and
`/b:export --public` with the rest of `_outputs/`. The spec is a new capability,
`question-log`.

Why not the operation log:

- The operation log means "what changed in the base". A base asked ten questions a day
  would bury its few change rows under question rows.
- Putting questions there rewrites the rule "a run that wrote nothing appends no row".
  Gap research (PL-996) and note-type homes (PL-997) both modify `operation-log` in
  parallel. A third change to the same requirement would make three changes collide in
  one spec. With its own file, `operation-log` is left untouched.
- The owner can delete or ignore the question log without losing the record of changes.

*Rejected:* rows in `log.md` with `--op qa` (above). The `gaps:` frontmatter of saved
answers alone covers only saved answers, which is the gap this change exists to close.

### D2. A row holds counts, never paths *(brief 1, "paths or a count")*

`| 2026-12-07 10:31 | qa | notes=3 gaps=1 false_gaps=1 saved=1 | - |`

- `notes`: the number of distinct notes the answer cites.
- `gaps`: the gaps the answer states. When the answer is saved, this equals its `gaps:`.
- `false_gaps`: the gaps that PL-996's gap check found answered in the notes and removed
  in this run. For a saved answer it equals the answer's `false-gaps:`. Unlike that
  field, the row also has it for answers that are not saved.
- `saved`: `1` when an answer file was written, else `0`.

For the question log, `oplog.py` refuses `--note` and any key other than these four, and
appends nothing. The keys are written in this order.

Why counts only: the cited paths and the time would show what the owner asked about,
note by note. The answers to "read most" and "never read" come from the digest (D8),
which sees every read, not only the cited notes, and in every operation, not only `/b:qa`.

*Rejected:* up to ten masked paths per row, as the operation log does. It would keep
"most cited" across computers and after the traces expire, but it records the topic of
each question. *Rejected:* the saved answer's path. Its file name is the question's
topic.

The cost of this choice: "most read" lasts only as long as the traces on one computer,
and it stays only in the review reports that quoted it (D12). If the owner wants
citations kept, adding paths later is one flag. Removing them from rows already
written is not possible.

### D3. `--no-save` still writes the row *(brief 1, `--no-save`)*

`--no-save` comes to mean "write no answer file". The question row is written anyway,
because it holds no part of the answer. A one-line lookup is treated the same way. Both
`answer-capture` requirements change wording. The `brain-qa` description changes too
("`--no-save` answers without saving the answer"), and so do the save decision (step 9
with PL-996 merged) and the `/b:qa` command text.

Trade-off: in a git base every question now changes a tracked file, so `git status`
shows `questions.md` after a session of questions. The file merges by union across
clones, as `log.md` does. A question from a read-only caller still writes nothing
(D4).

*Rejected:* `--no-save` as zero writes. The questions asked with it would be the ones the
log never sees, which defeats the log. *Rejected:* a separate `--no-log` flag. It adds a
flag nobody asked for. An owner who wants no log can delete the file, but the next
question creates it again; adding a switch stays open if that matters.

### D4. A caller that cannot write gets the row on one fixed line *(brief 1, read-only caller)*

When `brain-qa` cannot run `oplog.py` (no shell, no permission to write, or the script
fails), it ends its output with exactly one line:

```
question-log: notes=3 gaps=1 false_gaps=1 saved=0
```

The line holds only the `key=N` tokens, with no time. An agent without a shell does not
reliably know the UTC time. The caller adds the row with
`python <base>/.claude/skills/brain-reindex/scripts/oplog.py --root <base> append --log
questions --op qa --count notes=3 --count gaps=1 …`, which stamps the time. The template
ships the format, the script and one paragraph in `ENVIRONMENTS.md`. Changing the
caller is outside the template.

These sessions are not invisible without the row. A caller that runs `claude -p` in
the base's folder leaves a headless trace there, and the digest counts it (D8). What the
trace cannot give is `gaps` and `false_gaps`.

*Rejected:* nobody writes it. Questions asked from another tool would then never reach the
log, and that is the route where answers are least visible today. *Rejected:* the digest reads the counts from the answer text in
the trace. That makes a script parse answer text, and it fails for any caller that runs
with `--no-session-persistence`. *Rejected:* a hook in the base. Claude Code hooks do not
run in Codex, and the caller's tool may not run them either.

Named gap: a caller that does not append the line, and runs without session persistence,
leaves no record of its questions.

### D5. Where the step sits in `brain-qa`

The new step comes after the save decision and the save, and before the follow-up offers.
That way a run that stops at the offers has already logged its row. It runs on every
path through step 8. It is one short step that names the script and the line of D4, so
the text `/b:qa` includes on every question grows by a few lines. The measured steps 1 to
7 keep their wording (`slim-qa-navigation`, D1). With PL-996 merged, the step goes
between its save (step 10) and its offers (step 11). Its gap check (step 8) supplies
`false_gaps`.

The log counts questions the owner asked, not answers. Gap research answers the original
question again after its ingest and saves a superseding answer, from `/b:qa` or `/b:gaps`.
That answer adds no row. It is part of the research the owner chose, and the ingest
already has its row in the operation log. The superseding answer's `gaps:` shows whether
the gap closed, and the review reads it with the other answers. The same holds when
`/b:gaps` finds a listed gap answered in the notes and answers the question again without
research. *Rejected:* a row for the
re-answer. One question would count twice, once with the gap and once without, and the
share of questions ending in a gap would drift with every research.

### D6. The digest is a script in `brain-review`, not a skill *(brief 2)*

`.claude/skills/brain-review/scripts/session_digest.py` runs on its own (`--since`,
`--until` or `--days`, `--format json|table`, default JSON). `review_data.py` runs it as a
subprocess for the review period, like the other scripts. A new skill would load its
description in every session and overlap `/b:review` and `/b:lint`.

### D7. Which traces belong to the base

The trace folder is `<config>/projects/`. `<config>` is `CLAUDE_CONFIG_DIR` when it is
set, else `~/.claude`, and `--projects-dir` overrides both. A folder belongs to the base
when its records' `cwd` is one of these:

- the base root, or a path inside it (this covers worktrees under `.claude/worktrees/`);
- a worktree path that `git worktree list` gives for the base's repository;
- a path given with `--path` (repeatable), for earlier locations of the base.

The folder name is only a shortcut to find candidates quickly. The `cwd` decides,
because the naming is undocumented and lossy. A folder whose `cwd` ends in the base's
folder name but matches none of the paths above is **named, not read**: "possibly an
earlier location of this base; pass `--path` to include it". This is how the digest
finds older paths "if possible", without guessing.

Without git, only the root and `--path` apply. A file last modified before the period
starts is skipped without being read, so a large trace folder costs little.

### D8. What the digest counts

For the period, by record time (UTC):

- **Sessions:** the number, split into interactive (CLI, desktop, IDE) and headless (SDK,
  `-p`).
- **Operations:** a turn belongs to the slash command that opened it, else to the first
  skill it called, else to "other". For each operation: runs, input tokens (uncached,
  cache read, cache write, kept apart), output tokens and time. A skill is written with a
  leading `/`, as it is invoked: the trial (6.3) found `claude -p "/b:review"` reaching the
  command through the Skill tool with no `<command-name>`, and it shares the command's row.
- **Tokens:** counted once per `message.id`, because one API response repeats its `usage`
  on every content-block line. A subagent's tokens and reads count toward its session.
  They also count toward the turn that started it, if task 1.3 finds how the trace links
  them; otherwise they are listed under "subagents" in that session.
- **Time:** from the turn's first record to its last record, before the next user
  prompt.
- **Cost:** only from cost totals the trace itself records. Otherwise "not recorded". The
  trace keeps a running total per session, with no time of its own. So the cost is a
  sum over whole sessions that have a turn in the period, with the number of sessions
  that carry a total, and it is never split by operation. The template carries no price
  table: prices change and models come and go, and a stale table would give a confident
  wrong number.
- **Reading:** a `Read` call, in the session or its subagents, on a note under
  `content/`, by lint's definition of a note. It reports the notes read most (top 20)
  and the notes in the vault now that were not read in the sessions found (a count,
  and at most 20 by name). The wording is always "not read in the sessions found", never
  "never read".

Named limits: a note read through the shell (`cat`), matched by a search or opened by an
index script is not counted as read. A line the digest cannot parse, or a user,
assistant or cost record whose shape it does not recognise, is skipped and counted, and
the output says how many. Records of other types are ignored, because a trace holds many
bookkeeping types that come and go between versions. Counting them would hide the lines
that matter. The format is not documented and changes between versions.

### D9. The digest reads only, stays local and prints no content

It writes no file, opens no network connection and uses only the standard library. It
prints no prompt, answer, tool output or file content. The only paths it prints are notes
under `content/` and the working directories of trace folders (D7). It never opens the
trace folders of other tools.

It always reports its coverage: the first and last record found, and whether the
traces start after the period begins. In that case it adds a line that Claude Code
deletes traces older than `cleanupPeriodDays`. Without traces it exits with 0 and says
which case it is: no trace folder, no folder for this base, or no record in the period.

In the review report, the notes it names appear by wikilink, like the notes in the other
sections. The report sits in the base next to those notes. The digest's own output goes
to the terminal only.

### D10. Codex sessions stay out, by name *(brief 2)*

Codex keeps its sessions in its own folder. They are one tree by date for all projects,
in a different record format, with token counts as separate events. Reading them is a
second parser with its own fixtures. This change leaves them out:

- When Codex's session folder exists, the digest says "Codex sessions are not read"
  without opening it.
- `ENVIRONMENTS.md` says that in Codex the question log works (the skill has a shell),
  and the digest does not.

A follow-up change can add a Codex reader behind the same output shape.

### D11. Claude Code's own export and retention *(brief 4)*

Checked in the documentation on 2026-12-07:

- **OpenTelemetry export exists and is opt-in.** "OpenTelemetry export to your backend
  is opt-in and requires explicit configuration"
  (<https://code.claude.com/docs/en/monitoring-usage>). It needs
  `CLAUDE_CODE_ENABLE_TELEMETRY=1`, with exporters `OTEL_METRICS_EXPORTER`
  (`otlp`, `prometheus`, `console`, `none`) and `OTEL_LOGS_EXPORTER` (`otlp`, `console`,
  `none`). The metrics are `claude_code.session.count`, `lines_of_code.count`,
  `pull_request.count`, `commit.count`, `cost.usage` (USD), `token.usage`,
  `code_edit_tool.decision` and `active_time.total`. The events include `user_prompt`,
  `tool_result`, `api_request` and `skill_activated`. Prompt text is left out unless
  `OTEL_LOG_USER_PROMPTS=1`; "only prompt length is recorded". Tool arguments,
  file paths included, are left out unless `OTEL_LOG_TOOL_DETAILS=1`. With OAuth,
  `user.email` is an attribute. There is no exporter to a local file. `console` prints
  to the terminal, and anything durable needs a collector or a Prometheus server.
- **The deciding fact for the template:** "Claude Code ignores the OpenTelemetry
  exporter variables in a repository's .claude/settings.json" (same page). The template
  cannot switch export on for an instance, even if it wanted to.
- **Retention.** Transcripts are stored "locally in plaintext under `~/.claude/projects/`
  for 30 days by default … Adjust the period with `cleanupPeriodDays`"
  (<https://code.claude.com/docs/en/data-usage>). "The default is 30 days and the minimum
  is 1; setting `0` fails with a validation error"
  (<https://code.claude.com/docs/en/claude-directory>). Sessions last used in Claude
  Desktop or Cowork are exempt by default. `desktopSessionCleanupPeriodDays` limits them.
  `CLAUDE_CODE_SKIP_PROMPT_HISTORY` skips writing transcripts, and so does
  `--no-session-persistence` with `-p` (same page). `CLAUDE_CONFIG_DIR` moves the whole
  `~/.claude` tree (same page).

Decision: export to a collector is mentioned in `ENVIRONMENTS.md` as an option for
advanced users, with the privacy facts above. The template configures nothing. It does
not change `cleanupPeriodDays` either: that setting is the owner's, it applies to every
project on the computer, and it keeps plaintext transcripts longer. `ENVIRONMENTS.md`
names it. The default weekly review fits inside 30 days, and the review report keeps
each period's numbers in the base.

### D12. Where `/b:review` shows the numbers *(brief 3)*

`review_data.py` adds `questions` and `sessions` to its JSON. `questions` holds the
period's rows of the question log, summed. `sessions` holds the digest for the period,
or the entry in `unavailable` with the reason.

- **Questions the base could not answer:** a first line, "N questions (M saved), K with
  gaps, G gaps stated, F found in the notes by the check". The saved answers follow as
  today.
- **What came in:** `corrected` in the `ingest` counts reads as "plan corrections". Its
  sum already comes from `log.by_op`, so nothing is needed until PL-997 writes it.
- **A new section, "Use",** between Metrics and Three moves. It holds the coverage
  window; sessions, interactive and headless; per operation runs, tokens and time, and
  cost where recorded; at most five notes read most; and the number of notes not read in
  the sessions found, with at most five names. No section draws conclusions from these
  numbers, and the three moves keep their priority.

The `brain-review` description gains "use and cost"; it is at 439 of 500 characters.

### D13. Order against the parallel changes

- The digest (D6 to D10) and its tests depend on nothing. They can land first.
- The question log (D1 to D5) lands after PL-996 is merged and this branch is rebased on
  `origin/main`. Only PL-996's gap check can give `false_gaps`.
- `false-gaps:` in saved answers is PL-996's field (its D13), and this change does not
  redefine it. A saved answer's `false-gaps:` and its row's `false_gaps` are the same
  number. The review reads the row, which also covers the answers that were not saved.
  PL-996 also says that an older answer without `false-gaps:` is unknown, not zero.
- PL-997's `corrected=N` arrives in `ingest` rows and is summed with the other counts
  (D12). This change needs nothing else from PL-997. Neither change touches the other's
  requirements: PL-997 adds `operation-log` requirements, and this change leaves that
  spec alone.
- Before groups 2 to 4 start, read both changes again as merged, since a merge can
  differ from these branches.

## Risks / Trade-offs

- [Every question changes a tracked file] → D3 names it. Union merge keeps clones
  consistent. The file holds no content worth hiding.
- [Claude Code changes the trace format] → unknown lines are skipped and counted (D8).
  The digest's tests use made-up traces in the observed shape. A trial on real traces
  runs before the PR.
- [The folder naming changes] → `cwd` decides (D7). The name is only a shortcut, with a
  full scan as the fallback.
- [Traces expire after 30 days, Desktop sessions do not] → every output states its window
  (D9). "Not read in the sessions found" never claims more than it saw.
- [Token counts look precise but undercount] → the limits are named in the output: shell
  reads, `--no-session-persistence`, other tools and other computers.
- [A caller ignores the fixed line] → those questions show up in the digest as headless
  sessions without gap counts (D4).
- [The `/b:qa` text grows on every question] → one step of a few lines (D5).
- [Paths of notes in the review report] → as in the report's other sections. The digest
  writes nothing itself (D9).

## Migration Plan

No migration. Every changed file is owned (`.claude/**`, `.agents/skills/**`,
`.gitattributes`, `ENVIRONMENTS.md`, `CHANGELOG.md`), so an instance gets it with
`/b:upgrade`. `questions.md` is created by the first question after the upgrade. Until
then the review says the question log has no rows. The digest reads traces already on
the computer.

`CHANGELOG.md` gets `Added` entries for the question log, the session digest and the
"Use" section, and a `Changed` entry for `--no-save`, which now writes the question row.
Each says an existing base gets it with `/b:upgrade` and needs nothing else, and
`--no-save` callers that cannot write get the fixed line of D4.

Rollback: revert the commits. `questions.md` stays a valid markdown table that nothing
reads.
