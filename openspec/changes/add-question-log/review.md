# Review record — add-question-log

## Checks — 2026-12-07

On Windows 11, Python 3.13, the implementation on top of `c251d38` (PL-996 merged), at `0f329d5`. `e847f0a` later changed only the digest's headless rule; its 23 tests pass.

| check | result |
|---|---|
| `python -m unittest` in `brain-reindex/scripts/` | `test_oplog`: 43 tests, OK (10 new for `--log questions`); `test_log_merge`: 2 tests, OK (the question log added) |
| `python -m unittest` in `brain-review/scripts/` | `test_session_digest`: 23 tests, OK (2 from the trial); `test_review_data`: 33 tests, OK (8 new) |
| `python tests/run_tests.py` | ALL PASS |
| `python tests/run_skill_tests.py` | ALL PASS: 708 tests in 11 skills; 2 skipped (the executable bit, Linux and macOS only) |
| `python dev/check_manifest.py` | ok (the new script falls under `.claude/**`, owned) |
| `python dev/build_codex_files.py --check` | ok; only the `brain-qa` and `brain-review` stubs changed |
| `openspec validate add-question-log --strict` | valid |

## Trial on a demo base — 2026-12-07 (tasks 6.1–6.3)

A plain copy of `second-brain-demo-recipes` (fictional recipe notes), in a folder of its
own name outside Claude Code's temporary folder, with this branch's `.claude/`,
`.agents/`, `.gitattributes`, `LIMITS.md`, `ENVIRONMENTS.md` and `CHANGELOG.md`. Each case
is one headless Claude Code 2.1.334 session (`claude -p`), started from the shell of the
session that implemented the change. Counts and outcomes only: no note text, and no
token, time or cost figures from the traces.

| case | task | steps | result |
|---|---|---|---|
| Q1 — saved | 6.1 | `/b:qa` with a question several notes answer; shell and write allowed | Pass. Answer saved; one row `notes=4 gaps=0 false_gaps=0 saved=1`, equal to the answer's `gaps:` and `false-gaps:`. |
| Q2 — one-line lookup | 6.1 | `/b:qa` asking for one figure from one note | Pass. No answer file, "not saved: one-line lookup"; row `notes=1 gaps=0 false_gaps=0 saved=0`. |
| Q3 — `--no-save` | 6.1 | `/b:qa --no-save` | Pass. No answer file, "not saved at your request"; row `notes=1 gaps=1 false_gaps=0 saved=0`. |
| Q4 — gap | 6.1 | `/b:qa` with a question the notes answer only in part | Pass. Answer saved with `gaps: 1`; row `notes=1 gaps=1 false_gaps=0 saved=1`. No research offer: nobody can reply in a `-p` run. |
| Q5 — read-only caller | 6.1 | `/b:qa --no-save` with Read, Grep and Glob only (Bash, Write, Edit denied) | Pass. Nothing under `content/` changed. The output ends with one `question-log:` line holding the four counts and no time. Appending it with `oplog.py --root <copy> append --log questions …` from another folder gave the fifth row, timed by the script. |
| Q1–Q4 output | 6.1 | | Pass. No `question-log:` line where the script ran; the rows hold the time, `qa` and four counts, and `-` in Notes. |
| D — digest | 6.2 | `session_digest.py --days 1` on the copy | Pass after a fix. One session and one `/b:qa` run per question, tokens and time per operation, cost recorded for each session, the notes read most and the not-read count, the coverage window, no skipped line, no possible earlier location. The first run counted the `claude -p` sessions as interactive: a `claude -p` started from another session's shell inherits its entrypoint (`claude-desktop`, with `entrypointInherited: true`), and its prompts carry `turnOrigin: "sdk"`. The digest now counts a session as headless when both hold (`70d4b95`, narrowed in `e847f0a`: a desktop session started from another session also has an `sdk` first prompt, but no inherited entrypoint). On every trace folder of this repository and the demo base, no interactive session meets that condition. This repository's own desktop sessions still count as interactive. |
| D — no traces | 6.2 | `--projects-dir` pointing to an empty folder | Pass. Exit 0, "no Claude Code trace folder … belongs to this base". |
| R — too young | 6.3 | `/b:review --days 1` on the copy with 6 notes | Pass. Stops at the floor of 10 notes: no report, no log row, no metrics file. |
| R — report | 6.3 | five more fictional notes, two `ingest` rows with `corrected=1` and `corrected=2` (as PL-997 writes them), `/b:review --days 1` | Pass after a fix. The report has every section in order, "Use" between the metrics and the three moves. What came in names three plan corrections. The questions section opens with "5 questions (2 saved), 3 with gaps, 4 gaps stated, 0 found in the notes", matching the five rows, then lists the one saved answer with a gap. Use gives the window, the sessions (all headless), a table per operation, the recorded cost with its note, the notes read most, the not-read count with at most five names, and the retention line; it judges none of these numbers. The moves follow the usual priority: the unanswered question, then two orphans in the folder worked in. The table listed the review as `b:review` next to `/b:qa`: `claude -p "/b:review"` reached the command through the Skill tool, with no `<command-name>`. A skill now gets a leading `/` and shares the command's row (`0f329d5`, with a test). |

The copy's `.gitignore` gained a line during the trial from a plugin hook of the Claude
Code that ran it (graft), not from the template.

## Open points

- **No false gap came up in the trial.** Every row has `false_gaps=0`. The count is
  covered by the unit tests of `oplog.py` and `review_data.py`, and PL-996's trial
  covered the check that produces it.
- **Interactive sessions** were not part of the trial: every trial session was headless.
  The interactive count was checked only on this repository's own session and in the
  unit tests.
- **Codex:** the question log is written by the same skill text; not tried in Codex.
- **A caller that does not append the `question-log:` line** leaves no row (design D4);
  the parent session changes its own caller outside the template.

## Round 1 — 2026-12-07 — reviewed 30976ed

Codex review of PR #37 against `main`, with no review policy in the repository (defaults:
P0–P2 important).

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R1-1 | P2 | .claude/skills/brain-review/scripts/session_digest.py:294-300 | A worktree inside the base (`.claude/worktrees/<name>`) matched the base first, so its note paths fell under `.claude/` and every note read there was dropped; those notes could then show as not read | fixed in 8b370a7 |

Test changes:
- `.claude/skills/brain-review/scripts/test_session_digest.py` — R1-1: one new test, reads in a worktree inside the base; no existing test changed

Checks: `test_session_digest` 24/24 and `test_review_data` 33/33; `python tests/run_tests.py` ALL PASS; `python tests/run_skill_tests.py` ALL PASS (`brain-review` 57 run; 2 skipped, the executable bit, Linux and macOS only); `python dev/check_manifest.py` ok; `python dev/build_codex_files.py --check` ok.
