# Tasks

Paweł accepted `design.md` on 2026-12-07, before any task below started, in particular
D1 (the gap check on every answer, added to the measured `/b:qa` text), D5 (the
`[!research]` marking, and `brain-enhance` and `brain-compile` left unchanged), D7
(`/b:ingest` takes inbox file paths), D8 (`supersedes:` in the new answer rather than a
pointer in the old one) and D11 (the ingest keeps its log row). The trial results are in
`review.md`. Commit by path, never `git add -A`. The public-repo rule
applies to every file, commit and the PR: aggregate numbers only, no question text, note
titles or paths from any real base.

## 1. Gap listing script (D8, D9)

- [x] 1.1 Tests first in `brain-gaps/scripts/test_gaps.py`: an answer named in another's `supersedes:` is left out and the newer one listed; an answer with `gaps: 2` superseded by one with `gaps: 0` lists neither; a chain v1 ← v2 ← v3 lists only v3; deleting the superseding answer lists the old one again; a `supersedes:` value with a leading `content/` resolves the same; `research_pending` lists an inbox file with `origin: agent-research` with its path, date and `answer:`, ignores an inbox file without it, and is `[]` with no inbox folder; the existing cases still pass
- [x] 1.2 `gaps.py`: read `supersedes` with the other answer fields, skip superseded answers, add `research_pending` from `content/_raw/inbox/` (`--inbox` to override, like `--answers`); standard library only, Python 3.11 compatible; `python -m unittest` from `.claude/skills/brain-gaps/scripts/` passes

## 2. Ingest takes named files and marks web research (D5, D7)

- [x] 2.1 `brain-ingest/SKILL.md` Phase 0 step 1: accept existing paths under `content/_raw/inbox/` written from the repository root; a bare name or any other path aborts and is named, as before; Phase 1 step 2: with paths given, the run takes only those sources and their attachments, and the N and more-than-10 rules apply to them alone
- [x] 2.2 Plan block: for a source whose frontmatter has `origin: agent-research`, add the line `Origin: web research by an agent, <n> sources, for <answer>`; batch mode (`--batch`, alone or with `--backlog`) leaves such a source in the inbox and the report names it with `/b:ingest content/_raw/inbox/<file>`; Failure Handling gets a row for it
- [x] 2.3 Phase 2: what is written from a research source sits in a `> [!research]` callout (English type, vault-language title with subject and research date, links to the pages it rests on); a new note made only from research sources opens with that callout under its title; `## Calibration` gains one line on it
- [x] 2.4 Description: mention the file arguments; stays single-quoted and at most 500 characters (checked by `python dev/build_codex_files.py --check` in task 6.1)

## 3. Q&A: gap check, offer, research procedure (D1–D8, D12)

- [x] 3.1 `brain-qa/SKILL.md`: a new step after the synthesis and before the save decision, the gap check of D1, worded as an addition; measured steps 1 to 7 keep their text, apart from one sentence in step 6 that presents a claim resting on a `[!research]` callout as an agent's web research (D5)
- [x] 3.1a Step 8 counts the gaps it found answered, and step 10's template writes them as `false-gaps:` next to `gaps:` (D13); `gap-research.md` step 5 says the same for the new answer
- [x] 3.2 Step 10: the research offer in the fixed shape of D3, with its exclusions (not saved, nobody can reply, contradiction, unread part, owner-only gap) and the query rules; on a yes, read `gap-research.md` and follow it
- [x] 3.3 New `.claude/skills/brain-qa/gap-research.md`: the privacy sweep of the queries in a folder outside the base (D4), the agent prompt of D6 verbatim, the research source file of D5 (name, frontmatter, first line), the outcomes without a source, the ingest of the written files only (D7), the cancelled plan, the new answer with `supersedes:` (D8), and a fixed closing report (researched, written, ingested, new answer, gaps still open, files waiting)
- [x] 3.4 Description pattern (D12): single-quoted "Use when …", what it does and writes, "Do NOT use for researching a topic on the web from scratch (use `/b:research`)", at most 500 characters; a `## Calibration` section (the false "the notes do not cover this"; research without a choice); the closing message as a fixed shape
- [x] 3.5 `.claude/commands/b/qa.md` unchanged and still includes `SKILL.md` only; `gap-research.md` is not included by the command (read `qa-navigation`'s command requirement against the result)

## 4. Gaps skill: research of chosen gaps (D9, D12)

- [x] 4.1 `brain-gaps/SKILL.md`: read `research_pending` and `answer_gaps`; after the report, the offer for chosen gaps in the order of D9 (waiting research → point to ingest; gap check → re-answer; otherwise `brain-qa/gap-research.md`); the question taken from the old answer's title and body and shown for correction; a contradiction gap recognised by the `[!contradiction]` callout of the note it links
- [x] 4.2 Description pattern, `## Calibration` and a fixed report shape, as in 3.4; "Do NOT use for a health audit (use `/b:lint`)"; at most 500 characters

## 5. Limits, environments, changelog (D10, D11)

- [x] 5.1 `LIMITS.md`: section 6 "Knowledge from the web" before "Tidy is not true", with owner and agent actions as D10 lists them; one bullet in section 4 that each researched gap is one agent run; the five existing sections otherwise unchanged
- [x] 5.2 `ENVIRONMENTS.md`: one line where it describes research skills in Codex, saying gap research starts a subagent the same way and that without one the gap is not researched
- [x] 5.3 `CHANGELOG.md` under `[Unreleased]`: `Added` (gap research from `/b:qa` and `/b:gaps`, the research source and `[!research]` callout, the `LIMITS.md` section) and `Changed` (`/b:qa` checks each gap before stating it; `/b:ingest` takes inbox file paths and leaves research sources out of batch mode; the ingest started by gap research logs its usual row), each saying an existing base gets it with `/b:upgrade` and needs nothing else; newest first in each section

## 6. Generated files and the full suite

- [x] 6.1 `python dev/build_codex_files.py`, then `python dev/build_codex_files.py --check` passes; the only stubs that change are `brain-qa`, `brain-gaps` and `brain-ingest`
- [x] 6.2 `python tests/run_tests.py` ends with `ALL PASS`; `python tests/run_skill_tests.py` passes; `python dev/check_manifest.py` passes (`gap-research.md` falls under `.claude/**`, owned)

## 7. Trial on a demo base

- [x] 7.1 On a scratch copy of `second-brain-demo-recipes` (fictional notes) with this branch's files: a real gap (a question the base does not cover) → the offer lists it with its query → one agent → `research-<slug>.md` in the inbox with `origin: agent-research` → the ingest plan covers only that file, with the Origin line, while another source waits in the inbox → the note gets a `[!research]` callout → a new answer with `supersedes:` covers the gap; `gaps.py` lists the new answer only
- [x] 7.2 Same copy: a false gap (the answer is in a note under other words) → the gap check finds the note, the answer uses it, no research offer
- [x] 7.3 Same copy: a query with an Always-cut term from `_privacy.local.md` is not sent; a cancelled plan leaves the research file in the inbox and `gaps.py` lists it under `research_pending`; `/b:ingest --batch` leaves it there and names it
- [x] 7.4 Same copy: `/b:enhance` on a note with a `[!research]` callout; record whether the callout survives (D5). If it does not, tell Paweł before the PR: the follow-up rule for `brain-enhance` and `brain-compile` is his call
- [x] 7.5 Record the results (counts and outcomes only, no note text) in `review.md` of this change, in the PR description and in the report under PL-996

## 8. Pull request

- [x] 8.1 PR to `main` with the trial results; Paweł merges

## Workflow follow-up

- After the merge: archive the change with `openspec archive add-gap-research`, in its own PR, as earlier changes were.
- The release that ships it is a separate step.
