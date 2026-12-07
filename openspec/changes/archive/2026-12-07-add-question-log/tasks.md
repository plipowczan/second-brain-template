# Tasks

Paweł accepted `design.md` (D1 to D13) on 2026-12-07, with each recommendation as
written: D2 counts only, D3 `--no-save` still writes the row, D4 the `question-log:` line
for a caller that cannot write. `--no-save` writing the row goes into `CHANGELOG.md` as
`Changed` with one sentence on its effect, not as **BREAKING** (task 5.1). The caller-side
change D4 implies is outside the template.

Order (D13): group 1 starts now. Groups 2 to 4 start only after PL-996's PR is merged
and this branch is rebased on `origin/main`. Rebase again if PL-997 lands first. After
the rebase, derive the `answer-capture` delta again from the merged spec, keeping its two
MODIFIED requirements whole as they then read. *Rebased on PL-996's merge on 2026-12-07:* PL-996 left both requirements as they were (it modifies two others and adds one), so the delta stands, and both changes validate. Never edit files on another change's branch or in its worktree.
Commit by path, never `git add -A`. The public-repo rule applies to every file, commit
and the PR: aggregate numbers only. No question text, note titles, paths or folder names
from any real base, and no figures from real traces.

## 1. Session digest (D6–D11)

- [x] 1.1 Tests first in `brain-review/scripts/test_session_digest.py`, on traces the tests write in a temporary folder (never real ones). Base root, a path inside it and a `git worktree list` worktree are counted. A folder whose name collides but whose `cwd` differs is not counted. A folder whose `cwd` ends in the base's folder name is named and not counted, and is counted with `--path`. `CLAUDE_CONFIG_DIR` and `--projects-dir` move the folder. Three lines repeating one `message.id` count its usage once. A subagent file counts toward its session, and toward its turn when the fixture links them as task 1.3 found. A turn goes to its `<command-name>`, else to its first `Skill` call, else to "other". Interactive and headless are split by `entrypoint`. Cost is reported only from recorded totals, else "not recorded". `Read` calls on notes, by lint's definition, give most read and not read, never "never read". Unknown and broken lines are skipped and counted. No folder, no base folder and no records in the period each exit 0 with their reason. Traces that start after the period begins trigger the `cleanupPeriodDays` line. An existing Codex session folder gives "not read" and is not opened. Output never contains a prompt, an answer or a tool output planted in the fixtures. No file is written.
- [x] 1.2 `brain-review/scripts/session_digest.py`: standard library only, Python 3.11 compatible, no network. Arguments `--since`/`--until`/`--days`, `--path` (repeatable), `--projects-dir`, `--root`, `--format json|table`. Files last modified before the period are skipped unread. `python -m unittest` from `.claude/skills/brain-review/scripts/` passes.
- [x] 1.3 Check the parser on real traces of the demo base (`second-brain-demo-recipes`) and of this repository. Confirm how a subagent file links to the turn that started it and the `entrypoint` of a `claude -p` run (design Context). Record only which record types and fields were found and any the tests lacked; add fixtures for those. Write no figures anywhere. *Done 2026-12-07:* subagent records carry the parent's `sessionId` and the parent turn's `promptId`; headless entrypoints seen were `sdk-cli` and `sdk-py`; `cost-state` carries a running `totalCostUSD` with no timestamp; prompts and tool results carry `promptId`, assistant records do not (design Context). The fixtures already had each shape. The digest ran on the demo base's traces and on this repository's (its worktrees included) with no skipped line.
- [x] 1.4 `ENVIRONMENTS.md`: a short section on where Claude Code keeps traces, the 30-day default, `cleanupPeriodDays` and Desktop sessions, how to run the digest, and that Codex sessions are not read. Add one paragraph on OpenTelemetry as an advanced option, with D11's privacy facts and the note that a repository's `.claude/settings.json` cannot switch it on. Sources are linked. The rest of the file is unchanged.

## 2. Question log in `oplog.py` (D1, D2) — after PL-996 is merged

- [x] 2.1 Tests first in `brain-reindex/scripts/test_oplog.py`. `append --log questions --op qa` with the four counts creates `content/_outputs/questions.md` with its header, then only appends. It refuses `--note`, an unknown key, a missing key and `saved` other than 0 or 1, and appends nothing. Keys are written in the fixed order. `read --log questions` returns only question rows, sorted, with `--since`/`--until`. `--log` absent or `operations` behaves exactly as before. The existing tests still pass.
- [x] 2.2 `oplog.py`: `--log operations|questions` on `append` and `read`, with the question header and the key rules. The docstring is updated. `python -m unittest` from `.claude/skills/brain-reindex/scripts/` passes.
- [x] 2.3 `.gitattributes`: `content/_outputs/questions.md merge=union` next to `log.md`, with the comment extended. `test_log_merge.py` covers the new file the way it covers `log.md`. *Also:* `AGENTS.template.md` lists the file in its `_outputs/` table, and `oplog.py` refuses an operation other than `qa` in the question log.

## 3. `brain-qa` logs every question (D3–D5)

- [x] 3.1 `brain-qa/SKILL.md`: one new step after the save decision and the save, before the follow-up offers. It runs on every path, with the `oplog.py` command and the counts as D2 defines them. When the script cannot run, the output ends with the `question-log:` line of D4. Measured steps 1 to 7 keep their wording. In PL-996's numbering the step goes between step 10 (save) and step 11 (offers), and `false_gaps` is step 8's count. The re-answer that `gap-research.md` makes after its ingest appends no row (D5): say so in that step of `gap-research.md`.
- [x] 3.2 Step 9 (the save decision in PL-996's numbering) and the `/b:qa` command text: `--no-save` writes no answer file but the question row. The description reads "answers without saving the answer", stays within 500 characters and keeps the shape PL-996 gave it.
- [x] 3.3 `ENVIRONMENTS.md`: the paragraph for callers with read-only tools. They get the `question-log:` line and append it with `oplog.py --root <base> append --log questions --op qa …`.
- [x] 3.4 *Added in implementation:* the log step is step 11 and the offers move to step 12; every reference to the offer step (`brain-qa`, `gap-research.md`, `brain-gaps`) follows. `/b:gaps`, when it finds a listed gap answered and answers again, adds no row either (D5, `question-log` spec). PL-996's `CHANGELOG` sentence that an unsaved answer "keeps no count" now says only the question log counts its gaps.

## 4. `/b:review` shows the numbers (D12)

- [x] 4.1 Tests first in `brain-review/scripts/test_review_data.py`. `questions` sums the period's question rows (questions, saved, with gaps, gaps, false gaps). A missing `questions.md` gives zero rows, not an error. `sessions` carries the digest's JSON for the period. A missing or failing digest is listed in `unavailable`. `corrected` in ingest rows is summed by `log.by_op`. With PL-996 merged, an answer and the answer that names it in `supersedes:` are both dated in the period: the counts line comes from the question log alone, so the pair counts as one question with the gaps of its row, and the list of saved answers with gaps leaves out the superseded answer (the rule `gaps.py` follows). The existing cases still pass.
- [x] 4.2 `review_data.py`: read `oplog.py read --log questions`, run `session_digest.py` for the period, and add both to the JSON and the docstring.
- [x] 4.3 `brain-review/SKILL.md`. The questions section opens with the counts line. What came in names `corrected` as plan corrections. A new "Use" section goes between Metrics and Three moves (window, sessions, per-operation runs/tokens/time/cost, five most read, the not-read count with at most five names), with no conclusions. The three moves are unchanged. The fixed report shape, the closing message and the description gain "use and cost", within 500 characters.
- [x] 4.4 *Added in implementation:* question rows count from the last review row on, by time (the question log is its own file, so a row in the review's own minute belongs to that review). `sessions` stays the digest's JSON as printed. The end-to-end test points `CLAUDE_CONFIG_DIR` at an empty folder, so no test reads real traces. `AGENTS.template.md` names use and cost in its REVIEW line, and `/b:review`'s command text says the same. The questions section says that `answers` may list an answer from earlier on the day the period starts, which the counts leave out. `LIMITS.md` section 4 now says `--no-save` skips saving the answer, not the question.

## 5. Changelog, generated files, full suite

- [x] 5.1 `CHANGELOG.md` under `[Unreleased]`, newest first in each section, each entry in the commit of its group (`CONTRIBUTING.md`); the session digest's `Added` entry went in with group 1. `Added`: the question log, the session digest, the "Use" section of `/b:review`. `Changed`: `--no-save` and one-line lookups now append the question row, with one sentence on the effect (in a git base each question changes `content/_outputs/questions.md`), not marked **BREAKING**; a read-only caller gets the `question-log:` line. Each says an existing base gets it with `/b:upgrade` and needs nothing else.
- [x] 5.2 `python dev/build_codex_files.py`, then `python dev/build_codex_files.py --check` passes. Only the `brain-qa` and `brain-review` stubs change.
- [x] 5.3 `python tests/run_tests.py` ends with `ALL PASS`, `python tests/run_skill_tests.py` passes, and `python dev/check_manifest.py` passes (the new script falls under `.claude/**`, owned).

## 6. Trial on a demo base

- [x] 6.1 On a copy of `second-brain-demo-recipes` (fictional notes), outside Claude Code's temporary folder, with this branch's files, ask four questions: one saved, one one-line lookup, one `--no-save`, one with a gap. Expect four `qa` rows with the right `saved` and gap counts, and nothing else in them. Then one `claude -p` question with read-only tools: it ends with the `question-log:` line, and appending it gives a fifth row.
- [x] 6.2 Same copy: `session_digest.py --days 1` shows those sessions (interactive and headless), their operations, tokens and time, the notes read, and the coverage window. A run with `--projects-dir` pointing to an empty folder gives its reason and exits 0.
- [x] 6.3 Same copy: `/b:review` shows the question counts and the "Use" section, and its three moves follow the usual priority.
- [x] 6.4 Record the results (counts and outcomes only, no note text and no trace figures) in `review.md` of this change, in the PR description and in the report under PL-998. *Done 2026-12-07* (`review.md`): all cases pass. The trial found two digest faults, both fixed with a test: a `claude -p` started inside another session counted as interactive (`70d4b95`, narrowed in `e847f0a` so that a desktop session started from another session stays interactive), and a command reached through the Skill tool got a row of its own (`0f329d5`). For 6.3 the copy got five more fictional notes (the review needs 10) and two `ingest` rows with `corrected`.

## 7. Pull request

- [x] 7.1 Push and PR to `main` after Paweł says so, with the trial results; Paweł merges

## Workflow follow-up

- After the merge: archive the change with `openspec archive add-question-log`, in its own PR, as earlier changes were.
- Possible follow-up: a Codex session reader behind the same digest output (D10).
- The release that ships it is a separate step.
