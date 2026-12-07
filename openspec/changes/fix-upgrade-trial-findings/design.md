# Design

## Context

See `proposal.md` for the four findings. Facts checked on 2026-12-07 at `e11ed99` (0.6.0):

- **Sources** (`sources.py`). A git clone is read with `git archive <ref>`: the ref is
  `--ref`, else `v<--to>`, else the tag `v<version of HEAD's manifest>` when that tag
  exists and carries the same version, else `HEAD` with a "not a release" warning.
  `Source.release` is true when the tag `v<version>` names the commit that was read.
  Untracked and ignored files never enter the tree. `Source.materialize(dest)` writes a
  tree to disk.
- **`fetch`** (`upgrade.py`, `cmd_fetch`) runs from the base's own copy of the engine. It
  resolves the source, checks provenance and consent, then for a zip or a download writes
  the tree to a new folder `kb-upgrade-…` in the temp directory and prints
  `root`, `engine` (`<root>/.claude/skills/brain-upgrade/scripts/upgrade.py`) and
  `temp_folders`. For a git clone it sets `root` to the clone itself: `engine` is the file
  in the clone's working tree.
- **Provenance** (`provenance`). Only an HTTPS download from GitHub is verified. Since
  `604c2ad` (a security review: a clone's origin remote proves nothing), a clone falls into
  the same branch as a folder or a zip: `repository`, `tag` and `verified` are `null`. Its
  `commit` is still reported (read with git), and so is its claimed repository.
- **Rendered files** (`planner.plan_rendered`). Without `.kb-onboard.json` an entry gets
  status `no-values`. Nothing is rendered, so the plan has no `payload/render/<path>` and
  `--diff` has nothing to show. The summary line is "`.kb-onboard.json` is missing, so
  changes can only be proposed". A `no-values` entry never makes the plan "not up to
  date" (`test_changed_template_without_render_inputs_stays_up_to_date`): otherwise a base
  without render inputs would never be up to date.
- **The way out the skill offers** for a file with a `null` output hash: copy the plan's
  `payload/render/<path>` over the file, commit, plan again; the file is then `current`
  and `apply` records its hash. The spec scenario "Proposal taken whole" promises this.
  It holds only while the plan is not up to date. On a base that is already on the
  source's version, the plan for a `current` file is up to date, `apply` stops at "Up to
  date: nothing to apply", and the hash is never recorded.
- **`summary()`** prints the warnings, then returns at "Up to date" before the block of
  instruction files.
- **The history index** (`known-hashes.json`, `Source.index`) lists every path each owned
  and author-class file has had in every commit; the stamp's `files` lists the owned
  paths of the base's version. `planner.renamed_to` guesses a new name (one folder gained
  a prefix, or one folder was inserted).
- **graft** (checked on 2026-12-07 with `graft build` in two scratch repositories): it
  writes `graft/` and `.ignore`. When no line in `.gitignore` ignores `/graft/`, it
  appends a blank line, `# graft's local graph cache — regenerable, not committed (run
  \`graft build\`).` and `/graft/`. A `.gitignore` that already has `/graft/` stays as it
  is. A rule in `.git/info/exclude` does not stop it from appending.
- **`.gitignore`** has the same content in every release since `0.4.0`.
- **The skill.** Phase 1 runs `fetch --source <folder or zip>`; Phase 3 tells the agent to
  replace `--to VERSION` with `--source SOURCE --allow-repository <repo>`, so for a clone
  `plan` resolves the version from the clone's `HEAD`, not from what `fetch` read.
  Bootstrap step 2 reads a clone's provenance with `git describe --tags` and
  `git rev-parse HEAD`, and step 3 runs the engine "of the unpacked copy".

## Goals / Non-Goals

**Goals:**

- The engine that plans an upgrade from a clone is the engine of the tag the plan
  installs, whatever the clone has checked out.
- The owner sees a clone's tag before agreeing to run its engine.
- A base without `.kb-onboard.json` learns, from the plan alone, which instruction files
  lag behind, what values would let the engine render them, and the steps to refresh
  them. An owner who follows those steps ends with a stamp that records the files, so
  later releases re-render them by default.
- An instruction file that still names a path or a command the template removed is named
  in the plan.
- A base whose `.gitignore` got graft's lines is not asked about `.gitignore` at the next
  upgrade.

**Non-Goals:**

- A new way for `apply` to overwrite an instruction file that cannot be proven untouched
  (see D3, alternative B, and question Q1).
- Guessing values for `.kb-onboard.json` in the engine. The agent proposes them to the
  owner; the engine only lists the keys.
- The base's `README.md` (it belongs to the base) and the steps a `CHANGELOG.md` entry
  asks for after an upgrade (`/b:reindex`, `/b:lint`). Both stay as they are.
- Making a clone, a folder or a zip a verified source.
- A release. The manifest version and `known-hashes.json` stay as they are.

## Decisions

### D1. `fetch` unpacks the tree it read from a clone and names the engine there

`cmd_fetch` treats a git source like a zip or a download: it writes `src.files` (the tree
`git archive <ref>` gave) to a new temporary folder named
`<repo name>-<version>-<first 12 of the commit>` and sets `root` and `engine` there. The
folder is in `temp_folders`, so Phase 8 deletes it. This happens after the consent
checks, as for a zip: an unaccepted source is still not written anywhere.

- The engine that runs is the engine of the ref that `plan` will read. With `--to X.Y.Z`
  that is the tag `vX.Y.Z`. Without it, it is the tagged release of `HEAD`, or the
  committed `HEAD` with the "not a release" warning. Uncommitted edits in the clone never
  run.
- **Alternative A: refuse when the clone's `HEAD` is not the tag.** Rejected: the owner
  would have to check out the tag in their own clone, which changes it, and the tree
  `plan` reads is already exactly the tag.
- **Alternative B: print `git archive` instructions.** Rejected: the skill would carry a
  manual step that `fetch` can do with code it already has.

The skill changes with it. Phase 1 step 1 tells the agent to pass `--to X.Y.Z` with a
clone. Phase 3 keeps `--to VERSION` next to `--source SOURCE` for a clone, so `plan` reads
the same tag. Bootstrap, which has no engine to run `fetch`, reads a clone's provenance
from the tag (`git -C <clone> rev-parse vX.Y.Z^{commit}`, the manifest from
`git -C <clone> show vX.Y.Z:.kb-manifest.json`) and unpacks the tag with
`git -C <clone> archive --format=zip -o <zip outside the base> vX.Y.Z` before it follows
the unpacked copy.

### D2. `fetch` reports the tag a clone holds, as git read it

For a git source, `provenance` sets `tag` to `v<version>` when `Source.release` is true:
the tag `v<version>` in that clone names the commit `fetch` read. Otherwise `tag` stays
`null`, as it was. `verified` stays `null`, and `repository` and `same_repository` too.
`check_verified` is unchanged, so the clone still needs `--allow-repository`. The warning
lists the tag with the other claims: "it says it is `<repo>`, tag `<tag>`, at commit
`<commit>`, and nothing here proves any of it".

This loosens nothing that `604c2ad` closed. That change stopped a clone from counting as
verified through its origin remote. It dropped the tag along with the repository,
although the tag comes from the same place as the commit `fetch` already reports: git, in
that clone. A folder and a zip keep `tag: null`. A zip carries only a commit, in its
comment.

### D3. A base without `.kb-onboard.json` gets the values to ask for and a route

In `plan_rendered`, an entry with status `no-values` also gets `missing`: the keys its
template needs. They are found with the source's own `render.py`: render with an empty
set of values, add every key the renderer reports missing with a non-empty placeholder,
and repeat until it renders (at most one round per key). A placeholder value is truthy,
so the keys inside conditional blocks count too. The renderer stays the only code that
knows the template syntax.

The plan then carries one warning, from `finish()`, so it prints before the "Up to date"
return and in an adoption too:

> `.kb-onboard.json` is missing, so these instruction files cannot be re-rendered:
> `AGENTS.md` (its template changed since it was rendered: it lags behind), `CLAUDE.md`.
> To refresh them, save values for `KB_NAME`, `KB_OWNER`, … to `.kb-onboard.json` in the
> base root and run this dry run again. Each file is then a proposal: review it with
> `--diff`, and take it whole (copy the plan's `payload/render/<path>` over it, commit,
> plan again) or merge it by hand.

The summary line for each such file becomes "cannot be re-rendered: `.kb-onboard.json`
is missing (needs `KB_NAME`, …)".

The route uses what exists: with values on disk the next dry run renders the files.
Their output hash is `null` (adoption records `null` when there were no values), so each
one is a proposal with `payload/render/<path>` and a diff, and the existing way out
applies. The agent writes `.kb-onboard.json` itself, with the values the owner confirmed:
the dry run needs them on disk to render a diff, and `apply` runs only after the dry run.
`apply`'s `values` key stays what it is, the answers to new placeholders of a file it
writes. The commit tracks the new `.kb-onboard.json` as before (`track_onboard`), and
the existing warning names a rule that still ignores it.

The skill, Phase 4: the agent proposes values from the base's current `CLAUDE.md`,
`AGENTS.md` and `content/WRITING_STYLE.md` (its name, owner, language and topics) and the
owner confirms or corrects each one. `content/WRITING_STYLE.md` is refreshed only when the
owner asks for it, as today.

- **Alternative A: ask the keys as `QUESTION` lines and let `apply` save them.** Rejected:
  `apply` would save values but render nothing (the files cannot be proven untouched), and
  after the commit the plan is up to date, so the files would stay behind until the next
  release.
- **Alternative B: let `apply` overwrite a file with a `null` hash when the owner picks
  its proposal** (one dry run fewer). Not taken: it changes the rule that only a file
  proven untouched is written (template-upgrade, "Rendered files are re-rendered …").
  Left to the maintainer (Q1).

### D4. A fresh rendering the stamp does not record keeps the plan from being up to date

In `plan_upgrade`, an instruction file whose status is `current` (the local file equals
the fresh rendering) and whose stamp entry differs from the entry the plan would record
(template, template hash, output hash) counts as pending. Such a plan is not up to date.
`apply` then writes nothing but the stamp, which now records the hash, and `commit`
commits it. The summary line says "matches the new template; the stamp will record it".

This makes the way out of D3, and the existing scenario "Proposal taken whole", work on a
base that is already on the source's version: for example a base adopted straight onto
the newest release, where no upgrade cycle follows. A base whose stamp already records
its files is unaffected: there the entries are equal.

### D5. The plan names removed paths and commands an instruction file still mentions

For each instruction file the plan does not write (every one in an adoption; in an
upgrade every one that is neither `current` nor requested and writable), the planner
reads the local file and collects:

- **paths**: tokens of the form `a/b[/c…]`. A token is stale when the template once
  shipped it, as a file or as a folder of files (the history index or the stamp's
  `files` name it), and the tree the base gets (the source in an upgrade, release R in
  an adoption) has no such file or folder;
- **commands**: `/name` and `/ns:name`, mapped to `.claude/commands/name.md` and
  `.claude/commands/ns/name.md`, stale by the same rule.

Each stale item gets its new name when `renamed_to` finds one (`/ingest` → `/b:ingest`).
The plan carries one warning per file: "`CLAUDE.md` names what this release no longer
ships: `/ingest` (now `/b:ingest`), `.claude/skills/reindex/scripts/build_indexes.py`
(now `.claude/skills/brain-reindex/scripts/build_indexes.py`)".

Only what the template itself shipped is checked, so a base's own skills and notes are
never named. A path written without a slash, or a command without its `/`, is not
found. The warning is information: nothing is written because of it.

- **Alternative: one generic warning when the range holds a BREAKING entry.** Rejected:
  the owner would have to search the files themselves, and a base already past the
  BREAKING release (adopted onto it) would get no warning.

### D6. `/graft/` in the template's `.gitignore`, as graft writes it; the release check

The template's `.gitignore` gets, at its end, the three lines graft appends: a blank
line, graft's comment and `/graft/`. `.gitignore` is the same in every release since
`0.4.0`, so a base on `0.4.0` or newer whose `.gitignore` got graft's lines (committed or
not) now equals the new file: the upgrade counts it as current and asks nothing. A
pristine `.gitignore` is updated without a question, as any owned file. A base that
edited `.gitignore` in other ways gets `keep (yours)` or a conflict, as today.

`dev/check_manifest.py` gains a check: for every pattern in the manifest's `exclude` of
the form `<folder>/**` (one literal top-level folder), `git check-ignore -v --no-index`
on a path inside that folder must report a rule from the root `.gitignore`. A rule from
`.git/info/exclude` or a global ignore file does not count: the maintainer's checkout
ignores `graft/` in `.git/info/exclude`, which hid the gap. One folder is exempt:
`.kb-upgrade-backup/`, which brain-upgrade creates only in a base without git.

- graft's `.ignore` (which re-admits `graft/` to ripgrep) is not shipped. A base where
  graft already made one would get a conflict at the file's first upgrade, and an
  untracked `.ignore` has no class, so upgrades never see it.
- **Alternative: our own comment above `/graft/`.** Rejected: the file would differ from
  graft's version by the comment, so bases whose `.gitignore` already has graft's lines
  would still get a question. If graft changes its wording, the benefit fades and nothing
  breaks.

## Risks / Trade-offs

- [D1 adds a temporary folder to every `fetch` of a clone] → it is listed in
  `temp_folders` like the folder of a zip, and Phase 8 deletes it.
- [D1 and D2 act one release late] → `fetch` runs from the base's own engine. The
  `CHANGELOG.md` entry tells existing bases to upgrade to this release by the default path
  (a download), or, from a clone, to take `ENGINE` from `git archive v<version>`.
- [D3 has the agent write `.kb-onboard.json` outside `apply`] → only the keys the plan
  lists, each confirmed by the owner, in a file that holds no notes. `apply` refuses to
  run when the file changed after the dry run, so the plan the owner approves is the one
  made with those values.
- [D3 takes three dry runs: keys, proposal, recorded] → accepted for a case that only bases
  from before `0.2.0` meet. Q1 offers a shorter route.
- [D4 can make a plan "not up to date" where it used to be up to date] → only when the
  stamp lacks the entry of a file that matches its fresh rendering, and then `apply` only
  writes the stamp.
- [D5 misses a stale reference without a slash, and could name a template path a base
  mentions on purpose] → it is a warning, written to the owner, and never blocks.
- [D6 copies a third-party tool's comment] → if graft changes its wording, new bases get
  our version and nothing else changes.

## Migration Plan

No migration in this repository. Existing bases:

- **D3–D6** act in the upgrade to this release: `plan` runs the engine of the release
  being installed, and `.gitignore` is a template-owned file.
- **D1 and D2** act from the release after this one. Until then, a base that upgrades
  from a clone takes `ENGINE` from `git -C <clone> archive v<version>`, unpacked outside
  the base, or upgrades by the default path (a download, verified).

## Open Questions

- **Q1. A one-step refresh for a file with a `null` output hash.** Should `apply` overwrite
  such a file with its fresh rendering when the owner picks the proposal in the
  decisions (D3, alternative B)? Recommendation: not now. Keep the rule that only a file
  proven untouched is written, and look again after the maintainer's base has been
  adopted with the route of D3.
- **Q2. `.kb-upgrade-backup/` in `.gitignore`.** Recommendation: no. Only a base without
  git has the folder, so the exemption in the check stays, and the template's
  `.gitignore` stays equal to graft's version of it (D6).
