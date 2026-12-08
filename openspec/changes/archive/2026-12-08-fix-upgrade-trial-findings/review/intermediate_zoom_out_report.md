# Stage 8: Intermediate Zoom-Out (EGM)

Target: `design.md` as revised after stages 5-7 (473 lines; FeatureRange: the whole
file), by `egm-zoom-out`, with `zoom_out_report.md` (stage 5) and the stage 6-7 reports in
context. Lens: did the mitigations of stages 6 and 7 add complexity, scope or ceremony the
change does not need? Line numbers refer to that revision.

Deviation: the reviewer read the design while the code was being brought in line with
it, so it found the warning text and `SKILL.md`'s rule still in their old form. Both were
changed before the commit (resolution, DE-M3 and DE-M1).

Verdict: no Blocker. Approve with changes: in substance the stage 6-7 mitigations are
proportionate, but the revision repeats itself (open questions, Risks, Migration Plan),
misstates D6's premise, and hides a rule in the route. 3 Major, 4 Nit.

- **IZ-1 (Major). The open questions are mostly not open, and Q1's argument appears in
  five places** (lines 127-128, 168-173, 273-283, 308-309, 343-346, 392-401, 446-473). Q2
  and Q3 are already SHALLs in the spec deltas and in the code; Q1 and Q4 recommend "a
  change of its own" and are follow-ups. Q1's list of guards is repeated by alternatives B
  and C, a D4 pointer, a Non-Goal and two Risks. Review IDs mean nothing to a cold reader,
  and `tasks.md` still said "(Q1, Q2)". Fix: a "Follow-ups" section with Q1 and Q4 one line
  each, B and C merged as "Deferred (Q1)", D4's third alternative cut, Q2 as a rejected
  alternative in D6, Q3 cut, review IDs replaced by one citation of `review/`.
- **IZ-2 (Major). D6's cost contradicts its stated benefit** (lines 16-18 and 121-122
  against 356-362). Finding 4 said a base with graft's lines "gets a question about that
  file at every upgrade", while the price paragraph (and `planner.py`) say that today such a
  base gets a silent `keep (yours)`. Fix: restate finding 4 as the proposal does ("the next
  upgrade that changes `.gitignore` asks"), and Goal 5 as the real gain.
- **IZ-3 (Major). Route step 3 hides a decision, and read literally it takes three
  commits** (lines 255-258, 399-401, 405-408, 144). The rule "an untracked
  `.kb-onboard.json` keeps the plan pending" changes the requirement D4 owns, and it sits
  in D3's route; steps 3-5 read as three commits while Risks says two. Fix: move the rule
  into D4, and say the owner does step 4 before approving any plan.
- **IZ-4 (Nit). Most Risks repeat the Decisions** (386-387, 389-391, 392-398, 405-408,
  409-412, 413-414, 418-419; 427-428 is not a risk). Fix: one-line pointers where stage 7
  asked for an entry, cut the other repeats, merge D2's two paragraphs.
- **IZ-5 (Nit). The Migration Plan re-spells the Bootstrap clone route** (178-188 against
  439-444; ST-N5 still open), and line 161 adds a `git tag --list` command line. Fix: point
  to D1, leave command lines to `SKILL.md`.
- **IZ-6 (Nit). Instructions for future releases sit in an archived design** (423-426).
  Fix: put the note next to the test that pins graft's lines, or next to the check in
  `CONTRIBUTING.md`.
- **IZ-7 (Nit). Wording for a cold reader.** Lines 325-327: "It gets its new name …" now
  attaches to the starter note. Line 251: "the one write before the owner approves a plan"
  clashes with the skill's "the one write outside a plan"; list both in one rule.

Not flagged: D4's wider trigger (one comparison; a narrower rule would need more code).
