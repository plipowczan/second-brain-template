# Stage 6: Comprehension Test (EGM)

Target: `design.md` of this change as committed in `8d73b47`, lines 1-271, read alone
(no standard, no other files), by `egm-comprehension`.

**What this proposes**

The design changes the brain-upgrade engine and the skill that drives it in six ways (D1-D6).
When the source is a git clone, `fetch` writes the tree it read with `git archive` to a new
temporary folder and names the engine inside it: the tag named by `--to X.Y.Z`, which the
skill now always passes for a clone, so neither the clone's checked-out commit nor its
uncommitted edits ever run. `fetch` also shows the clone's tag, still unverified, among the
claims in its warning (D1, D2). For instruction files that cannot be rendered because
`.kb-onboard.json` is missing, the plan lists the template keys they need and prints a route
to refresh them: the agent proposes values, the owner confirms them, the agent saves them,
and the next dry run turns each file into a proposal to take whole or merge by hand (D3). A
file that equals its fresh rendering but whose stamp entry differs keeps the plan "not up to
date", so `apply` writes the stamp and records the file's hash (D4). The plan warns about
paths and slash commands that an unwritten instruction file still names but the template no
longer ships, with the new name when one can be guessed (D5). The template's `.gitignore`
gets graft's three lines word for word, and `dev/check_manifest.py` checks that each
top-level folder in the manifest's `exclude` is ignored by the root `.gitignore` (D6).

**How the existing system works, per this document**

A "base" is upgraded by an agent that follows a skill in phases (the document implies, but
never says, that a base is a user's knowledge base made from this template). `fetch` runs
from the base's own copy of the engine, resolves and checks the source, and prints `root`,
`engine` and `temp_folders`. The later steps run with that engine: `plan` (implied to be
"the dry run"), then `apply` and `commit`. For a git clone, `fetch` reads the tree with
`git archive <ref>` but names the engine file in the clone's working tree, and reports the
tag as `null`, because only HTTPS downloads from GitHub are verified (since `604c2ad`).
Instruction files such as `CLAUDE.md` and `AGENTS.md` are rendered from templates with values
in `.kb-onboard.json`; without that file they get status `no-values`, are not rendered, and
never make the plan "not up to date", so on a base already at the source's version the summary
stops at "Up to date" without mentioning them. A stamp records each file's template, template
hash and output hash. The documented refresh for a file whose output hash is `null` (copy the
plan's rendered payload over it, commit, plan again) stops working once the plan is up to
date, so the hash is never recorded. graft, a third-party tool, appends a comment and
`/graft/` to a base's `.gitignore`; the template's `.gitignore` (unchanged since 0.4.0) lacks
those lines, so upgrades ask the owner about the file.

## Findings

No Blocker (every section could be paraphrased): 8 Major, 10 Nit.

- **C-1 (Major), line 5 and Goals/Non-Goals 53-78.** The four findings live in
  `proposal.md`; five goals and six decisions do not visibly map onto them, and the Context
  never says which fact is the defect. The README/CHANGELOG non-goal (75-76) has no visible
  motive. Fix: list the four findings with the symptom and the decision(s) answering each.
- **C-2 (Major), lines 8, 47-49, 57-58, 90-93, 100-102.** The clone failure is asserted, not
  shown (which commit `fetch` read and which engine ran). The goal "whatever the clone has
  checked out" holds only because the skill passes `--to`; the document never says where
  X.Y.Z comes from for a clone, what happens without the tag, or whether `--ref` follows the
  same rule.
- **C-3 (Major), lines 13-14, 22, 48, 59, 87-88, 112-115.** The consent step for an
  unverified source is never described: what is printed, who decides, what
  `--allow-repository` must match when `repository` is `null`. `same_repository` is
  undefined.
- **C-4 (Major), lines 60-63, 136-140, 145-153, 242.** The D3 route cannot be laid out step
  by step: which "commit" (git or the engine's), whether `apply` runs between the dry runs,
  the end state of the merge-by-hand branch (goal 62-63 promises a recording stamp), and how
  "lags behind" is detected without rendering (the stamp's template hash?), also in an
  adoption.
- **C-5 (Major), lines 133, 146, 177-178, 183-184, 189-190, 205, 268.** "Adoption", "release
  R", "requested" and "writable" are undefined, so D5's scanned set, D4's example and Q1's
  condition cannot be rebuilt.
- **C-6 (Major), lines 207, 216-221.** What the manifest's `exclude` means, that it contains
  `graft/**`, and when the release check runs are not stated.
- **C-7 (Major), lines 29, 38-39, 62-63, 71, 146, 164-165, 170-172, 244-246.** The stamp,
  the output hash and "proven untouched" are undefined, though D3, D4 and Q1 rest on them.
- **C-8 (Major), lines 47-51, 87, 100-106, 154-157, 234.** The skill's phases and Bootstrap
  are never outlined, so the skill changes cannot be placed in the flow.
- **C-9 (Nit).** Core vocabulary undefined: base, template, owner vs maintainer, agent,
  skill, engine, dry run = `plan`, rendered = instruction files, the manifest.
- **C-10 (Nit).** File classes (owned, author, no class) and statuses (`keep (yours)`,
  conflict, pending, proposal) undefined.
- **C-11 (Nit).** The plan/apply interface undefined: `QUESTION` lines, the decisions,
  `apply`'s `values`, the plan's `payload/`, `finish()` vs `summary()`, `track_onboard`, why
  a base would ignore `.kb-onboard.json`.
- **C-12 (Nit), lines 237, 259.** `ENGINE` (the skill's variable) undefined, and its path in
  a `git archive` tree not given.
- **C-13 (Nit), lines 41-45, 249.** graft not introduced.
- **C-14 (Nit), lines 15, 84-86, 105-106, 112.** The temp folder's full path and the source
  of "repo name" for a clone; Bootstrap's `git archive --format=zip` makes a zip, and who
  unpacks it is not said.
- **C-15 (Nit), lines 31, 165, 176.** Spec references without file path.
- **C-16 (Nit), lines 242-243.** Why only bases from before 0.2.0 lack `.kb-onboard.json`.
- **C-17 (Nit), goal 60-61 vs 73-74, 125.** The goal says "values", the engine lists keys.
- **C-18 (Nit), lines 203-205.** "The range" and "a BREAKING entry" undefined.
