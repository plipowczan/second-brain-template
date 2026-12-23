# Structure review

## Findings

### ST-1 (major) — D1's apply half is implemented and tested in task group 2, and the table hides it
- Where: design.md, Decisions table (D1 row, "1, 4, 6"); tasks.md, 1.2, 2.1–2.3, 2.5
- Finding: D1 has two halves: `plan --values`, and `apply` saving `.kb-onboard.json` with every guard. The table maps D1 only to tasks 1, 4 and 6. The apply half is built in 2.5 ("`.kb-onboard.json` written from them") and tested only inside the `"take"` tests: 2.1 ("together with `--values`…", "a rejected plan made with `--values`…"), 2.2 (rollback of `.kb-onboard.json`) and 2.3 (`backup.json` and `undo` of `.kb-onboard.json`). Test 1.2 asserts "and `apply` saves them", but nothing in group 1 makes that pass, so it stays red until 2.5. An implementer working group by group gets a red D1 group and cannot tell from the table that D2's tasks carry D1. Also, no test saves values without a take: the spec scenario "Values passed with --values" (apply writes `.kb-onboard.json`, commit adds it) is only ever exercised together with `"take"`.
- Suggested fix: Move the apply side of D1 into group 1. Add a 1.x test: an upgrade with `--values` and no `"take"`, where `apply` writes `.kb-onboard.json`, `commit` adds it, rollback removes it, and without git `backup.json` lists it and `undo` deletes it. Move the `cmd_apply` values helper from 2.5 into a 1.x code task. Leave in group 2 only what concerns the taken file. If you keep the current split instead, change the D1 row to "1, 2, 4, 6" and move 1.2's apply assertion to group 2.

### ST-2 (major) — Spec and design define different sets of takeable files
- Where: specs/template-upgrade/spec.md, ADDED "Apply writes a proposal the owner takes" (body: "the stamp records `null` …, the plan rendered it in full, and no link"); design.md D2 ("true when its status is `edited`, … `null` …, and no link"); proposal.md What Changes ("not provably untouched")
- Finding: A `null`-hash file that equals its fresh rendering has status `current`, not `edited`. The spec's own scenario "Proposal taken whole on the source's version" covers that file. By the spec's conditions it can be taken: it was rendered in full, has a `null` hash and no link. By the design it is not `takeable`, so `"take"` of it stops `apply`. A test written from the spec would fail against an implementation that follows the design. The proposal sides with the design, so the spec is the odd one out.
- Suggested fix: Restate the spec condition the way the design states it, e.g. "only when the stamp records `null` as its output hash, the file differs from the plan's full rendering, and no link is on its path". Add a scenario for `"take"` of a `null`-hash file that equals its rendering, stating the outcome you choose, and give it a test in 2.1.

### ST-3 (major) — The "not up to date while values wait to be saved" rule has no test that can fail
- Where: specs/template-upgrade/spec.md, ADDED requirement 1 (scenario "Values passed with --values") and MODIFIED "Up-to-date instances and downgrades" (new clause "no values passed with `--values` wait to be saved"); tasks.md 1.1
- Finding: The design (Context, "The up-to-date rule") says a plan can be up to date only on the stamp's version. Neither the scenario nor test 1.1 pins the fixture to the source's version. On an older stamp the plan is pending anyway, so "is not up to date" passes before the code exists, against the tasks' own test-first rule. That source-version base is exactly the case Alternative B of D1 is about. The rewritten Up-to-date requirement also gains this clause without a scenario of its own, while the D3 clause next to it gets one ("Refresh requested on the source's version").
- Suggested fix: Add to "Up-to-date instances and downgrades" a scenario "Values passed on the source's version": the stamp and source name the same version, there is no `.kb-onboard.json`, everything else is current, and the plan is made with `--values`. THEN the plan is not up to date, and after `apply` and `commit` the next dry run is up to date. Change 1.1 to "is not up to date on the source's version".

### ST-4 (minor) — The D3 and D4 rows of the traceability table point at the wrong tasks or at nothing
- Where: design.md, Decisions table (D3 row "3, 6"; D4 row "the requirements above (texts); the skill")
- Finding: 6.1 never runs `--rerender`, so it does not trace to D3. D3's skill part (Phase 7: add `--rerender` after an adoption onto the source's version, and reject a plan with nothing taken) is in 5.1, which the D3 row leaves out. The D4 row names no requirement, so a reader cannot check which requirement texts D4 changed. They appear to be "A base without render inputs is told …" plus the summary lines that D1 and D2 own.
- Suggested fix: Set D3 to "3, 5". Either drop 6 from D3, or add a D3 case to 6.1 (see ST-6). For D4, name the requirement ("template-upgrade: MODIFIED 'A base without render inputs is told …'") and write "skill: no requirement" explicitly, or point at the requirement ST-8 proposes.

### ST-5 (minor) — SHALL clauses and new behaviours with no scenario
- Where: specs/template-upgrade/spec.md and design.md D1/D2, against the scenarios
- Finding: These normative points have no scenario:
  - "a file that is not a JSON object" (ADDED requirement 1).
  - "Any other path under `"take"`" for a path that is not an instruction file of the plan (ADDED requirement 2). Test 2.1 covers it, but no scenario does.
  - "the plan rendered it in full", i.e. `"take"` of a `missing-values` file.
  - The new exception in "Notes are never touched" ("or took its proposal"). Its only scenario covers the no-exception case, and no test takes `content/WRITING_STYLE.md`.
  - The decisions' `values` on top of the plan's `values` (design D1, task 2.5, skill Phase 5). There is no scenario and no test.
  - The goal of the change itself: values saved and a file taken in one `apply`, in one commit. Tasks 2.1 and 6.1 test it, but no scenario requires it.
- Suggested fix: Add one scenario for each:
  - "Values file is not a JSON object" (refuses, nothing changed).
  - "Path outside the plan under take".
  - "File without a full rendering under take".
  - "Proposal of `content/WRITING_STYLE.md` taken" under "Notes are never touched".
  - "Values in the decisions with --values", stating which value wins.
  - "One cycle for a base without render inputs" (plan `--values`, `apply` with `"take"`, one commit holding both files, next dry run up to date).

  Name each scenario in the task that tests it.

### ST-6 (minor) — THEN clauses with no test
- Where: tasks.md 1.1, 1.2, 2.1, 2.2, 3.1, 6.1, against the scenarios
- Finding:
  - "Rule that ignores the render inputs": "…and the commit tracks the file". Test 1.1 checks only the warning.
  - "Instruction file behind a link": "a `"take"` of it stops `apply`". Test 2.2 covers only a link made after the dry run, and 2.1's list of refusals does not include a link that was there at the dry run.
  - Adoption "Values passed to an adoption": "nothing in the base changes before `apply`". Test 1.2 does not assert it.
  - "Refresh requested on the source's version": "so that `apply` can write the proposal the decisions take". Test 3.1 stops at the plan. Nothing runs adoption onto the newest release, then an upgrade with `--rerender` and `"take"`, which is the case proposal bullet 3 names.
  - Design D1 says `stale_paths` refuses a `.kb-onboard.json` created after the dry run. Nothing tests it.
  - Design D2 lists taken files under "wrote" and gives them their own summary line (`render_note`). Tasks 2.4 and 2.5 implement both, but no test reads them.
- Suggested fix:
  - Add "commit tracks an ignored `.kb-onboard.json`" to 1.1 or to 6.1.
  - Add "take of a file that was a link at the dry run" to 2.2.
  - Add "base byte-identical after the adoption dry run" to 1.2.
  - Add to 6.1, or to a new 3.x, an adoption onto R = source with `--values`, then `plan --rerender`, `apply` with `"take"`, `commit`.
  - Add "`.kb-onboard.json` created after the dry run stops `apply`" to 2.1.
  - Add assertions on the takeable summary line and the "wrote" output to 2.1.

### ST-7 (minor) — Rewritten blocks keep wording this change makes stale or ambiguous
- Where: specs/template-upgrade/spec.md, MODIFIED "Rendered files are re-rendered …" (title; body; scenario "Proposal taken whole"), MODIFIED "Up-to-date …" (scenarios "Proposal taken whole on the source's version", "Values saved on the source's version"), MODIFIED "A base without render inputs …" (scenario "Values saved, dry run again")
- Finding: These blocks are rewritten in full, so their wording is this change's responsibility.
  - Two scenario names say "Proposal taken whole" for the hand route (copy by hand, commit, plan again). The new `"take"` scenario is called "Proposal taken in the decisions". A reader will mix the two up.
  - "an untracked `.kb-onboard.json` the agent just saved" describes the route this change removes from the skill.
  - The title still says "… and only if untouched", but the body now allows writing a file that cannot be proven untouched. The body's "or when the owner takes the proposal of a file whose output hash is `null`" also drops the conditions in ADDED requirement 2 (upgrade only, no link, file differs), so the two texts can drift.
  - "Values saved, dry run again" sits in the requirement that now tells the owner to use `--values`, and does not say it is the hand route.
- Suggested fix:
  - Rename the hand-route scenarios to "Proposal copied by hand" and "Proposal copied by hand on the source's version".
  - Change "the agent just saved" to "the owner wrote by hand".
  - Replace the body clause with "or when the decisions take its proposal as 'Apply writes a proposal the owner takes' allows".
  - Retitle the requirement through a `## RENAMED Requirements` entry (e.g. "… and only if untouched or taken"), or note in the design why the title stays.
  - Label "Values saved, dry run again" as the route by hand, which the engine still supports.

### ST-8 (minor) — The skill behaviour behind a goal and a risk mitigation has no requirement and no real test
- Where: design.md Goals (third bullet), D3 (last paragraph), D4 ("The skill"), Risks (third bullet); tasks.md 5.1, 5.2
- Finding: Several things live only in `SKILL.md` text:
  - "The owner takes a proposal only after seeing its diff, one file at a time; the default keeps the file".
  - Adding `--rerender` after an adoption onto the source's version.
  - Rejecting a `--rerender` plan with nothing taken, which is the only mitigation for the D3 risk.

  No requirement states them. Task 5.2's only check is conditional ("checked there if the test reads Phase 3's commands"), so it cannot be ticked as written. If the main spec states the skill rule "nothing in the base changes until the owner approves a plan" with the values as its exception, the delta also lacks the MODIFIED block that removes the exception. I cannot verify this from these files.
- Suggested fix: Resolve 5.2 now: either the test reads Phase 3 (then assert the `--values` line), or it does not (then drop the clause). If the main spec carries the exception, add it as a MODIFIED requirement. Otherwise add one sentence to the design saying the skill rules are not under spec. See also Questions.

### ST-9 (minor) — Task order conflicts with the CHANGELOG rule, and the checkboxes are too coarse
- Where: tasks.md preamble ("the commit that changes behaviour carries its `CHANGELOG.md` entry"); 6.2; 1.1; 2.1
- Finding: The CHANGELOG entry is the second-to-last task, so behaviour-changing commits made for groups 1–4 would lack it. Task 1.1 bundles about nine behaviours and 2.1 about twelve, each under one checkbox. A partly done test set cannot be ticked, and it is hard to see which scenario each assertion covers.
- Suggested fix: Either say in the preamble that groups 1–5 land in one commit with 6.2, or move the CHANGELOG entry into the first behaviour task and amend it as groups land. Split 1.1 and 2.1 into sub-items, one per scenario, each naming its scenario.

### ST-10 (minor) — The adoption's engine messages leave out the `--rerender` step that D3 needs
- Where: design.md D2 ("the message says to take the proposal in the upgrade that follows"), D4 (adoption addition to the warning); spec scenario "Take in an adoption"
- Finding: When R is the source's version, the upgrade that follows is up to date unless `--rerender` is passed (D3). The refusal message and the warning both send the owner to "the upgrade that follows" without saying so. The route then works only through the skill's Phase 7 text, and only D3 explains why. A reader of D2 or of the spec scenario alone ends at an up-to-date plan.
- Suggested fix: Add to both texts, in D2/D4 and in the scenario's THEN: "(with `--rerender` when this adoption is onto the source's version)". Add an assertion for it to 4.1.

### ST-11 (nit) — The Up-to-date condition list differs from the rule stated in Context
- Where: spec.md MODIFIED "Up-to-date instances and downgrades" (body); design.md Context ("The up-to-date rule")
- Finding: Context lists "no requested file is writable" among the conditions. The rewritten requirement body does not. The gap may come from the main spec, but this block is being rewritten in full.
- Suggested fix: Add "no requested instruction file can be re-rendered" to the requirement, or say in Context why the spec leaves it out.

### ST-12 (nit) — Duplicated content that can drift
- Where: proposal.md Non-goals vs design.md Non-Goals; proposal.md Impact (last bullet) vs design.md Migration Plan; the takeable conditions in proposal, design D2 and spec; "not up to date while values wait" in ADDED requirement 1 and in the MODIFIED Up-to-date requirement
- Finding:
  - The two non-goal lists already differ. The design adds "A release". The proposal's adoption bullet carries a statement of what changes ("`--values` lets it record a file…"), which is not a non-goal.
  - The rollout note is written twice, and only the design mentions Bootstrap.
  - The takeable conditions are worded three ways (see ST-2).
- Suggested fix:
  - Keep non-goals in the proposal and have the design say "As in the proposal, plus: a release".
  - Move the proposal's adoption sentence into What Changes.
  - Keep the rollout note only in Migration Plan, with Impact pointing to it.
  - Word the takeable conditions once and refer to that wording elsewhere.

### ST-13 (nit) — The proposal and goals do not give the new route's size, and the goal overstates it for an unstamped base
- Where: proposal.md Why ("three dry runs and two commits") vs What Changes; design.md Goals (first bullet)
- Finding: The proposal gives the old route's cost but never the new one (two dry runs, one review table, one `apply`, one commit). Goal 1 says "A base without `.kb-onboard.json` refreshes … in one cycle", but an unstamped base needs an adoption cycle and an upgrade cycle (proposal Non-goals, design D4).
- Suggested fix: Add the new count to What Changes. Change Goal 1 to "A stamped base without `.kb-onboard.json` …" and add "an unstamped base: one adoption cycle, then one upgrade cycle".

### ST-14 (nit) — D4 has no alternatives, although Open Questions says the choices are covered
- Where: design.md D4; Open Questions
- Finding: Open Questions says the choices are "D1-D3, each with its alternatives". D4 still contains choices: take asked per file after its diff, default no; values collected before the single review table. No alternatives are given for them, and these are the choices behind the third Goal.
- Suggested fix: Add one or two alternatives to D4 (e.g. "default yes", "one take question for all files") with the reason they were rejected, or change Open Questions to "D1–D4".

### ST-15 (nit) — Small inventory mismatches
- Where: proposal.md Impact; design.md D1 vs spec ADDED requirement 1 vs tasks 1.1
- Finding: Impact leaves out `test_skill_path.py` and `tests/run_skill_tests.py`, which tasks 5.2 and 6.3 touch. The design refuses more cases than the spec and the tests: a missing file, invalid UTF-8, and a path that "is the base" itself. Test 1.1 tests none of the three.
- Suggested fix: Add the two test files to Impact. Either list all refusal cases in the spec and in 1.1, or reduce the design to the spec's list.

## Questions for the maintainer

1. Should the skill's part of the route become a `template-upgrade` requirement with a test, or stay unspecified skill text? That part is: take asked per file after its diff, default no; `--rerender` after an adoption onto the source's version; rejecting a `--rerender` plan with nothing taken and nothing else pending. Recommendation: add one requirement with three scenarios. It is the only mitigation for D3's risk and the whole of the third Goal. Test it in `test_skill_path.py`/`run_skill_tests.py` if they read `SKILL.md`. If they cannot, state in the design that the skill is outside the specs and drop the conditional in 5.2.

## Summary

The documents divide the work correctly, and the Decisions table is a good backbone. But it misroutes D1, whose apply half lives in task group 2, and D3. Spec and design disagree on which files `"take"` accepts. The core "values keep the plan pending" rule has no test that fails before the code exists. The remaining gaps are mostly scenarios without tests, new SHALL clauses without scenarios, and rewritten spec blocks that still use the old route's wording ("Proposal taken whole", "the agent just saved", "only if untouched").
