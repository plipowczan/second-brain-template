# Comprehension review

## What I understood
The project is a template for personal knowledge bases ("bases"). An agent follows a skill (`/b:upgrade`) that runs an engine (`upgrade.py`) to move a base to a newer template release: a read-only dry run (`plan`), then `apply` with a decisions file once the owner approves, then `commit`. Three instruction files (`CLAUDE.md`, `AGENTS.md`, `content/WRITING_STYLE.md`) are rendered from templates using the owner's onboarding answers, which are normally kept in `.kb-onboard.json`. A stamp file records hashes that show whether each file is still exactly as it was last rendered. Old bases lack `.kb-onboard.json` and often have a stamp with a `null` output hash, so today the engine can neither render these files nor safely rewrite them. The route shipped in 0.6.1 needs three dry runs and two commits. It also writes the values into the base before the owner approves anything, and has the owner copy proposals over files by hand, outside `apply`'s safety checks. This change lets `plan --values <file>` read the values from a JSON file outside the base, so that only `apply` writes `.kb-onboard.json`, with its usual guards. It also adds a decisions key, `"take"`: a list of instruction files whose proposal `apply` writes whole. A file qualifies only in an upgrade, only with a `null` stamp hash, only if the plan rendered it in full and only if no link is on its path; taking it records its output hash, so later upgrades can re-render it automatically. On a base already on the newest version, a plan made with `--rerender` stays pending while some file can be taken, so `apply` gets the chance to write it. The plan's warning, its summary lines and the skill's text are rewritten for this single cycle (one review table, one `apply`, one commit), and the skill drops its exception to "nothing in the base changes until the owner approves a plan".

## Findings
### CO-1 (major) — Which route the agent follows in the first upgrade to this release
- Where: proposal.md, Impact (last bullet); design.md, Migration Plan; design.md, Context (first bullet: "the skill runs the engine of the release being installed")
- Finding: In the upgrade that installs this release, the engine is new but the skill text comes from the base's own `SKILL.md`, which is the 0.6.1 text. That old text keeps the exception (the agent writes `.kb-onboard.json` into the base) and the hand-copy route in Phase 4. Its Phase 5 decisions JSON has no `"take"`. The new engine still accepts the old route (Non-goals: the hand route stays in the engine). So in exactly the upgrade the target bases will run, the agent gets two conflicting instructions: its skill says to write `.kb-onboard.json`, and the plan's warning says to use `--values` and `"take"`. "Until then the plan's warning carries the route" suggests the warning wins, but nothing tells the agent to prefer engine output over its own skill. "Bootstrap follows the unpacked copy of the new skill" uses a term that is never defined. I assumed Bootstrap applies only to bases that have no skill at all, and that an agent with the 0.6.1 skill follows that skill. If so, the claim "the route works in the upgrade to the release that ships it" holds only for bases with no skill, and stamped bases get the new route one upgrade later.
- Suggested fix: State which text governs the first upgrade, and what the agent does when the old skill text and the new warning disagree. Define "Bootstrap". If the warning is meant to override the old skill text, say so in the warning or in the Migration Plan, and add a scenario for it.

### CO-2 (minor) — "Hand-edited" means a takeable file in one spec and a refused one in the other
- Where: specs/template-adoption/spec.md, scenario "Hand-edited rendered file"; specs/template-upgrade/spec.md, scenario "Hand-edited file under "take""
- Finding: The adoption scenario says a hand-edited file gets a `null` hash and that its proposals are ones "the owner can take in the decisions". The upgrade scenario says `apply` refuses a `"take"` of a hand-edited file. Read side by side, they say a hand-edited file both can and cannot be taken. I resolved this only through design.md's Context. In the upgrade spec, "hand-edited" means a recorded output hash that differs. In the adoption spec, it means any difference from R's rendering, which is recorded as `null`. I assumed the adoption sense applies only at adoption time.
- Suggested fix: Use the summary's two labels everywhere: "edited by hand" for a recorded hash that differs (never takeable) and "not provably untouched" for a `null` hash (takeable). Rename the adoption scenario, for example to "Rendered file that differs from R's rendering".

### CO-3 (minor) — Old-route scenarios stay in the modified requirements
- Where: specs/template-upgrade/spec.md: "Up-to-date instances and downgrades", scenarios "Values saved on the source's version" and "Proposal taken whole on the source's version"; "A base without render inputs…", scenario "Values saved, dry run again"; "Rendered files are re-rendered…", scenario "Proposal taken whole"
- Finding: "an untracked `.kb-onboard.json` the agent just saved" describes the very exception this change removes (proposal.md, What Changes, last bullet; design.md, D4, Rules). "Proposal taken whole" describes the hand copy ("replaces … commits it and plans again"), yet "take" is now the name of a decisions key. The new scenario in the same requirement is called "Proposal taken in the decisions". I assumed these scenarios are kept on purpose because the engine still supports the old route (Non-goals), but no file says so. A reader of the spec alone would conclude the agent may still write `.kb-onboard.json` itself.
- Suggested fix: Change the actor in these scenarios (for example "the owner wrote `.kb-onboard.json` by hand"). Rename "Proposal taken whole" to something like "Proposal copied over by hand". Add one sentence to the proposal or design naming the kept scenarios that describe the still-supported hand route.

### CO-4 (minor) — The conditions for `takeable` differ between files
- Where: proposal.md, What Changes, second bullet; specs/template-upgrade/spec.md, "Apply writes a proposal the owner takes"; design.md, D2, first paragraph
- Finding: The proposal and the spec require three conditions: a `null` output hash, "the plan rendered it in full", and no link on the path. Design D2 defines `takeable` as status `edited`, a `null` hash and no link, and never mentions "rendered in full". I assumed that status `edited` excludes `missing-values` and `no-values`, so "rendered in full" is implied. I had to rebuild that from the status list in Context.
- Suggested fix: Have D2 name the same three conditions as the spec, or say explicitly that status `edited` means the plan rendered the file in full.

### CO-5 (minor) — What `.kb-onboard.json` and a taken file hold when the decisions add `values`
- Where: design.md, D1 ("with the decisions' `values` on top"); design.md, D4, Phase 5 ("`values` add to the plan's"); tasks.md, 2.5
- Finding: `apply` saves the plan's `values` with the decisions' `values` on top. But `"take"` writes the payload rendered at plan time, which used only the plan's values. If the decisions add or change a key that a taken file uses, the taken file and its recorded output hash would not match a rendering of the saved `.kb-onboard.json`. I could not tell whether that is allowed, refused or impossible. I also could not tell when decisions' `values` are needed at all alongside `--values`. A key missing from the values file seems to give status `missing-values`, and such a file cannot be taken. I assumed decisions' `values` only answer keys that no taken file uses.
- Suggested fix: State the rule for decisions' `values` used together with `--values`: refused, allowed only for keys that no taken file uses, or requiring a new dry run. Also say what happens to a key the values file lacks, and to a key that no template uses (saved or dropped).

### CO-6 (minor) — "Rejected plan": who rejects it, how, and why the rule sits in Phase 7
- Where: specs/template-upgrade/spec.md, scenario "Rejected plan"; design.md, D4, Phase 7; design.md, Risks (the D3 bullet); tasks.md, 2.1 and 5.1
- Finding: The files say "the owner rejects a plan", "the skill rejects such a plan" and "the plan is rejected", which names two different actors. None says whether rejecting is an engine command, deleting the temporary folder, or simply not running `apply`. Phase 7 comes after Phase 5 (`apply`), so a plan "rejected" in Phase 7 reads as if `apply` had already run. I assumed rejecting means not running `apply`, decided by the owner in Phase 4 or by the agent for the owner. I also assumed the Phase 7 rule describes the follow-up `--rerender` cycle, not the cycle that just committed.
- Suggested fix: Define "reject" once, with its actor and mechanism. Move the rule "nothing taken and nothing else pending → reject" to Phase 4 or 5 of the follow-up cycle, or say that Phase 7 starts a new cycle.

### CO-7 (minor) — `--rerender` (plan flag), `"rerender"` (decisions key) and "on request" are never related
- Where: design.md, Context (up-to-date rule: "no requested file is writable"); design.md, D2 Alternative A; design.md, D3; specs/template-upgrade/spec.md, "Rendered files are re-rendered on request…"
- Finding: D3 speaks of "a plan made with `--rerender`", D2 Alternative A of `"rerender": true` in the decisions, and the requirement of a re-render "the owner asks for". I could not tell whether the request is made when planning, when applying, or at both steps, nor what a "requested file" is. I assumed `--rerender` marks every instruction file as requested in the plan, and that `"rerender"` in the decisions confirms the request at `apply`.
- Suggested fix: Add a Context bullet saying how a re-render is requested, at which step, and how the flag and the key relate.

### CO-8 (minor) — "Hand route", "hand copy", "merge by hand" and "the way out by hand is gone"
- Where: proposal.md, Non-goals; design.md, D3 Alternative A; design.md, D4 (warning text and Phase 4); specs/template-upgrade/spec.md, "A base without render inputs…"
- Finding: D4's Phase 4 says "The way out by hand is gone", yet the warning written in the same section, and the requirement, still tell the owner to "merge it by hand". D3 Alternative A shows that a file merged by hand keeps its `null` hash for good, while a 0.6.1 hand copy gets recorded by the next plan. I assumed "hand copy" means copying the proposal over the file whole, after which the file is recorded as current. I assumed "merge by hand" means a partial edit, after which the file stays a proposal forever. I also assumed only the hand copy disappears from the skill.
- Suggested fix: Define both terms once in design.md's Context and say which one the skill drops. Say what the owner should do with a file edited by hand (recorded hash differs) now that the skill offers no hand route.

### CO-9 (minor) — "One cycle" is never defined, and some bases need two
- Where: proposal.md, Non-goals (second bullet); design.md, Goals; design.md, D3 and D4 (unstamped base)
- Finding: The Goals define "one cycle" as "dry runs" (plural), one review table, one `apply` and one commit. An unstamped base needs an adoption cycle and then an upgrade cycle, and when R is the source's version the second cycle also needs `--rerender`. I assumed "one cycle" means one `apply` and one commit for a stamped base, and that unstamped bases still need two. A reader learns that only from a Non-goal.
- Suggested fix: Define "cycle" (dry runs, review, `apply`, `commit`). State in Why or in Goals that the one-cycle claim applies to stamped bases.

### CO-10 (minor) — How the skill knows to add `--rerender`, and what other bases get
- Where: design.md, D3 (last paragraph of the decision); design.md, D4, Phase 7
- Finding: The skill adds `--rerender` "in the cycle after an adoption onto the source's version that left a file not provably untouched". I could not tell how that condition is detected. Either the adoption and the upgrade run in the same `/b:upgrade` session and the agent remembers, or the skill reads it from the stamp. D3 names a second case, a base whose owner merged a proposal by hand, but no actor adds `--rerender` there. I assumed both cycles run in the same session. I also assumed the second case gets a takeable proposal only when the owner asks for a re-render on their own.
- Suggested fix: Say how the condition is detected and by whom, and whether the second case is offered the take at all.

### CO-11 (minor) — The proposal uses terms before any file defines them
- Where: proposal.md, Why and What Changes
- Finding: The proposal is the first file a reader opens. It uses base, engine, "the skill", stamp, output hash, proposal, dry run, `apply`, `commit`, `undo`, adoption, R and "the source's version" without defining any of them. Most are defined later in design.md's Context. "Source" and how the "nearest" release R is chosen are defined nowhere. I assumed "source" is the template release being installed, and that R is the release closest to the base's current files.
- Suggested fix: Open the proposal with a pointer to design.md's Terms, or with a two-line glossary. Add "source" and how R is chosen to the Terms.

### CO-12 (minor) — The decisions file and the plan's folder are never described
- Where: design.md, Context (phase 5; "`apply` returns … before it reads any decision but `approve`"); design.md, D2 (JSON example); design.md, Risks (first bullet); tasks.md, 2.5
- Finding: The decisions file appears only through its keys (`approve`, `values`, `rerender`, and now `"take"`). Its shape and its writer are never stated, nor whether `approve` is required alongside `"take"`. "Plan" names both a command and an artifact. The artifact holds `values`, recorded hashes and `payload/render/<path>` in a "temporary folder", but where that folder lives and how `apply` finds it are not said. I assumed the agent writes the decisions from the owner's answers in the review table, that `{"approve": true, "take": [...]}` is the full form, and that `apply` receives the plan folder as an argument.
- Suggested fix: Add a Context bullet on the decisions file (who writes it, its keys, a minimal example including `approve`). Add one on the plan folder (contents, location, lifetime).

### CO-13 (minor) — References to files outside this change, with clashing D-numbers
- Where: proposal.md, Why ("its D3", "question Q1"); proposal.md, Non-goals ("D4"); design.md, Context and D3 Alternative B; tasks.md, preamble (`CONTRIBUTING.md`); design.md, D4 step 2 (`brain-onboard` skill); proposal.md, Impact (the skill's phases)
- Finding: The proposal's first citation, "its D3", means D3 of `fix-upgrade-trial-findings`, not this change's D3 (`--rerender`). "D4" in the Non-goals has the same problem. Q1 appears only in paraphrase. The `brain-onboard` skill is where the agent learns what each key means, but these files never describe it. I assumed that any D-number in Why or Non-goals without "this change" refers to the earlier change.
- Suggested fix: Write every outside decision in full as `fix-upgrade-trial-findings` D3, D4 or Q1, each with a one-line summary. Name the file where the meaning of each key is documented.

### CO-14 (nit) — Unexplained identifiers
- Where: design.md, Context and D2; tasks.md
- Finding: These appear without definition: `L` ("the hash the dry run read (`L`)"), `verified`, "postimage", "owned file", "mode rows", "executable bit", `QUESTION` lines, `onboard_before`, `stale_paths`, `dirty_paths`, `target_of`, and "flags". My assumptions: `L` is a variable holding the hash read before the write; `verified` is a field of recorded payload hashes; the postimage is the list of paths `apply` wrote, with their hashes; owned files are template-managed files that are not rendered; `QUESTION` is the plan's prompt for a new placeholder; flags are boolean placeholders that switch template blocks on or off.
- Suggested fix: Replace `L` and `verified` with plain words, and add a one-line definition for each of the others to the Terms list.

### CO-15 (nit) — "Render inputs" and "values", "rendered files" and "instruction files" used interchangeably
- Where: specs/template-upgrade/spec.md (requirement titles and text); proposal.md, Capabilities; design.md, Context
- Finding: The specs say "render inputs" and "rendered files"; design.md says "values" and "instruction files". I assumed each pair names the same thing.
- Suggested fix: Use one term per concept, or state the synonyms in the Terms list.

### CO-16 (nit) — `.kb-onboard.json` tracked in git but deleted from disk
- Where: design.md, D1, paragraph on `finish`
- Finding: In a git base where `.kb-onboard.json` is tracked but missing from the working tree, `--values` is allowed and the dry run lists the file under uncommitted work. Since `apply` refuses when there is uncommitted work, I could not tell what the owner is told to do: restoring the file makes `plan` refuse `--values`. I assumed the owner must commit the deletion first.
- Suggested fix: Say what the warning tells the owner to do in this case.

### CO-17 (nit) — "without git `undo`" reads as one noun phrase
- Where: proposal.md, Why (second paragraph); design.md, D1 Alternative A
- Finding: "without git `undo` does not remove it" first read as "without `git undo`". I assumed the intended reading is "without git, `undo` does not remove it".
- Suggested fix: Add the comma.

## Questions for the maintainer
1. Should the new route reach the target bases in the upgrade that ships it, even though their 0.6.1 skill text still describes the old route (CO-1)? Recommendation: yes. Have the plan's warning say explicitly that it replaces the base's skill instructions for a missing `.kb-onboard.json`, and add a scenario where an agent following the 0.6.1 skill text uses `--values` and `"take"`. If that is not wanted, say plainly in the proposal that stamped bases with the 0.6.1 skill use the old route once more.
2. May the decisions' `values` change or add keys when the plan was made with `--values` and the decisions take files (CO-5)? Recommendation: refuse decisions' `values` for any key that a taken file's template uses, or refuse decisions' `values` entirely when the plan has `values`. That way a taken file always equals a rendering of the saved `.kb-onboard.json`, and the owner corrects a value by editing the values file and running the dry run again.

## Summary
The change can be reconstructed from these five files, but only after reading design.md's Terms and Facts, which the proposal relies on before they appear. The largest gaps are three: the specs still carry old-route scenarios and use "hand-edited" in two senses; nothing says which route the agent follows in the first upgrade; and nothing says how the decisions' `values` combine with `--values` and `"take"`.
