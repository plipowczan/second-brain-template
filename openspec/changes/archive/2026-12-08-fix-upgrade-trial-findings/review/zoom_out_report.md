# Stage 5: Initial Zoom Out (EGM)

Target: `design.md` of this change, as committed in `8d73b47` (271 lines). Two reviewers
ran in parallel against the Zoom Out standard: the Skeptical Architect (`egm-zoom-out`)
and the Inventive Catalyst (`egm-inventive-catalyst`). Code citations are to the
baseline at `8d73b47`: `planner.py`, `upgrade.py` and `sources.py` under
`.claude/skills/brain-upgrade/scripts/`, `SKILL.md` under `.claude/skills/brain-upgrade/`,
and `dev/check_manifest.py`.

## Skeptical Architect (zoom-out)

Verdict: no Blocker; approve with changes (2 Major, 5 Nit).

Context sufficiency passes: with `proposal.md`, the objective and motivation are clear, and
the Context facts match the baseline code.

Already lean: D1 reuses the zip branch, `Source.materialize` and `temp_folders`, and fixes
the root cause (the engine came from the clone's working tree). D2 reuses `Source.release`
and leaves `check_verified` alone. D4 fixes "Proposal taken whole" where it breaks, in the
up-to-date predicate. D3's key discovery reuses `render.py` through `planner.render`'s
error parsing; the truthy placeholder makes keys inside conditional blocks count. D6's copy
of graft's exact lines is the smallest change that makes existing bases equal the new
file.

### ZO-1 (Major): D5 adds a heuristic subsystem for a symptom D3 fixes at the root

D5 (lines 181-205) is a token scanner for paths and `/ns:name` commands, looked up in the
history index and the stamp, compared with two different trees, called from both
`plan_upgrade` and `plan_adopt`. Once values exist, D3 gives a fresh rendering and a diff,
where stale names either disappear (proposal taken whole) or show (merged by hand). The
baseline handles the same problem for `README.md` with one sentence (SKILL.md 204-205).
The design admits misses and false hits (199-201, 247-248). `renamed_to` skips any
candidate whose last segment differs (planner.py 396), so a folder token such as
`.claude/skills/reindex` (line 188) can never get its new name.
Recommendation: drop or defer D5 for one SKILL.md line; if it stays, limit it to file
tokens. Depends on ZO-2: dropping D5 is sound only if the owner sees a proposal on an
up-to-date plan.

### ZO-2 (Major): the route's middle step hits the early "Up to date" return

D3 places its warning in `finish()` to print before `summary()`'s early return (planner.py
676-678); D4 changes the up-to-date predicate only for `current` files. On the base D4
names (adopted straight onto the newest release): values saved, a null-hash file that
differs from its rendering is `edited` and not writable, so the plan is up to date
(planner.py 496-498), `summary()` returns before the instruction files, D3's warning is
gone (`.kb-onboard.json` exists), and SKILL.md 109-110 sends the agent to Phase 8.
`finish()` also says "the commit will add" `.kb-onboard.json` (planner.py 355-359), but
`apply` stops on an up-to-date plan (upgrade.py 438-440): on the "merge it by hand" branch
no file becomes `current`, D4 never fires, and the engine never commits the values file.
Recommendation: fix at the root, so an up-to-date plan does not hide the state of the
instruction files; at minimum, the route text and Phase 4 must say to run the second dry
run with `--diff`, not stop at "Up to date", and commit `.kb-onboard.json` with the
hand-merged files.

### ZO-3 (Nit): how Phase 1 picks `X.Y.Z` for a clone

Phase 3 resolves the clone again with `--to VERSION`; the design never says where the agent
gets `X.Y.Z` in Phase 1. Without `--to`, `fetch` falls back to the committed `HEAD` (no
tag), and Phase 3's `--to` then fails with "no such git ref" (sources.py 279-281); loud,
not silent. Suggestion: pin with `plan --ref <provenance.commit>` (exists, upgrade.py
1201), or at least state how Phase 1 picks the version.

### ZO-4 (Nit): reuse `planner.ignore_rule` in the release check

`planner.ignore_rule` (planner.py 84-97) already wraps `git check-ignore -v -z --no-index`
and discards negated rules, which `-v` reports with exit code 0. `dev/check_manifest.py`
already has the scripts folder on `sys.path`. Name the helper instead of the command.

### ZO-5 (Nit): a general rule with two carve-outs on day one

The `<folder>/**` shape filter keeps the rule away from the committed `.kb-template.json`
and `.kb-onboard.json`; `.kb-upgrade-backup/` needs a named exemption; Q2 exists only
because of the rule. "Never ships" and "ignored in a base" are different properties. The
guard is cheap and its root cause real, so keeping it is defensible; a narrower check
would avoid exceptions.

### ZO-6 (Nit): point the agent at the onboard interview for the meaning of each key

The agent knows only key names; a flag's meaning cannot be inferred from its name.
CONTRIBUTING.md 102-104: every placeholder has a question in `/b:onboard` and a key in its
mapping. Unverified: the onboard skill files other than `render.py` were not supplied.

### ZO-7 (Nit): code-level details at the design's altitude

The temp folder's name format (86), the round bound of the key search (125-130), the token
grammar (187-192) and the git command line (216-219) belong in tasks or code. Keep the
load-bearing ones: the truthy placeholder and "only template-shipped paths are named".

## Inventive Catalyst (TRIZ)

Advisory mode: Major or Nit only. Balanced (no false compromise): D1's core, D2, D3's key
discovery, D4 on its own, D6's choice of graft's lines and the release check, and "one
release late" for `fetch` (a property of the trust model).

### IC-1 (Major): the kept rule protects `apply`'s code path, not the file

The route kept by D3 (hand copy of `payload/render/<path>`, hand commit, a D4 cycle that
records the hash) writes the same bytes on the same consent as Alternative B, but outside
`apply`, without its guards: payload hash check and re-render from the verified template
(upgrade.py 113-121, 441-444, 501-503), "changed since the dry run" (446-450), links
(232-254, 538), uncommitted-changes refusal (545-550), backup and `undo` without git
(552-566), one transaction with rollback (594), and the output hash recorded in the same
stamp (517-521). Proposed: a per-file "take the proposal" decision, offered after the diff,
default keep, the same shape as a conflict's `overwrite`. Liabilities: the baseline
requirement "a null hash never does" changes; these files join `write_paths`; the old
SKILL.md that drives the upgrade into this release knows no such key, so the warning must
carry the syntax.

### IC-2 (Nit): `plan` could check that it runs the engine of the tree it reads

In the window before D1 reaches bases, the old `fetch` names the working tree's engine
while `plan` reads the tag; the commit comparison passes. Proposed: refuse when the running
`scripts/` differ from the tree's. Does not cover the trial's case (an old engine has no
such check); refuses a maintainer's uncommitted engine edits.

### IC-3 (Nit): in an adoption, values saved before the commit settle some files at once

With values on disk, an adoption records a real output hash for a file equal to R's
rendering (planner.py 164-171), so the next upgrade re-renders it by default. Proposed:
collect values inside the adoption cycle and say so in the warning. No gain for files
rendered from an older template or edited by hand.

### IC-4 (Nit): connect D5's list to an owner action

SKILL Phase 7 already turns renames into an offer for `README.md` and a one-line fix of an
ignore rule. Proposed: the agent offers to replace each named item with its new name, on
the owner's yes, in a commit of its own; items are candidates.

### IC-5 (Nit): graft's lines stop matching after a later `.gitignore` change

A base on 0.4.0-0.6.0 with graft's lines that skips this release gets a conflict once a
later release changes `.gitignore` (planner.py 445-447). Proposed: say so in Risks, and
have future `.gitignore` changes note that `overwrite` is safe when graft's lines are the
only local difference.
