# Resolution of the plan review (EGM)

The review ran the full flow on `design.md`: zoom-out and inventive catalyst (stage 5),
comprehension (6), design, structure and style critics (7), intermediate zoom-out (8), and
implementation readiness, codebase details and plan style (9). Each finding below is
either fixed (PROPOSE FIX, applied in this change) or contested (CONTEST, with the
reason). Counts and the full matrix are in `consolidated_review_report.md`.

Deviations from the skill's order, each stated in its stage report:

- Stage 9 ran in parallel with stages 7 and 8, on the plan as proposed in `8d73b47`.
- Stage 8 read the design revised after stages 6-7 (the skill's intent: the mitigations).
- The code existed before the review: the maintainer allowed it into a draft pull request
  before the design is accepted. Code findings were fixed with a test that failed first.

No second rewrite followed stage 8: each of its findings got a one-line fix or a reason
here.

## Questions for the maintainer

Each has a recommendation, first. The tasks follow the recommendations.

The maintainer answered all four on 2026-12-08, each as recommended, and accepted the cost
of the `.gitignore` change below. Nothing in this change moves: its code and tasks
already followed the recommendations.

1. **Q1. A one-cycle route for a base without `.kb-onboard.json`?** `plan --values <file
   outside the base>` (values reach the base through `apply`, so nothing changes before a
   plan is approved), and `apply` writing a file with a `null` output hash when the owner
   picks its proposal (all of `apply`'s guards, the hash recorded at once).
   - **Recommended: yes, both, in a change of their own after this one.** This change
     keeps the rule that only a file proven untouched is written, and the skill names the
     one write before approval as an exception.
   - Alternative: keep this change's route (three dry runs, two commits) for good.
   - **Decided (2026-12-08): yes, both, in a change of their own after this one.** This
     change keeps its route and the rule.
2. **Q2. Should the template's `.gitignore` list `.kb-upgrade-backup/`?**
   - **Recommended: no.** Only a base without git has the folder; the release check
     exempts it, and the template's file stays equal to graft's version of it.
   - Alternative: add it; bases with graft's lines then get a question about `.gitignore`
     once.
   - **Decided (2026-12-08): no.** The release check keeps the exemption.
3. **Q3. Keep D5, the scan of instruction files for removed paths and commands?**
   - **Recommended: keep it**, narrowed to full file paths and commands the template once
     owned, because the trial's stale names were exactly these and, without values, there
     is no diff that would show them.
   - Alternative: drop it for one sentence in Phase 7 and rely on the diff once values
     exist.
   - **Decided (2026-12-08): keep it, narrowed** as D5 states.
4. **Q4. Should `plan` check that its own engine files equal the source's, and warn on a
   mismatch?**
   - **Recommended: yes, as a warning, in a change of its own.** It is the one guard that
     also covers hand runs, a stale copy of the skill and a tag moved between `fetch` and
     `plan`; this change removes the cause for clones.
   - Alternative: rely on D1 and the skill.
   - **Decided (2026-12-08): yes, as a warning, in a change of its own.** This change has
     no engine check.

Not a question, but a cost to see before accepting: changing `.gitignore` at all (D6, or
any other fix of finding 4) asks every base with its own lines in `.gitignore` about the
file once. The `CHANGELOG.md` entry says to answer `keep`. **Accepted (2026-12-08).**

## Stage 5: zoom-out and inventive catalyst

- **ZO-1 CONTEST → Q3.** D5 stays, narrowed: full file paths and commands, owned paths
  only, starter notes excluded, an untouched file pointed to its re-render.
- **ZO-2 FIX.** An untracked `.kb-onboard.json` keeps a git base's plan pending (D4);
  `test_apply.py` covers the merge-by-hand branch on the source's version.
- **ZO-3 FIX.** X.Y.Z defaults to the clone's newest `v*` tag (D1, skill Phase 1).
- **ZO-4 FIX.** The release check reads rules with `planner.ignore_rule`.
- **ZO-5 CONTEST.** The general rule stays: the gap is a class (a folder no release ships
  that a base still shows), and its one exemption is named (Q2).
- **ZO-6 FIX.** The route points the agent to the source's `brain-onboard` skill.
- **ZO-7 FIX.** The folder name format, the round bound and command lines left the design;
  the truthy placeholder and "only template-shipped paths" stay.
- **IC-1 → Q1.** Deferred to a change of its own, with the guard list in Q1.
- **IC-2 CONTEST → Q4.**
- **IC-3 FIX.** An adoption's warning says that values saved before `apply` let it record
  a file that equals R's rendering.
- **IC-4 FIX.** Phase 7 offers to replace stale names item by item, on the owner's yes.
- **IC-5 FIX.** A Risks entry, and the note for a future `.gitignore` change sits next to
  the test that pins graft's lines.

## Stage 6: comprehension

All 18 FIX, in the rewrite of `design.md`: the four findings with the decisions that
answer them and a trace table (C-1); where X.Y.Z comes from, what happens without the tag
(C-2); the consent step (C-3); the route as numbered steps with who does each, and what the
mark means (C-4); a Terms list for base, owner, phases, Bootstrap, engine and `ENGINE`,
instruction files, the stamp, output hash, proven untouched, writable, requested,
adoption, R and the manifest (C-5 to C-9, C-12); statuses and the plan/apply terms the
decisions use, the rest left to `SKILL.md` (C-10, C-11); graft introduced (C-13); the
nested temp folder and who unpacks Bootstrap's zip (C-14); spec references with their file
(C-15); which bases lack `.kb-onboard.json` (C-16); the goal says keys (C-17); the BREAKING
range defined where it is used (C-18).

## Stage 7: design, structure and style critics

Design:

- **DE-M1 FIX, alternative → Q1.** The skill's rule names the exception (the values
  written before approval, what stays on a rejected plan, `undo` without git); D3 and Risks
  say the same; `plan --values` is D3's alternative C and part of Q1.
- **DE-M2 FIX.** D6 states the price (a conflict once for a customized `.gitignore`);
  Risks and `CHANGELOG.md` give the answer (`keep`); the scenario says "otherwise unedited".
  The byte-for-byte tail is pinned by `dev/test_check_manifest.py`; `content_hash` already
  folds CRLF, so a CRLF checkout matches.
- **DE-M3 FIX.** The warning marks a file "changed since the stamp recorded it" ("after
  release R" in an adoption) and says an unmarked file may be just as old; the spec delta
  and the goal say the same. Test first, then code.
- **DE-M4 CONTEST → Q4.** D1 alternative C; D1 now says Bootstrap follows the unpacked
  copy of `SKILL.md`.
- **DE-M5 FIX.** D4 weighs the narrower trigger (only a `null` or missing output hash) and
  rejects it with the reason; letting `apply` act on an up-to-date plan was already there.
- **DE-N1 FIX.** D2's `claimed_tag` alternative and a Risks entry.
- **DE-N2 FIX.** Alternative A's real reasons.
- **DE-N3 FIX.** `flags` beside `missing`, "(true or false)" in the warning, JSON booleans
  in the skill.
- **DE-N4 FIX.** Owned paths only; in an adoption, paths of R's history only. Test first.
- **DE-N5 CONTEST.** A file the plan re-renders is not scanned: the re-render's diff shows
  each stale name as a removed line before the owner can decline it, and the next dry run
  scans the file again (Risks).
- **DE-N6 FIX.** "Re-rendered if the stamp proves it untouched, and otherwise a proposal."
- **DE-N7 FIX.** A plan on the stamp's own version commits as `chore(template): refresh
  <repo> <version>` (test first), and the skill's closing message says "Refreshed".
- **DE-N8 FIX.** The Migration Plan says the skill text arrives one upgrade later and the
  plan's warning carries the route meanwhile.
- **DE-N9 FIX.** Bootstrap keeps the clone as `SOURCE` with `--to VERSION`; the zip only
  supplies the engine and is deleted in Phase 8. The Context lists the four findings.

Structure: ST-M1 (graft's lines in a fenced block), ST-M2 (D2 alternative), ST-M3 (D2
Risks entry), ST-M4 (the route in one numbered list), ST-M5 (MODIFIED "Rendered files are
re-rendered …", scenario "Render inputs missing"), ST-N3 (the exact warning as a
blockquote), ST-N4 (Q2 a question, cited by D6), ST-N5 (the Migration Plan points to D1),
ST-N6 (`604c2ad` explained, full requirement names), ST-N7 (Context facts in one form),
ST-N8 (trace table): FIX. ST-N1 FIX in part: the release check got its goal; D6 stays one
decision, as both halves answer finding 4. ST-N2 FIX: "Rejected" for a choice made, "Not
taken here … Left to the maintainer" for a deferred one.

Style: SY-M1 (nested temp folder), SY-M2 (X.Y.Z rule, one command), SY-M3 (`AGENTS.md` by
default, the others on request), SY-M4 (a base's own skill at a path the template once
used), SY-M5 (Risks rewritten to what the document supports), SY-M6 (= ST-M1), SY-M7
("the first upgrade that starts from a base already on this release") and SY-N1 to N17:
FIX in the rewrite.

## Stage 8: intermediate zoom-out

- **IZ-1 CONTEST in part.** The questions stay: the maintainer has not accepted the design,
  the brief asks for each open decision with a recommendation, and the SHALLs of Q2 and Q3
  follow the recommendations and change if the answer does. Review IDs stay as the trace to
  `review/`. FIX: D4's third alternative (a pointer to Q1) is cut, and `tasks.md` names
  Q1-Q4.
- **IZ-2 FIX.** Finding 4 says what happens today (graft edits `.gitignore`; the next
  release that changes the file asks), and the goal states the real gain.
- **IZ-3 FIX.** The untracked-values rule moved to D4; the route says the owner takes a
  proposal before approving any plan, so the route makes two commits.
- **IZ-4 CONTEST.** Stage 7 asked for these Risks entries, each one to three lines, and
  Risks is where a reviewer looks for trade-offs; cutting them would reopen ST-M3.
- **IZ-5 FIX.** The Migration Plan points to Bootstrap's route in D1.
- **IZ-6 FIX.** The note for a future `.gitignore` change is a comment in the test that
  pins graft's lines; Risks points there.
- **IZ-7 FIX.** The `renamed_to` sentence moved before the starter-note sentence; the
  skill's rules list the values before approval and Phase 7's writes together.

## Stage 9: implementation readiness, codebase details, plan style

The plan was judged against code that already existed, so most fixes are in the design,
the skill or `tasks.md`.

Implementation readiness: IR-M1 (clone version rule, `VERSION`, Bootstrap `--to`, the zip
deleted; `test_skill_path.py` passes), IR-M2 (Phase 3 relays the warnings of an up-to-date
plan; Phase 4 lists the new warnings), IR-M3 (= ZO-2), IR-M4 (= DE-N3), IR-M5 (D5 states
the known set, the target, `renamed_to` and the command mapping; folders are not checked;
the grammar lives in code with tests), IR-M6 (the byte test), IR-M7 (test files named on
the tasks; the proposal's Impact updated), IR-M8 (one commit, 4.2 and 4.3 together) and
IR-N1 to N9: FIX.

Codebase details:

- **CD-B1 FIX** (already in the worktree copy): the Context says the gap is `cmd_fetch`
  naming the working tree's engine.
- **CD-M1 FIX** (D4, Risks; a base that keeps the file untracked on purpose is pending
  until it commits it once). **CD-M2 FIX** (D5 matches the code). **CD-M3 FIX** (=
  DE-N4). **CD-M4 FIX:** the warning for an untouched file says to re-render it, Phase 4
  offers the re-render, Phase 7 never hand-edits it. Test first.
- **CD-M5 FIX in part:** tasks name their test files. CONTEST for a Create/Modify list:
  the tasks are done, and the commit is the file list.
- **CD-M6 FIX** (`flags`, the adoption sentence and the mark's meaning are in D3; D5 says
  what is checked; the regexes stay in code). **CD-M7 FIX** (the MODIFIED requirement
  exists; task 3.8 covers it).
- **CD-N1, N2, N4-N7, N9-N11 FIX:** pins labelled; one commit; `StaleReferenceTest` now
  covers a URL ending in a removed command and a removed path before a full stop; the test
  helper reads rules with `planner.ignore_rule`; the warning text; JSON booleans; the
  module docstring; `./`, backslash and `~/` paths in Risks; Bootstrap `VERSION`.
- **CD-N3 CONTEST.** The proposal-with-a-diff path is checked end to end in
  `test_adopt.py` (payload file and `--diff` output); repeating it in `test_planner.py`
  adds nothing.
- **CD-N8 CONTEST.** An adoption lists the source's keys, not R's. A key R needs and the
  source no longer has leaves that file's hash `null`, which is the behaviour before this
  change (later upgrades propose); keys are added far more often than removed.

Plan style: PS-M1 (2.1 names the fetch and the clone's state), PS-M2 (one commit; 5.1 a
check), PS-M4 (graft's lines in a fenced block in the design, pinned by a test), PS-N1,
PS-N2, PS-N10 (test files named) and PS-N11 (section 5 renamed): FIX. PS-M3, PS-M5 and
PS-N3 to N9 CONTEST: the tasks are done and checked; D4 states the three fields PS-M3
asks for, section 3's heading names D5 next to D3 and D4, and rewording finished tasks
would change no outcome.
