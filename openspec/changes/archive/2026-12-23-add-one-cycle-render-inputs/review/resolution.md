# Plan review: resolution

Four reviewers without context read only this change's files (`proposal.md`,
`design.md`, both spec deltas, `tasks.md`), each in one role: design (DE), structure (ST),
style and readability (SY), cold comprehension (CO). Their reports are kept as written in
`design_report.md`, `structure_report.md`, `style_report.md` and
`comprehension_report.md`.

## Counts

| Reviewer | Findings | Of them major | Questions |
|---|---:|---:|---:|
| Design (DE) | 15 | 2 | 1 |
| Structure (ST) | 15 | 3 | 1 |
| Style (SY) | 33 | 10 | 2 |
| Comprehension (CO) | 17 | 1 | 2 |
| **Before merging** | **80** | **16** | **6** |

After merging the findings and questions that name the same problem: **44 items**
(R1-R44 below), all 86 raw entries accounted for. Verdicts: 40 fixed in full; 4 fixed with
one part contested (R1, R2, R10, R14) and one alternative recorded instead of adopted
(R26). Every fix is applied in the files named in its row; "code" and the tests named
land in the commit that implements this change, after the commit of this resolution.

## Scope

No reviewer question changes the scope the maintainer set on 2026-12-08 (both halves of
`fix-upgrade-trial-findings` Q1, in a change of their own). Each question is answered
inside that scope, following the reviewer's own recommendation:

- CO-Q1 (which route governs the first upgrade under the base's `0.6.1` skill text): R7.
- CO-Q2 (the decisions' `"values"` with `--values`): R6.
- ST-Q1 (the skill's part of the route as a requirement): R19.
- SY-Q1 (does a hand merge stay): R13.
- SY-Q2 (default re-render in the route): R44.
- DE-Q1 (a take in an adoption): R26, not adopted.

The work therefore went on to code; none of these waits for the maintainer.

## Items

Places: P = `proposal.md`, D = `design.md`, U = `specs/template-upgrade/spec.md`,
A = `specs/template-adoption/spec.md`, T = `tasks.md`.

| Item | Raw entries | Verdict | What was done (applied) |
|---|---|---|---|
| R1 | CO-3, ST-7, SY-1, SY-13, DE-11 | FIX; renames inside MODIFIED blocks CONTESTED | Old-route scenarios now say whose hand acts: "Proposal taken whole" is "the hand copy, which the engine still supports"; "Values saved on the source's version" has "the owner wrote by hand" and "without a take"; "Values saved, dry run again" says "the route the engine still supports" and that a `null`-hash file can be taken; "Output hash not recorded" says "unless the decisions take its proposal". The body of "Rendered files are re-rendered …" points at the take requirement instead of restating it. ADDED scenarios renamed ("Base that already has .kb-onboard.json", ".gitignore line that ignores .kb-onboard.json"). Contested: renaming a scenario of a MODIFIED block, or the requirement's title. `openspec validate --strict` refuses a MODIFIED block that drops a scenario name ("omits scenario(s) the current spec still has"), and the title still names the default; D2 "The spec's names stay" records this. (U, D) |
| R2 | CO-2 | FIX; rename CONTESTED | "Hand-edited rendered file" (adoption) says "(not provably untouched)" and "which the owner can take whole"; the Terms define "edited by hand" and "not provably untouched". Rename refused by the validator, as in R1. (A, D) |
| R3 | CO-4, ST-2 | FIX | One list of the conditions for a file that can be taken, in D2: an upgrade, `null` output hash, rendered in full and different (a `null`-hash file equal to its rendering is `current` and recorded without a take), no link, tracked in a git base. The spec states the same conditions; the proposal points at D2. (D, U, P) |
| R4 | DE-1, DE-5, ST-10, CO-10 | FIX | `apply` refuses a `"take"` on an up-to-date plan and names `--rerender` instead of dropping it; an up-to-date plan names each file that a `--rerender` plan could take; an adoption onto the source's version names `--rerender` in its warning and in its refusal of `"take"`. The skill acts on what the plan says, not on memory. Tests: `TakeTest.test_a_take_on_an_up_to_date_plan_names_rerender`, `ValuesFileTest.test_refresh_requested_on_the_sources_version`, adoption tests. (D D3, U, A, code) |
| R5 | DE-6, CO-6 | FIX | The guard moved into the engine: a plan pending only for a take (`take_only`) writes nothing, not even the stamp, when nothing is taken. "Reject" is defined (Terms: `"approve": false`, or no `apply`); the Phase 7 rule in the skill is gone. Test: `TakeTest.test_a_refresh_on_the_sources_version_takes_the_proposal`. (D D3, U, code) |
| R6 | CO-5, DE-3, SY-23, CO-Q2 | FIX | The decisions' `"values"` may add a key, never change one the plan rendered with (the plan's `values`, or `.kb-onboard.json` when a file is taken); a change stops `apply` with "correct the values file and plan again". Test: `TakeTest.test_the_decisions_add_values_but_never_change_them`. (D D1, D2, U, code) |
| R7 | CO-1, DE-4, CO-Q1, SY-29 | FIX | The warning says "Do not write .kb-onboard.json into the base first"; Risks names the first upgrade under the `0.6.1` skill text and what an agent that follows the old text still gets; Migration Plan speaks of "the first release that ships this change" and defines Bootstrap's part. (D, code) |
| R8 | DE-2 | FIX | In a git base a file git does not track cannot be taken (the plan marks it, the summary says why, `apply` checks again): `apply` makes no backup there. Tests: `ValuesFileTest.test_a_file_git_does_not_track_is_not_taken`. Alternative C (a backup in a git base) recorded and rejected. (D D2, U, code) |
| R9 | CO-16, DE-7 | FIX | `plan` refuses `--values` when git tracks a `.kb-onboard.json` deleted from the working tree, and says `git restore .kb-onboard.json`. Test: `ValuesFileTest.test_values_tracked_but_deleted_are_restored_not_replaced`. (D D1, U, code) |
| R10 | DE-8 | FIX; warning about unused keys CONTESTED | The summary shows each value `apply` will save (`KEY = "value"`); the skill completes the values file and plans again when a key is still missing. Contested: a warning for keys no template uses; the key that was meant is already named as a missing value (D1 Alternative D). (D, code) |
| R11 | DE-9 | FIX | Without values, an adoption lists the keys of R's templates and of the source's; with values that leave R's rendering short, the summary names the keys. Scenario "Keys of both releases". (D D1, A, code) |
| R12 | DE-10 | FIX | New risk, and a check: when the values do not reproduce a proven-untouched file whose template did not change, the plan warns. Test: `ValuesFileTest.test_values_that_do_not_reproduce_an_untouched_file_are_named`. (D, U, code) |
| R13 | CO-8, SY-8, DE-12, SY-Q1 | FIX | Terms define the hand copy (no longer offered by the skill, kept in the engine) and the hand merge (stays; the file keeps its `null` hash). The warning says what a hand merge costs ("later upgrades still only propose"). (D, P, code) |
| R14 | CO-7, CO-11, CO-12, CO-13, CO-14, CO-15, SY-2, SY-11, SY-12, SY-14, SY-16, SY-17, SY-28 | FIX; renaming spec terms CONTESTED | `design.md` Context opens with Terms: phases as a list, Bootstrap, engine, source, on the source's version, R, instruction files = rendered files, values = render inputs, rendered in full, stamp, output hash, proven untouched / not provably untouched / edited by hand, proposal, plan and its temporary folder, decisions file with its keys and how a re-render is requested (`--rerender` and `"rerender"`), reject, up to date / pending, cycle, hand copy, hand merge; owned file and postimage in the Facts. The proposal points to them. Outside decisions are written as `fix-upgrade-trial-findings` D3/D4/Q1 with a summary. `L` and `verified` replaced by plain words. `.gitignore` "rule" written as "a `.gitignore` line". Contested: replacing "instance" and "rendered files" inside MODIFIED blocks; the main spec uses them, and the Terms state the synonyms. (D, P, U) |
| R15 | ST-1, ST-4, ST-9, DE-13, SY-31 | FIX | `tasks.md` rewritten: D1's `apply` half is in group 1 (1.2, 1.5); tests split into sub-items that name their scenarios; every behaviour with code has a test; the preamble says groups 1-5 land in one commit with the CHANGELOG entry. Decisions table: D1 → 1, 6; D3 → 3, 5; D4 names its requirement and says the skill has none. (T, D) |
| R16 | ST-3 | FIX | "Values passed with --values" and the new "Values passed on the source's version" pin the base to the source's version; both tests fail with the rule removed (checked by removing `values is None` from the rule: 2 failures). (U, T, tests) |
| R17 | ST-5 | FIX | New scenarios: "Values file without a JSON object", "Path outside the plan under "take"", "File without a full rendering under "take"", "Proposal of content/WRITING_STYLE.md taken", "Values in the decisions with --values", "One cycle for a base without render inputs". (U) |
| R18 | ST-6 | FIX | Tests added: the commit adds `.kb-onboard.json` (`test_values_saved_without_a_take`, end to end); a link at the dry run refused (`TakeLinkTest`); the base byte-identical after the adoption dry run (adoption test); adoption onto the newest release then `--rerender` and take (`test_a_refresh_on_the_sources_version_takes_the_proposal`); `.kb-onboard.json` created after the dry run (`test_values_created_in_the_base_after_the_dry_run`); the takeable summary line and "wrote" (`test_the_summary_says_how_to_take_a_proposal`, `test_a_proposal_taken_is_written_and_recorded_in_the_same_stamp`). (T, tests) |
| R19 | ST-8, ST-Q1 | FIX | The two guards that lived only in the skill are now engine behaviour under spec (R4, R5). The main spec's "Dry run by default" already states the approval rule with no exception, so no MODIFIED block is needed for it; D4 says the skill's per-file question is skill text that no requirement covers. Task 5.2 resolved: `test_skill_path.py` reads Phase 3's command lines, so the `--values` dry run is described in prose. (D, T) |
| R20 | ST-11, SY-5 | FIX | The up-to-date rule is a list of conditions, with "no instruction file whose re-render was requested is proven untouched" and "if the plan was made with `--rerender`, it holds no proposal the decisions can take". (U, D) |
| R21 | ST-12, SY-32 | FIX | Non-goals live in the proposal only ("as in the proposal, plus a release"); the rollout note only in Migration Plan, with Impact pointing to it; the takeable conditions only in D2. (P, D) |
| R22 | ST-13, CO-9 | FIX | "Cycle" defined; Goal 1 scoped to a stamped base, with the count (two dry runs, one review table, one `apply`, one commit) and the unstamped base's two cycles; the proposal gives the new count. (D, P) |
| R23 | ST-14 | FIX | D4 gains Alternatives A (take by default) and B (one take question for all files); Open Questions says D1-D4. (D) |
| R24 | ST-15 | FIX | Impact names `test_skill_path.py` and `tests/run_skill_tests.py`; the refusal cases are the same in D1, the spec's scenarios and the tests (a missing file and bad JSON are tested). (P, U, tests) |
| R25 | DE-15, SY-30 | FIX | Goal 1 scoped (R22); D2 says `apply`'s uncommitted-work check covers only the files taken; the values file goes in the plan's temporary folder, which Phase 8 deletes; a UTF-8 byte-order mark is accepted (test); `"take"` paths match exactly as the plan writes them, and a path named twice is refused (test). (D, code) |
| R26 | DE-14, DE-Q1 | FIX by recording; the alternative itself is not adopted | D3 Alternative D: an adoption that takes a proposal, rejected because the adoption requirement keeps an adoption to the stamp and the owned files, and D3 is needed anyway for a take declined earlier. Follows the reviewer's recommendation. (D) |
| R27 | SY-3 | FIX | "`undo` deletes the file if it still holds what `apply` wrote" / "restores that copy if the file still holds what `apply` wrote". (D, U) |
| R28 | SY-4 | FIX | "SHALL write the result in exactly two cases: …". (U) |
| R29 | SY-6 | FIX | "The adoption sets each instruction file's stamp entry by comparing the file with R's rendering". (D) |
| R30 | SY-7 | FIX | "Without `--rerender`, the up-to-date rule stays as it is." (D) |
| R31 | SY-9, CO-17 | FIX | "in a base without git, `undo` …" everywhere. (P, D) |
| R32 | SY-10 | FIX | D2's write described in three sentences, with the two hashes named in plain words. (D) |
| R33 | SY-15 | FIX | `--values <file>` everywhere. (P, D, T) |
| R34 | SY-18 | FIX | "Rejected:" for every alternative; D1 Alternative A says "If the owner rejects the plan". (D) |
| R35 | SY-19 | FIX | Printed lines reworded: "a proposal (see --diff); apply writes it whole only if the decisions list it under "take"" and "Values from --values, which apply saves to .kb-onboard.json: KEY = "value", …". (D, code) |
| R36 | SY-20 | FIX | Warning reworded: "a file without that note may be just as out of date", the key note outside the key, "repeat this dry run", parallel clauses, adoption text with the release number and no dangling participle. (D, code) |
| R37 | SY-21 | FIX | The Q1 paragraph rewritten with two parallel additions and the decision's date. (P) |
| R38 | SY-22 | FIX | Phases as a numbered list; the stamp's three things; adoption defined as a process; the dry run's link check and the rendering sentence split; the `"take"` refusals as a bulleted list. (D) |
| R39 | SY-24 | FIX | Actors named: "the agent writes the values", "the owner can take each proposal", "the plan says to plan that upgrade with `--rerender`". (P, D) |
| R40 | SY-25 | FIX | "A proposal is the plan's fresh rendering of an instruction file that `apply` does not write unless the owner takes it"; "the file stays as it is, and its rendering stays a proposal". (D, P) |
| R41 | SY-26 | FIX | "SHALL list the keys …, with each flag marked as true or false"; "shown as a proposal with its diff, which the decisions can take"; "later upgrades show a proposal for it, which the owner can take whole". (U, A) |
| R42 | SY-27 | FIX | D2's WRITING_STYLE and Alternative A bullets rewritten as suggested. (D) |
| R43 | SY-33 | FIX | "the stamp that `apply` writes"; the `takeable` list; "listing it under `"take"`"; "byte-identical to before the dry run"; "What the plan and the skill say"; "Two kinds of base end up here"; the table's D4 row. (P, D, U) |
| R44 | SY-Q2 | FIX | The route's second dry run re-renders "as usual (`AGENTS.md` when its template changed, the others on request)"; the warning says "re-rendered as usual". Follows the reviewer's recommendation. (D, code) |

## After the fixes

`openspec validate add-one-cycle-render-inputs --strict`: valid. Each MODIFIED block was
compared with the main spec: only the changes listed above differ.
