# Stage 9: Implementation Readiness (EGM)

Target: `tasks.md` of this change with `design.md`, `proposal.md` and the spec deltas, as
frozen after the stage 5 resolution (before the stage 7 revision). Three reviewers in
parallel: implementation readiness (`egm-implementation-readiness`, against the
implementation-plan standard), codebase details (`egm-codebase-details`, technical accuracy
and reuse, with the baseline at `8d73b47` and the implementation in the worktree) and style
(`egm-style`).

Deviation from the skill's order: stage 9 ran in parallel with stages 7 and 8 instead of
after them, to fit the session's time box. The code already existed (the maintainer allowed
it in a draft pull request before acceptance), so the reviewers judged the plan against
code that had been written. Where a finding was already fixed in the worktree copy, the
reviewer said so; the resolution (`goldfish_review_report.md`) marks it.

## Implementation readiness (egm-implementation-readiness)

Verdict: fails the Zero-Decision Rule. No Blocker, 8 Major, 9 Nit.

- **IR-M1 (Major). The clone version rule and Bootstrap.** Where X.Y.Z comes from when the
  owner names a clone and no version; `VERSION` was defined only for the download path; an
  untagged clone cannot be used once `--to` is always passed; Bootstrap follows the
  unpacked copy of `SKILL.md`, whose Phase 3 (for an older release) drops `--to`; nobody
  deletes Bootstrap's zip; `test_skill_path.py` parses Phase 1 and 3 lines, so it is the
  done criterion of the skill tasks.
- **IR-M2 (Major).** The D3 route never reaches the owner on an up-to-date plan: Phase 3
  sends "Up to date" straight to Phase 8, and Phase 4's list of warnings lacks the new ones.
- **IR-M3 (Major).** On a same-version base, `.kb-onboard.json` is never committed when the
  owner merges by hand or declines: the plan is up to date and `apply` stops.
- **IR-M4 (Major).** The plan does not say which keys are conditional flags; a string
  `"false"` keeps a block.
- **IR-M5 (Major).** The stale-reference scan is underspecified: token grammar, the
  "known" set (author paths would be flagged), the "target" set, the folder rule,
  `renamed_to` candidates and the command mapping, placement.
- **IR-M6 (Major).** No test for "graft's own lines" byte for byte; the only source of the
  bytes is an inline code span with escaped backticks.
- **IR-M7 (Major).** No file allowlist; several tasks name no file; the proposal's Impact
  list does not match the tasks; existing assertions the tasks flip are not named.
- **IR-M8 (Major).** No commit boundaries; the CHANGELOG rule contradicts task order; 4.2
  before 4.3 leaves the suite red.
- **IR-N1-N9 (Nit).** 1.3 passes before the fix (a pin); 2.1's fixture is ambiguous; the
  untagged warning text; 3.1's precondition (null output hashes); the check's message and
  docstring; stale `fetch` and `provenance` docstrings; no skill text for the stale
  warning; Phase 1's temp-folder note and the unverified-source wording; "one entry per
  fix" is ambiguous.

## Codebase details (egm-codebase-details)

Verdict: not ready as written. 1 Blocker, 7 Major, 11 Nit. The reviewer noted that the
frozen target was older than the worktree copy, and said where the worktree already fixed
a finding.

- **CD-B1 (Blocker).** The Context claimed `plan` resolves a clone's version from `HEAD`,
  not from what `fetch` read. Without `--to` both make the same call; the gap is
  `cmd_fetch` naming the working tree's engine. (Fixed in the worktree copy.)
- **CD-M1 (Major).** The plan left out the `finish` change the implementation needed (an
  untracked `.kb-onboard.json` keeps a git base's plan pending); Risks was then false; a
  base that keeps the file untracked on purpose is never up to date until it commits it.
- **CD-M2 (Major).** D5 promised folder matching the code does not do, and omitted the
  owned-only filter.
- **CD-M3 (Major).** The adoption scan reports names that release R has not shipped yet:
  the history index covers states after R. Limit "known" to R's history with `older()`.
- **CD-M4 (Major).** For a `writable` file (untouched, not requested) the Phase 7 hand edit
  of stale names ends the proof that it is untouched, so later upgrades only propose. The
  fix there is its re-render.
- **CD-M5 (Major).** File boundary: no Create/Modify list; files changed that no task
  lists (`test_adopt.py`, skill Phases 3 and 7).
- **CD-M6 (Major).** Decisions the implementer had to make: `flags`, the adoption sentence
  and the meaning of the mark in an adoption, the D5 regexes.
- **CD-M7 (Major).** No task for the MODIFIED requirement "Up-to-date instances and
  downgrades".
- **CD-N1-N11 (Nit).** Pins that pass before the fix; CHANGELOG timing; a test that claims
  a diff but checks none; `StaleReferenceTest.TEXT` cannot catch a regression of the URL
  lookbehind or the trailing-dot strip; the test helper `ignored_by` re-parses
  `check-ignore` and breaks on a Windows global-excludes path; "each one is a proposal" is
  not true for a stamped base that lost its values; flags must be written as JSON
  booleans; an adoption lists the source's keys, not R's; D1's folder naming and the module
  docstring; paths with `./`, backslashes or `~/`; Bootstrap `VERSION` for a clone.
- **Checked and correct:** `cmd_fetch` for a git source, `needed_keys`, D4's `record`, D2,
  `unignored_excludes`, and the `.gitignore` lines (equal to what graft appends).

## Style (egm-style)

Verdict: no Blocker, 5 Major, 11 Nit. Over-compression: several tasks are noun phrases with
no verb.

- **PS-M1 (Major).** 2.1 "a clone past its tag reports no tag" is false when `HEAD`'s
  manifest still has the tagged version; name the fetch arguments and the clone's state.
- **PS-M2 (Major).** 5.1 schedules every CHANGELOG entry last, against the preamble and
  `CONTRIBUTING.md`.
- **PS-M3 (Major).** 3.4 "does not record" reads as "has no entry"; D4 compares three
  fields.
- **PS-M4 (Major).** 4.3 does not quote graft's lines; the only quote is in an inline code
  span with backslashes.
- **PS-M5 (Major).** Section 3's heading files D5 under bases without render inputs, while
  D5 applies to every upgrade and adoption.
- **PS-N1-N11 (Nit).** The preamble's caveat about Q1/Q2; "commit by path" is not a
  `CONTRIBUTING.md` rule; "figures" is ambiguous; 1.1's setup and expectation; 1.3 is a
  pin; implementation tasks without verbs (1.2, 2.2, 3.2, 3.7); 3.1's wording; 3.3's arrow
  notation; 4.1's referents; 4.2's "it"; file names without paths; "Release notes" for a
  section that edits `[Unreleased]`.
