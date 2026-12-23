# Style review

## Findings

### SY-1 (major) — "Proposal taken whole" names the hand copy, not `"take"`
- Where: specs/template-upgrade/spec.md, the scenario "Proposal taken whole" (requirement "Rendered files are re-rendered …") and the scenario "Proposal taken whole on the source's version" (requirement "Up-to-date instances and downgrades"); design.md D4 step 4 and Phase 4.
- Finding: Both scenarios describe the 0.6.1 hand copy: "the owner replaces a `null`-hash `AGENTS.md` with the fresh rendering, commits it and plans again" and "`AGENTS.md` equals its fresh rendering". The same change uses "take the proposal whole?" (D4) and "Proposal taken in the decisions" for the new `"take"` key. A spec reader will take "Proposal taken whole" to mean the `"take"` path. The two scenarios then seem to contradict "Proposal taken in the decisions": one writes only the stamp, the other writes the file.
- Suggested fix: Rename them "Proposal copied over by hand" and "Proposal copied over by hand on the source's version". Use "take" and "taken" only for the `"take"` key.

### SY-2 (major) — "render inputs" means two different things
- Where: specs/template-upgrade/spec.md, the scenarios "Base that has render inputs", "Rule that ignores the render inputs" and "Render inputs missing", and the body of "Rendered files are re-rendered …"; specs/template-adoption/spec.md, the requirement body; proposal.md, Capabilities; design.md D1 ("render values"); tasks.md 2.5 ("render values").
- Finding: In "Base that has render inputs" and "Rule that ignores the render inputs", the term means the file `.kb-onboard.json`. In the adoption requirement it means values from either source: "from the render inputs: `.kb-onboard.json`, or the values passed with `--values` when the base has none". "Render inputs missing" uses the same wider meaning. Under that meaning, a base planned with `--values` "has render inputs", so "Base that has render inputs … `plan` refuses" reads as a refusal of every `--values` plan. The design.md glossary defines "values" but never "render inputs", and D1 and task 2.5 add a third name, "render values".
- Suggested fix: Add to design.md Context: "**Render inputs** are the values a rendering uses: `.kb-onboard.json`, or the file passed with `--values`." Rename the scenarios "Base that already has `.kb-onboard.json`" and "Rule that ignores `.kb-onboard.json`". Replace "render values" with "render inputs" in D1 and task 2.5. The MODIFIED heading "A base without render inputs is told …" then fits the definition and can stay.

### SY-3 (major) — "while it holds": the pronoun attaches to the backup folder
- Where: specs/template-upgrade/spec.md, the scenario "Proposal taken without git"; design.md D1.
- Finding: In "the backup folder holds the file as it was, and `undo` puts it back while it holds what `apply` wrote", the nearest subject for "it holds" is "the backup folder holds", so the condition reads as a condition on the backup. "while" can also be read as "during". The design has the same construction: "`undo` deletes it while it holds what `apply` wrote". My rewrite assumes the meaning is "only if the file's content is still what `apply` wrote".
- Suggested fix: Spec: "THEN the backup folder holds the file as it was, and `undo` restores that copy if the file still holds what `apply` wrote". Design: "`undo` deletes the file if it still holds what `apply` wrote".

### SY-4 (major) — scope of "only if … or when"
- Where: specs/template-upgrade/spec.md, the MODIFIED requirement "Rendered files are re-rendered on request, …, and only if untouched", body.
- Finding: In "SHALL write the result only if the local file matches the stamp's output hash, which a `null` hash never does, or when the owner takes the proposal of a file whose output hash is `null`", the inserted "which" clause separates "only if" from "or when". The reader cannot tell whether "only" covers both conditions, and "a `null` hash never does" appears to rule out the case the next clause allows. The heading has to stay as it is ("only if untouched"), so this sentence is the only place the exception shows.
- Suggested fix: "It SHALL render from the source's templates and the render inputs, and SHALL write the result in exactly two cases: the local file matches the stamp's output hash (a `null` hash never matches), or the owner takes the proposal of a file whose output hash is `null`."

### SY-5 (major) — the `--rerender` condition reads as a requirement to use `--rerender`
- Where: specs/template-upgrade/spec.md, the MODIFIED requirement "Up-to-date instances and downgrades", body; design.md, Context, "The up-to-date rule".
- Finding: One sentence joins seven conditions that must all hold. One of them is "a plan made with `--rerender` holds no proposal the decisions can take", which, inside that list, reads as "the plan is made with `--rerender` and …". "no values passed with `--values` wait to be saved" is also vague.
- Suggested fix: "brain-upgrade SHALL report "up to date" and change nothing when all of these hold: the source version equals the stamp version; no owned file needs action; no executable bit is missing; the stamp records every instruction file that equals its fresh rendering; the plan holds no unsaved values from `--values`; if the plan was made with `--rerender`, it holds no proposal the decisions can take; and, in a git base, `.kb-onboard.json` is absent or tracked. It SHALL refuse a source version older than the stamp version."

### SY-6 (major) — "decided against" reads as "chose not to"
- Where: design.md, Context, "An adoption's `apply`".
- Finding: "Its stamp entry for an instruction file is decided against R's rendering" uses the idiom for rejecting something. The intended meaning is "decided by comparing the file with R's rendering". "Its" is also ambiguous: the adoption's, or the `apply`'s?
- Suggested fix: "The adoption sets each instruction file's stamp entry by comparing the file with R's rendering. The payload's `render/<path>` holds the source's rendering."

### SY-7 (major) — "nothing changes" collides with "changes nothing in the base"
- Where: design.md D3, first paragraph.
- Finding: "Without `--rerender`, nothing changes." Elsewhere in these documents the phrase "changes nothing" always means "writes nothing to the base", so this sentence reads as "a plan without `--rerender` writes nothing". The intended meaning is that the rule stays as it is.
- Suggested fix: "Without `--rerender`, the up-to-date rule stays as it is."

### SY-8 (major) — "The way out by hand is gone" conflicts with "merge it by hand"
- Where: design.md D4, Phase 4; compare the warning text in D4 ("or merge it by hand"), Risks ("a proposal the owner merges by hand") and proposal.md Non-goals.
- Finding: Phase 4 says "The way out by hand is gone", but the new warning still offers "merge it by hand", and a file behind a link can only be merged by hand. Two different procedures carry overlapping names: copying a proposal over the file, then committing and planning again (called "the hand route", "the hand copy", "copied over by hand"), and merging a proposal into the file by hand. My rewrite assumes only the first is dropped (see Questions).
- Suggested fix: "The 0.6.1 hand copy (copy the proposal over the file, commit, plan again) is gone; merging a proposal by hand stays." Name the two procedures "hand copy" and "hand merge" everywhere.

### SY-9 (major) — "without git `undo`" reads as a `git undo` command
- Where: proposal.md Why ("and without git `undo` does not remove it"; "the backup and `undo` without git"); proposal.md What Changes ("the backup and `undo` without git"); design.md D1 Alternative A ("and without git `undo` does not remove it"); design.md Risks ("git, or the backup and `undo` without git, keep the old file").
- Finding: "without git `undo` does not remove it" can be parsed as "without `git undo`". "`undo` without git" can be read as "`undo` that works without git" instead of "in a base without git".
- Suggested fix: "and in a base without git, `undo` does not remove it"; "in a base without git, the backup and `undo`"; "git keeps the old file, or, in a base without git, the backup and `undo` do".

### SY-10 (major) — two hashes in one sentence, labelled `verified` and `L` without a definition
- Where: design.md D2, the paragraph after the JSON example.
- Finding: "checked against the hash the plan recorded for it (`verified`), as one step of its transaction with the hash the dry run read (`L`), and the stamp it writes in the same transaction records …". These are two different hashes, the payload's and the local file's. They are distinguished only by two code labels that are defined nowhere, in a sentence of about 60 words. "with the hash" does not say what the hash does.
- Suggested fix: Split the sentence and define each label: "For each path, `apply` checks `payload/render/<path>` against the hash the plan recorded for that payload (<what `verified` is>). It writes the file as one step of its transaction, guarded by the hash of the local file that the dry run read (<what `L` is>). The stamp written in the same transaction records `{template, template_hash, output_hash}` for the file." The maintainer should say whether `verified` and `L` are fields, functions or variables.

### SY-11 (minor) — "up to date" and "pending" are used but never defined
- Where: proposal.md What Changes ("is not up to date while they wait to be saved"; "keeps a plan pending"); design.md Context ("does not make it pending"), D1, D3; spec.md requirement 1 ("The plan SHALL NOT be up to date while its values wait to be saved") and several scenarios.
- Finding: Both are terms of art for "has nothing to apply" and its opposite. Without a definition, "the plan is not up to date" reads as "the plan is stale", which is easy to confuse with `stale_paths` and the "changed since the dry run" check.
- Suggested fix: In design.md Context: "A plan is **up to date** when it has nothing to apply (`apply` stops at "Up to date: nothing to apply"); otherwise it is **pending**." In the spec: "The plan SHALL NOT report "up to date" while its values are unsaved."

### SY-12 (minor) — "source" is undefined and has several names
- Where: all five files.
- Finding: "the source", "the source's version", "the release being installed", "the newest release" (proposal.md What Changes; design.md D3), "the new source" (template-adoption spec), and "A plan on the stamp's version" (design.md, up-to-date rule) versus "a base on the source's version". None of these is defined in the glossary.
- Suggested fix: In Context: "The **source** is the release being installed; a base is **on the source's version** when its stamp names that version." Use only those terms, and replace "the newest release" with "the source's version".

### SY-13 (minor) — the plan is said to do what `apply` or the agent does
- Where: design.md Context ("It stops when a path it might write", said of the read-only dry run), D1 ("a file the plan will create"; "The summary names the keys it will save"); spec.md ("its summary names the keys it will save"; "the plan will create the file from `--values`"; "the commit adds `.kb-onboard.json` without writing `AGENTS.md`"); tasks.md 1.1 and 1.3; proposal.md Non-goals ("A file copied over by hand is still recorded by the next plan", whereas the design says `apply` records it); scenario titles "Values saved without git" (by `apply`), "Values saved on the source's version" (by the agent) and "Values saved, dry run again" (by the owner).
- Finding: In a change whose whole point is who writes what, these phrasings name the wrong actor.
- Suggested fix: "a file that `apply` will create"; "the keys `apply` will save"; "a path `apply` might write"; "the next plan reports it and `apply` records it"; "`commit` adds `.kb-onboard.json`; `apply` does not write `AGENTS.md`". Rename the last two scenarios "Untracked `.kb-onboard.json` on the source's version" and "Values written to `.kb-onboard.json` by the owner, dry run again".

### SY-14 (minor) — one thing, two names: instruction files and rendered files; base and instance
- Where: spec.md ("Untouched rendered file", "Hand-edited rendered file", "no rendered file is rendered or written", "an adopted instance's `AGENTS.md`", "the instance is up to date"); proposal.md and design.md ("instruction files", "base"); the skill is named `/b:upgrade` in design.md and "brain-upgrade" in the spec.
- Finding: The design glossary defines "instruction files" and "base". The spec mixes those names with "rendered files" and "instance". "no rendered file is rendered" is circular.
- Suggested fix: Keep the MODIFIED headings as they are. In scenario titles and bodies use "instruction file" and "base": "no instruction file is rendered or written", "Untouched instruction file", "a base's `AGENTS.md`".

### SY-15 (minor) — three spellings of the `--values` argument
- Where: design.md D1 (`--values FILE`), D4 Phase 3 (`--values VALUES`); tasks.md 1.4 (`--values FILE`); proposal.md and spec.md (`--values <file>`).
- Finding: A reader may take `VALUES` for a different argument than `FILE`.
- Suggested fix: Use `--values <file>` everywhere, or the argparse metavar everywhere.

### SY-16 (minor) — decisions keys and the decisions file are written several ways
- Where: all files.
- Finding: Keys appear both quoted (`"take"`, `"rerender"`) and bare (`values`, `approve`). The file is called "the decisions", "a decisions file", "the decisions' JSON" and "the decisions' `values` key". "the decisions' `values`" can also be confused with the plan's `values` field.
- Suggested fix: Write every key the same way (`"take"`, `"values"`, `"approve"`, `"rerender"`). Say "the decisions file" at first use in each document and "the decisions" after that.

### SY-17 (minor) — "rule" has four meanings
- Where: proposal.md Why ("the skill's rule"); design.md Context ("The up-to-date rule"; "a rule that ignores `.kb-onboard.json`"; "a file a rule ignores"), D1 Alternative C ("a merge rule").
- Finding: The `.gitignore` sense in particular is never introduced. The spec already says "a line of the base's `.gitignore`".
- Suggested fix: Write "a `.gitignore` line that ignores `.kb-onboard.json`" and "a file that a `.gitignore` line ignores". Keep "rule" for the skill's Rules and the up-to-date rule.

### SY-18 (minor) — "Rejected" and "Not taken" as verdicts on alternatives
- Where: design.md D1 Alternative A ("Rejected: it is the exception this change removes. A rejected plan leaves the file"); D3 Alternative C ("Not taken:").
- Finding: "Not taken" collides with the term "take". In D1, "Rejected" appears next to "a rejected plan", which means something else.
- Suggested fix: Use "Rejected:" for every alternative. In D1 Alternative A write "If the owner rejects the plan, the file stays behind".

### SY-19 (minor) — printed summary lines read badly
- Where: design.md D2 ("not provably untouched (no output hash since adoption): a proposal (see --diff); written only if the decisions' "take" names it"); D1 ("Values to save (from --values): `.kb-onboard.json` gets `KB_NAME`, `KB_OWNER`, …").
- Finding: The first line has nested parentheses, a colon and a semicolon, and a subjectless passive ("written"). It also assumes the owner knows what "the decisions" are. "gets" is vague. Also unclear: are the backticks part of the printed output? The messages mix backticks, double quotes and bare command names ("apply", "take").
- Suggested fix: "not provably untouched (no output hash since adoption): proposal only, see --diff. To write it, list its path under "take" in the decisions file." and "Values from --values, which apply will save to .kb-onboard.json: KB_NAME, KB_OWNER, …". Pick one quoting style for printed names.

### SY-20 (minor) — the new warning text
- Where: design.md D4, the quoted warning and the addition for adoptions.
- Finding:
  - "a file not marked may be just as old": the "mark" is the parenthetical, which the reader may not recognise as a mark, and "just as old" is vague.
  - "`HAS_TEAM (true or false)`" puts the note inside the code span, so it reads as part of the key.
  - "run this dry run again" is redundant.
  - "Each file is then re-rendered if the stamp proves it untouched, and otherwise a proposal" is not parallel.
  - In the adoption addition, "Passed with --values, they also let this adoption record …" has a dangling participle. Its "they" is two sentences away from "values", and "release R" is a design variable, not something to print.
- Suggested fix: "… so a file without that note may be just as out of date. To refresh them, write values for `HAS_TEAM` (true or false), `KB_NAME`, … as a JSON object to a file outside the base and repeat this dry run with `--values <file>`; apply saves them to `.kb-onboard.json`. Then each file the stamp proves untouched is re-rendered as usual, and every other file becomes a proposal: review it with `--diff`, then either list its path under "take" in the decisions file to write it whole, or merge it by hand." Adoption: "Values passed with --values also let this adoption record as untouched each file that equals the rendering of release <version>; take the other proposals in the upgrade that follows." ("as usual" depends on Question 2.)

### SY-21 (minor) — the Q1 paragraph in the proposal
- Where: proposal.md Why, last paragraph.
- Finding:
  - The two items in "`plan --values <file outside the base>`, so that …, and `apply` writing a file whose stamp records …" are not parallel: a command, then a gerund.
  - "a file whose stamp records": the stamp belongs to the base, not to the file.
  - In "in a change of their own after that one", "their" can be read as the maintainer's.
- Suggested fix: "The plan review of that change asked (its Q1) whether the route could be one cycle, through two additions: `plan --values <file outside the base>`, so that the values reach the base only through `apply`; and `apply` writing the proposal of a file whose output hash the stamp records as `null`, when the owner takes it. On 2026-12-08 the maintainer chose both, as a separate change that follows `fix-upgrade-trial-findings`. This is that change."

### SY-22 (minor) — overloaded sentences in design.md
- Where: design.md Context (the phase list; the stamp; the dry run's own checks), D1 (rendering), D2 (the check on the `"take"` list).
- Finding:
  - The phases are an inline list with bare numbers inside one sentence: "in phases: 1 `fetch` and the owner's consent, 2 adopt or upgrade, …".
  - In "its template, the template's hash and the **output hash**, the hash of the file as last rendered", the appositive reads as a fourth item.
  - "an **adoption** (the first stamp of a base …)" defines a process as a file.
  - In "a path it might write (`write_paths`: actions, `writable` entries, mode rows), the stamp or `.kb-onboard.json` is reached through a link", the commas of the inner list blur into the outer list.
  - "every rendering of the plan uses them … : the source's templates, and in an adoption R's templates too, so the adoption records a file … as untouched" packs three ideas into one sentence.
  - "not a list of paths, a path that is not …, or one that is not `takeable` stops it" has a compound subject of three unlike items.
- Suggested fix: Make the phases a numbered list. "records three things for each instruction file: its template, the template's hash, and the **output hash** (the hash of the file as last rendered)". "an **adoption** (the process that writes a base's first stamp, aligned with …)". "It stops when a link leads to the stamp, to `.kb-onboard.json`, or to any path in `write_paths` (actions, `writable` entries, mode rows)". "Every rendering in the plan uses these values instead of `.kb-onboard.json`: renderings of the source's templates and, in an adoption, of R's templates. An adoption therefore records the output hash of a file that equals R's rendering." For the `"take"` check, a bulleted list of the three refusal cases.

### SY-23 (minor) — "on top" and "add to" do not state precedence
- Where: design.md D1 ("with the decisions' `values` on top"), D4 Phase 5 ("`values` add to the plan's"); tasks.md 2.5.
- Finding: These phrasings do not say which value wins when a key appears in both. My rewrite assumes the decisions win.
- Suggested fix: "the decisions' `"values"` are merged over them; on a shared key the decisions' value wins."

### SY-24 (minor) — passive voice hides who decides
- Where: design.md D4 ("and then the upgrade, where the proposals are taken"; Phase 7 "the upgrade cycle adds `--rerender`", "the plan is rejected"); proposal.md Why ("The values are written before the owner approves a plan"); tasks.md 1.1 ("is warned about").
- Finding: "where the proposals are taken" reads as automatic and contradicts "Default no". A cycle cannot add a flag.
- Suggested fix: "then the upgrade, where the owner can take each proposal"; "the agent runs the next upgrade with `--rerender`; if the owner then takes nothing and nothing else is pending, the agent rejects the plan"; "The agent writes the values before the owner approves a plan"; "the plan warns about a `.gitignore` line that ignores `.kb-onboard.json`".

### SY-25 (minor) — the definition of "proposal" contradicts the change
- Where: design.md Context ("the plan's fresh rendering of a file it will not write"); D2 and proposal.md Non-goals ("the default keeps the file, which stays a proposal"; "It stays a proposal").
- Finding: The plan never writes anything, and under this change `apply` can write a proposal, so "a file it will not write" is now wrong. "the file … stays a proposal" confuses the file with its rendering.
- Suggested fix: "A **proposal** is the plan's fresh rendering of a file that `apply` does not write unless the owner takes it: …". "the default keeps the file as it is, and its rendering stays a proposal".

### SY-26 (minor) — spec sentences that say something other than what they mean
- Where: specs/template-upgrade/spec.md ("SHALL list the values each instruction file's template needs, flags included and marked"; scenario "Values passed, dry run again": "a proposal with a diff that the decisions can take"); specs/template-adoption/spec.md ("later upgrades only propose changes to it, which the owner can take in the decisions").
- Finding:
  - There are no values yet at that point; the dry run lists keys.
  - "that the decisions can take" attaches to "diff".
  - "propose changes …, which the owner can take" suggests the owner can take single changes, where the design says the proposal is taken whole, and "only" now contradicts the take.
- Suggested fix: "SHALL list the keys each instruction file's template needs, with each flag marked as true or false"; "each file is rendered and shown as a proposal with its diff, which the decisions can take; the dry run writes nothing"; "later upgrades show a proposal for it, which the owner can take whole in the decisions".

### SY-27 (minor) — unclear justifications in D2
- Where: design.md D2, the bullets "`content/WRITING_STYLE.md` can be taken" and "Alternative A: reuse `"rerender"`".
- Finding: In "Taking its proposal is the owner's explicit request for that file, which "Notes are never touched" allows for a re-render", "request for that file" names no action, and "which" has no clear antecedent. "`"rerender": true` and the default request for `AGENTS.md` reach files without naming them, a hand-edited one among them" uses "reach" vaguely and leaves the risk implicit.
- Suggested fix: "Taking its proposal counts as the owner's explicit request to re-render that file, the one exception "Notes are never touched" allows; the requirement now names it." "Rejected: if `"rerender": true` or the default re-render of `AGENTS.md` also wrote `null`-hash files, it would overwrite files the owner never named, and a `null`-hash file may hold hand edits. `"take"` names each file."

### SY-28 (minor) — undefined jargon
- Where: proposal.md ("one cycle", "base", "stamp", "engine", "D3", "D4", "Q1", "its block"); design.md ("postimage", "mode rows", "owned file", "rendered entry", "requested file", `QUESTION`, "Bootstrap", "the guards"); spec.md ("rendered it in full", "the guards of every other write").
- Finding: The proposal is read first and relies on the design's glossary. Goals defines "one cycle" as "dry runs, one review table, …" without a count, whereas the proposal counts "three dry runs and two commits" for the old route. "no requested file is writable" reads as "no requested file may be written".
- Suggested fix: Point the proposal to the design's glossary, or add one line for base, stamp and engine. Write "one cycle: two dry runs, one review table, one `apply`, one commit". Define "rendered in full" (no placeholder lacks a value) and the rest in Context. Write "no file whose re-render was requested has status `writable`".

### SY-29 (minor) — "the upgrade to this release" when the change ships no release
- Where: design.md Migration Plan ("act in the upgrade to this release"); also "act" and "Bootstrap".
- Finding: Non-Goals says "A release" is out of scope, so "this release" has no referent.
- Suggested fix: "In a base, `plan --values` and `"take"` work in the upgrade to the first release that ships this change: Phases 3 and 5 run that release's engine."

### SY-30 (minor) — where the values file goes is vague
- Where: design.md D4 step 2 ("a file in the temp directory or its scratchpad", "pointing at the source's `brain-onboard` skill"); Risks ("in the same place as the decisions file", "the plan's temporary folder").
- Finding: "the temp directory" does not say whose directory, "its" refers to the agent, "directory" and "folder" alternate, and it is unclear who "points at" `brain-onboard`, or for whom.
- Suggested fix: "The agent writes them as JSON to a file in the same temporary folder as the decisions file (or its own scratchpad), never in the base. For what each key means it consults the source's `brain-onboard` skill." Use "folder" throughout.

### SY-31 (minor) — packed and verbless tasks
- Where: tasks.md 1.1, 2.1 (each packs six to eight assertions into one checkbox); 1.3 ("the plan's `values`; the up-to-date rule"), 3.2 ("`plan_upgrade`: the up-to-date rule."), 4.2 ("`render_inputs_warning`.").
- Finding: Noun fragments do not say what changes, and a single checkbox cannot be ticked partly.
- Suggested fix: Split the tests into sub-bullets. Give each code task a verb: "the plan stores `values`; the up-to-date rule treats unsaved values as pending"; "a plan made with `--rerender` is pending while any entry is `takeable`"; "`render_inputs_warning` gives the route of D4".

### SY-32 (minor) — the two lists of non-goals disagree
- Where: proposal.md Non-goals ("Guessing values in the engine, and checking what a value means"); design.md Non-Goals ("Guessing or checking the meaning of values in the engine").
- Finding: The design's wording says the engine guesses the meaning of values, not the values themselves.
- Suggested fix: Design: "Guessing values, or checking what a value means, in the engine."

### SY-33 (nit) — small fixes
- Where: various.
- Finding:
  - "the same stamp" has no antecedent (proposal.md Why and What Changes; tasks.md 2.1).
  - "gets `takeable`: true when" reads as JSON (design.md D2).
  - "a `"take"` of it" (spec.md scenario "Instruction file behind a link").
  - "byte-identical" with no reference point (spec.md "Rejected plan"; tasks.md 2.1).
  - "**The route's texts.**" (proposal.md).
  - "Two cases reach it" (design.md D3).
  - "the requirements above (texts)" (design.md decisions table).
  - "takeable" unformatted in task 2.4.
- Suggested fix:
  - "the stamp this `apply` writes".
  - "gets a `takeable` flag, true when".
  - "and listing it under `"take"` stops `apply`".
  - "byte-identical to before the dry run".
  - "**What the plan and the skill say.**"
  - "Two kinds of base end up here:".
  - "the warning and summary texts in the requirements above".
  - `takeable`.

## Questions for the maintainer

1. Does Phase 4 still offer merging a proposal by hand? "The way out by hand is gone" (D4) can be read as removing it, but the warning ("or merge it by hand") and the Risks entry for a linked file both rely on it. Recommendation: keep merging by hand, drop only the 0.6.1 hand copy, and say so in D4 and in task 5.1.
2. In the route's second dry run, are a proven-untouched `CLAUDE.md` and `content/WRITING_STYLE.md` re-rendered, or does the existing default apply (`AGENTS.md` when its template changed, the others only on request)? D4 step 3 ("proven untouched → as any untouched file") and the warning ("Each file is then re-rendered if the stamp proves it untouched") support either reading. The answer decides whether the skill passes `--rerender` in this route. Recommendation: keep the existing default and say "re-rendered as usual (`AGENTS.md` when its template changed, the others on request)".

## Summary

The prose is compact, but several key terms carry two meanings: "render inputs", "taken whole", "the way out by hand", "nothing changes" and "up to date". In the spec, three sentences ("only if … or when", the seven-condition up-to-date list, and "while it holds") can be read in a way that changes the requirement. Most of the remaining problems are actor confusion between plan, `apply` and agent, inconsistent formatting of keys and arguments, and undefined jargon. One glossary pass in design.md Context plus scenario renames would fix most of them.
