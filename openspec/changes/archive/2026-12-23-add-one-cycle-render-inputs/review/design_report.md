# Design review

## Findings

### DE-1 (major) — A `"take"` on an up-to-date plan is dropped without a message, and the plan says it would be written
- Where: design.md, Context "The up-to-date rule" (l.34-39); D2 (l.140-143, l.152); D3 (l.184-188); template-upgrade spec, "Up-to-date instances and downgrades" (l.138-145).
- Finding: Context says `apply` returns at "Up to date: nothing to apply" before it reads any decision except `approve`. D2 says `apply` checks `"take"` "before anything else". The two orders contradict each other, and under either one a valid take on an up-to-date plan writes nothing and still reports success. That case is real. `takeable` depends only on status, the `null` hash and the absence of a link (l.140-141). So on the source's version, a plan made without `--rerender` still has a takeable entry, and that entry's summary line still says "written only if the decisions' "take" names it", yet D3 keeps the plan up to date. The spec phrase "a proposal the decisions can take" in practice means "takeable on a `--rerender` plan". Neither the plan's text nor `apply`'s behaviour makes that distinction, so the owner's explicit decision disappears.
- Suggested fix: Fix one order. `apply` validates `"take"` first. When the plan is up to date and `"take"` is not empty, it stops with "Nothing was written: this plan is up to date; plan again with --rerender to take <path>". On an up-to-date plan, the summary line of a takeable file names `--rerender` in place of "take". Add a test for this in 2.1 or 3.1.

### DE-2 (major) — Nothing shown guarantees a taken file can be recovered when git does not track it
- Where: design.md, Risks (l.261-263); D2 (l.155-161); Context "apply's guards" (l.45-50); template-upgrade spec, "Apply writes a proposal the owner takes".
- Finding: A take is the only new write in this change that can destroy content the engine cannot rebuild, because the file is by definition "not provably untouched". The stated mitigation, "git, or the backup and `undo` without git, keep the old file", holds only if the old bytes are in a commit. The backup exists only without git (l.48). The files do not say whether `dirty_paths` treats an untracked or ignored file as uncommitted work, and they do not say that instruction files are always tracked. D1 (l.121-123) already has to handle an ignore rule for another template file. Suppose `dirty_paths` covers only changes to tracked files. Then taking an instruction file that a git base does not track (never added, or matched by an ignore rule) overwrites it, no copy exists anywhere, and `commit` adds the new bytes.
- Suggested fix: State in D2 and in the requirement that, in a git base, a take requires the file to be tracked and clean. The dry run would mark an untracked or ignored file as not takeable, or `apply` would refuse it. Alternatively, `apply` backs up a taken file in a git base too. Add a test that takes an untracked `AGENTS.md` in a git base.

### DE-3 (minor) — One `apply` can write from two different sets of values
- Where: design.md D1 (l.112-114); D2 (l.155-161, l.174-175); D4 Phase 5 (l.250); tasks 2.5.
- Finding: `apply` renders with the plan's values "with the decisions' `values` on top", but a taken file is the payload, rendered from the plan's values alone. The files do not say whether the decisions' `values` may change a key the plan already has: "on top" suggests yes, while Phase 5's "add to the plan's" suggests no. If an override is allowed, `.kb-onboard.json` ends up holding a value the taken file was not rendered with, while the stamp records that file as proven untouched. `CLAUDE.md` and `WRITING_STYLE.md`, which are re-rendered only on request, then stay out of step, and no plan becomes pending to fix it. Writable files re-rendered in the same `apply` use the other set. The same gap exists without `--values`, for a takeable file rendered from `.kb-onboard.json`.
- Suggested fix: State that the decisions' `values` may only add keys that are absent from the values the plan rendered with, and that `apply` refuses an override and names the key. Test it in 2.1.

### DE-4 (minor) — The first upgrade to the new release still runs the old skill's write-before-approval route
- Where: design.md Migration Plan (l.275-280); Context "The route of 0.6.1" (l.60-65); proposal Impact (l.95-98).
- Finding: In the upgrade to the release that ships this change, a stamped base runs the new engine under its own `0.6.1` `SKILL.md`. That skill tells the agent to write `.kb-onboard.json` into the base before approval, while the new engine's warning says to put the values outside the base and pass `--values`. The design does not say which the agent follows. If it follows its skill, which is the likely case:
  - `.kb-onboard.json` exists, so `--values` is refused;
  - a rejected plan leaves the file behind, which is exactly the problem in proposal l.16-21;
  - Goal 1 ("Nothing in the base changes before the owner approves the plan") is not met for the stamped bases this change is for, in the first upgrade where they meet it.

  "Until then the plan's warning carries the route" understates this.
- Suggested fix: Do one of the following:
  - State the transition as a risk with its consequence: the old route still works against the new engine, the file can be taken using the values on disk, and the guard arrives one upgrade later.
  - Make the warning say not to write `.kb-onboard.json` into the base, and that this replaces the skill's older route.
  - Have the agent read Phases 3-4 for this route from the unpacked source skill, as bootstrap already does.

### DE-5 (minor) — When to add `--rerender` depends on the skill remembering an earlier adoption
- Where: design.md D3 (l.189-193); D4 (l.217-218, l.222-224, l.237-239, l.251-254); D2 (l.154-155).
- Finding: The skill adds `--rerender` only "in the cycle after an adoption onto the source's version that left a file not provably untouched". That requires the skill to remember the adoption across cycles, which a later session does not. It also misses other cases where, on the source's version, a take is only possible with `--rerender`:
  - an owner who declined a take in the `--values` cycle and later changes their mind;
  - a values file that lacked a key, so the file was `missing-values` and could not be taken in that cycle (DE-8).

  The engine's own messages have the same gap. The adoption warning (l.237-239) and the adoption's refusal of `"take"` (l.154-155) say "in the upgrade that follows". When R is the source's version, that upgrade is up to date unless `--rerender` is passed, and the engine knows both versions. D4 step 4, "later upgrades keep proposing", is true only once a newer release exists.
- Suggested fix: Make the trigger depend on the plan, not on memory. An up-to-date plan with a takeable entry says "plan again with --rerender to take <path>" (DE-1), and the skill adds `--rerender` when the plan says so. The adoption messages add "with --rerender" when R is the source's version.

### DE-6 (minor) — The guard against a commit that only changes the stamp exists only in the skill
- Where: design.md Risks (l.264-265); D4 Phase 7 (l.251-254); tasks 5.1.
- Finding: Suppose a `--rerender` plan is pending only because of takeable entries, and the owner takes nothing. The result is a commit whose only change is the stamp's `updated` time. The guard against this is a skill rule. The files do not say how the skill would know that "nothing else is pending", because the plan is not said to record why it is pending. An owner or agent who runs the engine directly still gets the stamp-only commit. The rule also sits in Phase 7 (commit and follow-up), although the decision is made in Phase 4 or 5 of the next cycle.
- Suggested fix: Put the guard in the engine. The plan records "pending only because of takeable entries" as a reason. When the decisions then take nothing, `apply` reports "nothing to apply" and writes no stamp. This follows D3 Alternative B's rule that up to date means nothing to apply. If the guard stays in the skill, the plan must record its pending reasons, and the rule moves to Phase 4 or 5.

### DE-7 (minor) — A `.kb-onboard.json` that git tracks but that was deleted from disk gets the wrong route
- Where: design.md D1 (l.102-104, l.121-124).
- Finding: When git tracks `.kb-onboard.json` but the file is gone from the working tree, `plan` accepts `--values`, because nothing is "at" the path, and only lists the deletion as uncommitted work. The owner reviews the whole table, and then `apply` refuses because of that uncommitted deletion. There are two ways out:
  - restore the file, after which `--values` is refused and the run starts over;
  - commit the deletion, which replaces the owner's real values with values the agent reconstructed.

  The reasoning of Alternative C (the base already has values, so use them) applies here.
- Suggested fix: `plan` refuses `--values` when git tracks `.kb-onboard.json`, and says to restore it (`git restore .kb-onboard.json`) and plan again. Add the test to 1.1.

### DE-8 (minor) — The values file is only checked for being a JSON object, and the owner approves values they never see
- Where: design.md D1 (l.103, l.109-110); D4 steps 2-3 (l.210-216); Risks (l.270-271); tasks 1.1.
- Finding: Three gaps follow from checking only "is a JSON object":
  - A key no template uses, such as a typo like `KB_NAEM`, is saved without comment.
  - The key that was meant leaves its entries `missing-values`, and those cannot be taken because the plan did not render them in full. The take then needs another cycle, and on the source's version that cycle also needs `--values`' companion `--rerender` (DE-5).
  - The summary names the keys to save but not their values (l.109-110), and gives no reason. The values are not secret, since they are rendered into `CLAUDE.md`. The owner therefore approves a write of `.kb-onboard.json` whose content the review table never shows. A flag written as the string `"false"` (Risks l.270-271) is exactly the mistake a keys-only line hides.
- Suggested fix: The summary shows `KEY = value` for each value to be saved, warns about keys no template uses, and lists keys the templates need that the file lacks. Skill Phase 3: when the `--values` plan still reports missing values, complete the values file and plan again, rather than answering in the decisions. Add the tests to 1.1.

### DE-9 (minor) — In an adoption, the files do not say whose template keys the values must cover
- Where: design.md D1 (l.106-108); D4 (l.222-224, l.237-239); template-adoption spec, "Rendered files are not written during adoption".
- Finding: In an adoption, the values serve two renderings: R's templates, to record a file that equals R's rendering, and the source's templates, for the proposals. The files do not say whose keys the adoption's warning lists.
  - If it lists only the source's keys, a key that only R's template uses leaves R's rendering incomplete, and the file gets `null`.
  - If it lists only R's keys, a key that only the source's template uses leaves the upgrade's file `missing-values`, so it cannot be taken. "Adoption, then upgrade" becomes three cycles. By then `.kb-onboard.json` exists, so `--values` is refused for the fix.
- Suggested fix: In an adoption, the warning lists every key that either R's or the source's templates need. State this in D1 and in the template-adoption requirement, and test it in 1.2.

### DE-10 (minor) — Unlisted risk: values the agent reconstructed can reach a proven-untouched file through the default re-render
- Where: design.md D4 steps 2-3 (l.210-216); Risks (l.256-271).
- Finding: The agent proposes the values by reading the current files. A file the stamp proves untouched is treated "as any untouched file". `AGENTS.md` is re-rendered by default when its template has changed, using those values, without the per-file question a take gets. A base without `.kb-onboard.json` but with recorded output hashes is plausible. D1 (l.121-123) says the old `.gitignore` ignored `.kb-onboard.json`, so a fresh clone of such a base has the committed stamp but not the values. Wrong reconstructed values would then be written by default. The Risks list does not mention this.
- Suggested fix: Add it to the Risks list. Also add a check: where the stamp's template hash equals the source's and the file matches its recorded output hash, rendering with the `--values` values must reproduce the file exactly. If it does not, the plan warns that the values differ from those the file was rendered with. The skill shows the diff of every file re-rendered with `--values` values in the review table.

### DE-11 (minor) — Spec scenarios still describe the removed route, and "hand-edited" means opposite things in the two specs
- Where: template-upgrade spec, scenarios "Values saved on the source's version" (l.159-161), "Values saved, dry run again" (l.189-191) and "Proposal taken whole" (l.116-118); template-adoption spec, "Hand-edited rendered file" (l.16-18).
- Finding: Four scenarios conflict with the design:
  - l.159-161 still says the agent "just saved" `.kb-onboard.json`, which is the write before approval that this change removes. Its THEN ("the commit adds `.kb-onboard.json` without writing `AGENTS.md`") leaves out "unless the decisions take it", although that `AGENTS.md` can be taken.
  - l.189-191 says "none is written" for `null`-hash files rendered from `.kb-onboard.json`, which can now be taken.
  - "Proposal taken whole" describes the hand copy, using the same word as the new `"take"`.
  - "Hand-edited" means a `null` hash (can be taken) in the adoption spec, but a recorded hash that differs (cannot be taken) in the upgrade spec. A test writer who goes by the names gets opposite results.
- Suggested fix:
  - Reword l.159-161 to "an untracked `.kb-onboard.json`" and add "unless the decisions take it".
  - Change l.191 to "none is written by the dry run, and each can be taken".
  - Rename l.116 to "Proposal copied by hand".
  - Rename the adoption scenario to "Rendered file that differs from R's rendering".

### DE-12 (minor) — "Merge by hand" is both removed and offered, and its cost is never stated
- Where: design.md D4 Phase 4 (l.249) and the warning (l.235); D3 Alternative A (l.195-197); template-upgrade spec, "A base without render inputs …" (l.174-175).
- Finding: Phase 4 says "The way out by hand is gone", but the warning and the requirement still offer "merge it by hand". None of the texts the owner sees says what a hand merge costs. Per D3 Alternative A, the file keeps its `null` hash for good, is never re-rendered again, and is offered for a take only on a `--rerender` plan.
- Suggested fix: Phase 4 says that copying a proposal whole by hand is no longer offered, while a partial merge by hand remains. Add that consequence to the warning's "or merge it by hand".

### DE-13 (minor) — Tasks are out of order and several behaviours have no test
- Where: design.md decision table (l.91); tasks 1.1-1.3, 1.2, 2.4, 2.5, 3.1.
- Finding: The table maps D1 to tasks 1, 4 and 6, but D1's `apply` half (saving the values, and the helper that chooses the render values) is task 2.5. Test 1.2 ("`apply` saves them") cannot pass until 2.5 exists. tasks.md requires every behaviour to have its test first, yet these have code and no test:
  - the refusals of a missing file and of invalid JSON (code in 1.3, no test in 1.1);
  - the warning for a tracked `.kb-onboard.json` deleted from disk (1.3);
  - the takeable summary line (2.4);
  - an `apply` that takes a file on a `--rerender` plan on the source's version, which is the point of D3 (3.1 tests only the plan);
  - a take on an up-to-date plan (DE-1);
  - decisions' `values` that override a key the plan has (DE-3).
- Suggested fix: Map D1 to task 2 as well, and move the test that the values are saved into 2.1, or schedule 2.5 before 1.2. Add the missing tests.

### DE-14 (minor) — Taking a proposal during the adoption is never weighed as an alternative to D3
- Where: design.md Non-Goals (l.82); D3 (l.184-204); D4 (l.222-224); proposal Non-goals (l.60-63).
- Finding: The main case for D3, and the only one the skill adds `--rerender` for, is an adoption onto the source's version. Letting an adoption take a proposal, at least when R is the source's version (where the payload equals R's rendering), would handle that case in one cycle. It would need neither D3, nor the skill remembering the adoption, nor the stamp-only guard. The design lists "writing an instruction file in an adoption" as a non-goal but never compares it with D3, so the trade-off is not shown.
- Suggested fix: Add it as D3's Alternative D with the reason for rejecting it, for example that the adoption requirement's "SHALL NOT write" keeps what an adoption can change limited to the stamp. Or adopt it (see Questions).

### DE-15 (nit) — Smaller points, folded together
- Where: design.md Goals (l.71); D2 (l.144, l.152); D4 step 2 (l.213); D1 (l.103).
- Finding:
  - Goal 1 says "a base without `.kb-onboard.json`" refreshes in one cycle, but an unstamped base needs two (proposal l.62-63).
  - A takeable file joins `write_paths`. The design does not say that `apply`'s stale and uncommitted-work checks cover only paths listed under `"take"`, so uncommitted work in a file the owner declined to take could newly block `apply`.
  - "In the temp directory or its scratchpad": Phase 8 deletes the temporary folders, not the agent's scratchpad, so the owner's values can outlive the run.
  - "Valid JSON in UTF-8" does not say whether a UTF-8 byte-order mark is accepted. Windows PowerShell 5 writes one. Refusing it is safe, but blocks the route on Windows for no gain.
  - The design does not say how `"take"` paths are matched against the plan's (slashes, letter case) or how duplicates are handled.
- Suggested fix: Scope Goal 1 to a stamped base. State that `apply`'s checks cover only the paths under `"take"`, and test it. Name one location for the values file that Phase 8 deletes. Accept a byte-order mark. Require exact matches with the plan's paths and refuse duplicates.

## Questions for the maintainer

1. Should an adoption be able to take a proposal, at least when R is the source's version? That would turn an unstamped base on the newest release into a one-cycle route. D3 would then be needed only for an owner who declined a take and later changes their mind, and for an incomplete values file. Recommendation: keep it out of this change. The adoption requirement's "SHALL NOT write" is a clear boundary, and D3 is needed for those other cases on the source's version anyway. Instead, make the `--rerender` trigger depend on the plan rather than on memory (DE-5), and record this as Alternative D in D3 (DE-14).

## Summary

For a stamped base on an older release, the design sends the values and the taken files through `apply`'s guards and keeps the dry run read-only. Two findings are major. First, a `"take"` on an up-to-date plan is dropped without a message, because the design gives two contradictory orders for `apply`'s checks and the plan's text says the take would be written. Second, the claim that a taken file can always be recovered is unsupported when git does not track that file. The minor findings cover guards that depend on the skill's memory (when to add `--rerender`, the commit that only changes the stamp), a taken file and `.kb-onboard.json` that can disagree, the first upgrade still running the old route, and spec scenarios and tasks that disagree with the design.
