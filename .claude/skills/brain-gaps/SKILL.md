---
name: brain-gaps
description: 'Use when the user says "find gaps", "what''s missing", "coverage analysis", "where is my vault thin". Surfaces weakly-connected notes, topics implied but never written, stale clusters and the questions saved answers could not answer, as a to-build list, and offers web research of chosen unanswered gaps, which starts only on the owner''s reply. Do NOT use for a health audit (use `/b:lint`) or for answering a question (use `/b:qa`).'
---

# GAPS

## When to use

The user wants to know where the knowledge base is incomplete — not mechanical
issues (that is `/b:lint`), but *knowledge* gaps.

## Workflow

1. Ensure the indexes are fresh (run `/b:reindex` if stale).
2. Get structural signals (run from the repo root):
   ```bash
   python .claude/skills/brain-gaps/scripts/gaps.py
   ```
   This returns weakly-connected notes (link degree ≤ 1) — candidates that are
   under-linked into the rest of the vault — and `answer_gaps`: saved Q&A answers in
   `content/_outputs/answers/` whose `gaps:` count is above zero, newest first. Each
   is a question the vault could not fully answer; open the answer to read its gaps
   section. An answer a newer answer names in `supersedes:` is not listed: the newer
   one carries the gaps still open. `research_pending` lists research sources waiting in
   `content/_raw/inbox/` (`origin: agent-research`), each with the answer it was
   researched for. `unreadable` is there only when a saved answer is not UTF-8. Name
   each one to the user, who has to save it as UTF-8: its gaps are not in the list, and
   an older answer it replaced is listed again.
3. Read `content/_indexes/catalog.md` and `content/_indexes/vault-map.md` and
   reason over them together with the signals to identify:
   - **Weakly-connected notes** — should they link to existing notes?
   - **Implied-but-missing topics** — notes that reference a concept that has no
     note of its own.
   - **Thin areas** — folders/tags with very few notes relative to their importance.
   - **Stale clusters** — groups of old notes (cross-check `/b:lint` staleness).
   - **Unanswered questions** — the gaps recorded in the `answer_gaps` answers: what
     the owner asked and the vault could not answer, so the sources to find next.
4. Produce a short, prioritized "to-build / to-link" list in the report shape below.
   Offer to save it to `content/_outputs/reports/`.
5. **Offer research of unanswered gaps**, when `answer_gaps` is not empty and the user
   can reply in this session (no offer in a run another tool or a schedule started).
   Number the listed answers and their gaps, leaving out a gap that is an unresolved
   contradiction (it links a note that carries a `> [!contradiction]` callout), a part of
   the vault the answer did not read, and a gap only the owner can fill (their own
   decisions, plans, people or work). Ask which to research: answer and gap numbers, or
   "no". Then, for each chosen gap, in this order:
   1. **Research already waits.** A `research_pending` entry names this answer and
      covers this gap → research nothing; tell the owner to run
      `/b:ingest <that file's path>`.
   2. **Check the gap against the base as it is now**, as `brain-qa` step 8 does
      (`.claude/skills/brain-qa/SKILL.md`): saved gaps may be older than that check, and
      the base has grown since. Found → research nothing for it; answer the question
      again with the `brain-qa` workflow and save it as a new answer with `supersedes:`
      naming the old one, as `gap-research.md` step 5 describes (no question-log row).
   3. **Otherwise** it goes to research. Take the original question from the old
      answer's title and body, write the web query by `brain-qa` step 12's rules, and
      show both to the owner in one message for correction. Then read
      `.claude/skills/brain-qa/gap-research.md` and follow it from step 1, once per
      answer, with that answer, its chosen gaps and their queries.

## Report shape

```
Gaps — YYYY-MM-DD
To build:
  1. <missing topic or thin area> — <why it matters, the notes that point to it>
To link:
  1. [[<weakly-connected note>]] — <the notes it should link to>
Stale:
  - <cluster> — <age, what to re-check>
Unanswered questions:
  1. <answer title> (<date>, <n> gaps) — <path>
     a. <gap>
Research waiting in the inbox:
  - <file> — for <answer path>   (or: none)
Not read:   (only when the script gives `unreadable`)
  - <path> — not UTF-8, line <n>
```

When the research offer follows, end with it as one question.

## Calibration

Gaps goes wrong when it repeats every gap a saved answer once stated as if it were still
open, and when it sends an old gap to the web without checking the base first. Right: an
answer that was superseded is gone from the list, research waiting in the inbox is
named instead of repeated, and a chosen gap is searched in the current base before any
agent starts.
