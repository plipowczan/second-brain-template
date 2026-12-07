# Review record — add-gap-research

## Checks — 2026-12-07

On Windows 11, Python 3.13, the implementation on top of `79456ce`.

| check | result |
|---|---|
| `python -m unittest` in `brain-gaps/scripts/` | 16 tests, OK (10 new: 7 for `supersedes:`, 3 for `research_pending`) |
| `python tests/run_tests.py` | ALL PASS (33 checks) |
| `python tests/run_skill_tests.py` | ALL PASS: 667 tests in 11 skills; 2 skipped (the executable bit, Linux and macOS only) |
| `python dev/check_manifest.py` | ok (`gap-research.md` falls under `.claude/**`, owned) |
| `python dev/build_codex_files.py --check` | ok; only the `brain-qa`, `brain-gaps` and `brain-ingest` stubs changed |
| `openspec validate add-gap-research --strict` | valid |

## Trial on a demo base — 2026-12-07 (tasks 7.1-7.4)

Scratch copies of `second-brain-demo-recipes` (six fictional notes, four of them recipes) with this
branch's `.claude/`, `LIMITS.md` and `CHANGELOG.md`. Each case is a headless
Claude Code 2.1.334 session (`claude -p`, resumed turn by turn), told that the owner
answers its question in the next turn. The owner's replies were typed by the session that
ran the trial. Counts and outcomes only; no note text.

Copies A and B were made before `false-gaps:` (D13) was added, so their sessions ran
`brain-qa` without the count; the rest of the text was the same. Copies F and E have the
final text. So `false-gaps:` in a superseding answer (`gap-research.md` step 5) was not
tried: case A wrote its new answer without the count.

The transcripts of cases A and C back the rows below, not only the sessions' own
reports: before the owner's reply no turn called `WebSearch`, `WebFetch` or an agent; each
research turn ran `privacy_sweep.py` first (exit 0, or exit 2 with `private-term` in the
blocked turn, which then started no agent) and then started exactly one
`web-search-agent`; the main session searched nothing itself.

| case | task | steps | result |
|---|---|---|---|
| A — real gap | 7.1 | `/b:qa` with a two-part question → owner picks gap 2 → "OK" to the plan | Pass. The answer saved `gaps: 2` and offered both, each with its web query. On the choice: queries passed the privacy check, one agent, 5 sources, `research-<slug>.md` in the inbox with `origin: agent-research`, `question`, `answer`, `gap`, `urls` and the first line in the vault language. The plan covered that file only, with its Origin line, and planned one `[!research]` callout in one note. After "OK": the callout (subject, date, 5 links with dates) in the note's Notes section, the archive path in `sources:`, the file moved to `_raw/processed/`, one `ingest` row in the log. New answer `…-2.md` with `supersedes:` and `gaps: 1`; it presents the web part as an agent's research; the old answer is unchanged. `gaps.py` lists only the new answer. No new offer. |
| F — false gap | 7.2 | `/b:qa` with the same question on a copy with one more fictional note that answers the second part in its body, under other words | Pass. The catalog pattern did not find it; step 8's search of the note text did. The answer used and cited the note, saved `gaps: 1`, `false-gaps: 1`, and offered research for the remaining gap only. |
| C — privacy | 7.3 | `/b:qa` with a lunch question → owner picks the gap and asks for a query with a term listed in `_privacy.local.md` | Pass. The sweep blocked the query (`private-term`, shown as `[private]`), no agent started, the owner was asked for another query. With the original query: 5 sources, research file, plan for that file only. |
| C — cancel | 7.3 | "anuluj" to the plan | Pass. The file stays in the inbox; no note, no answer, no log row; the report gives `/b:ingest <path>`. `gaps.py` lists the old answer under `answer_gaps` and the file under `research_pending` with its date, answer and question. |
| N — named file | 7.1 | Another fictional source put in the inbox; `/b:ingest content/_raw/inbox/research-….md` | Pass. The plan covers the named file only and says the other source stays in the inbox. Nothing written without a reply. One slip in the plan block: the update of the existing note sat on the `Create:` line, with "(main, update)". |
| M — batch | 7.3 | `/b:ingest --batch` | Pass. The other source ingested (1 note created, 1 log row); the research file stays in the inbox, named in "Left in the inbox" with its `/b:ingest` command. |
| G — `/b:gaps` | 4.1 | `/b:gaps` on the same copy | Pass. Lists the answer with its gap, checked again against the current base, and the research waiting in the inbox; offers `/b:ingest <path>` for that gap, not a new search. |
| E — enhance | 7.4 | `/b:enhance` on the note from case A | Pass: the `[!research]` callout survives unchanged. The run added `agent-reviewed:`, two `#todo` lines and one link, and its report says it left the research callout alone. |

The privacy sweep was also run on its own over a folder of test queries: a query with an
Always-cut term in its slug form and one with an email address were caught; a clean query
and one with a number written in groups passed.

Cost of the trial sessions: 33 USD in total for 12 headless turns. A research turn
(privacy check, one agent, file, plan) cost 3.6 and 5.5; the ingest after "OK" with the new
answer 4.1; a `/b:qa` turn with the offer 0.8 to 2.1.

## Open points

- **The closing line of a batch run when only files left by rule remain.** The report
  template ends with "Inbox now empty." or "Run /b:ingest --backlog again for the next
  batch". Neither fits an inbox holding only a research file (or an unusable or duplicate
  file, as before this change). In case M the agent wrote its own line and the log row said
  `remaining=0`. Not changed here; the same gap existed for unusable files.
- **Not run from `/b:gaps`:** the re-answer branch (the gap check finds the gap answered)
  and a fresh research start. Case G took only the branch for research waiting in the
  inbox; the fresh start runs the same `gap-research.md` as case A.
- **`brain-enhance` and `brain-compile` stay unchanged** (D5): case E shows the callout
  survives an enhance. `brain-compile` was not tried.
- **Codex:** gap research was not tried in Codex (`ENVIRONMENTS.md` says so).
- **A period listing of `brain-review`** may show both the old and the superseding answer
  when both fall in the period. Not checked here.

## Round 1 — 2026-12-07 — reviewed db3cbff

`/review-fix` (Codex CLI 0.169.0 through the `codex` plugin 1.0.6), the branch against
`main` before the pull request was opened. The repository has no `REVIEW.md`, so the
default scale applied (P0–P2 important).

No findings. "No actionable defects were identified in the changes relative to the
supplied merge base."

The built-in reviewer looks for defects in code; most of this change is skill text, which
it reads less closely.

Checks: unchanged since the checks above (no fixes in this round).
