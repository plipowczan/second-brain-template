# Stage 7: Critic Review (EGM)

Target: `design.md` of this change as committed in `8d73b47`, lines 1-271 (FeatureRange:
the whole file). Three reviewers in parallel: design (`egm-design`) and structure
(`egm-structural`) against the feature-spec standard, style (`egm-style`). Line numbers
refer to that version. Code citations are to the baseline at `8d73b47`.

## Design (egm-design)

Verdict: no Blocker, 5 Major, 9 Nit. Revise before acceptance. None repeats an earlier
stage's finding; where one touches one, the new point is stated.

- **DE-M1 (Major). D3 has the agent write `.kb-onboard.json` into the base before the
  owner approves a plan** (lines 145-152, 238-241). It breaks the skill's rules "Nothing in
  the base changes until the owner approves a plan", "plans and decision files go to the
  temp directory, never into the base" and "A rejection ends the cycle: nothing was
  written", which the spec delta does not modify. A rejected plan leaves the file; without
  git it is not in `apply`'s backup, so `undo` never removes it. Fix: evaluate
  `plan --values <file outside the base>`: the dry run renders with those values, the plan
  records them, and `apply` writes `.kb-onboard.json` through its existing `values`
  mutation (inside the transaction, backed up, checked by `commit`); "values to save"
  counts as pending on a same-version base. Adopt it, or list it as an alternative with a
  reason and amend the skill's rules.
- **DE-M2 (Major). D6 adds a conflict for every base with a customized `.gitignore`, and
  "as today" is wrong** (lines 66-67, 207-214, 226-250; manifest delta 24-26). Today S == B
  for `.gitignore` on 0.4.0+, so an edited file gets a silent `keep (yours)`, graft-only
  bases included. D6 makes S != B, so every base whose `.gitignore` has any other edit
  becomes a CONFLICT that `apply` refuses until answered. Fix: a Risks entry and a
  CHANGELOG line ("answer keep; the stamp then records the new hash"); weigh treating an
  exact trailing graft block as a known local addition; add "otherwise unedited" to the
  scenario; add a test that the 0.4.0-era `.gitignore` plus graft's block (LF and CRLF)
  hashes equal to the new file.
- **DE-M3 (Major). The "lags behind" signal is a proxy that misses the case D4 is built
  for** (lines 60-63, 132-140, 177-178; delta 26-31). In an adoption the stamp entry is
  synthesized from release R's template, so for a base adopted straight onto the newest
  release no file is named as lagging, although a pre-0.1.0 `CLAUDE.md` is stale. Without
  values nothing can tell whether a file lags. Fix: say what is knowable ("the template
  changed since the stamp's record"; in an adoption, unknown), give the route equal weight
  for every `no-values` file, and state that D5 is the only staleness signal without
  values.
- **DE-M4 (Major). D1 enforces its goal only by convention, and its mitigation arrives
  after the fault** (lines 57-58, 82-106, 235-237, 258-260). Stamped bases get the new
  `fetch` and skill text one release late; the CHANGELOG mitigation is seen only in Phase
  4, after the wrong engine ran the dry run; a local tag can move between `fetch` and
  `plan`. Fix: an engine self-check in `plan`: compare the hashes of its own engine files
  with the same paths in the source tree it read, and warn or refuse on a mismatch. It
  covers every route (clone, Bootstrap, stale skill copies, hand runs, a moved tag). Say
  which `SKILL.md` copy Bootstrap reads.
- **DE-M5 (Major). D4 rewrites a standing requirement with a single path** (lines
  168-179). Weigh (a) a narrower trigger, only a `null` or missing output hash, and (b) let
  `apply` act on a plan whose only change is the stamp, without redefining "up to date".
- **DE-N1 (Nit). D2 has no alternative and no Risks entry.** A clone now shows `v0.6.x`
  where it showed "not a tagged release", a stronger-looking claim from an unverified
  source; anyone can move a local tag. Consider `claimed_tag`, or show the tag only in the
  warning; add a Risks line.
- **DE-N2 (Nit). D3 alternative A's rejection reason is inaccurate** (lines 159-162). A
  `null`-hash file is never re-rendered by any release, not "until the next release"; the
  real reasons are that `apply` returns on an up-to-date plan (so it cannot save values on
  a same-version base) and that the values must exist at the dry run so the proposal is
  visible before `apply`.
- **DE-N3 (Nit). `missing` mixes flags and placeholders** (lines 125-137). A flag the
  agent writes as the string "false" keeps its block. Keep two lists and say flags take
  true or false.
- **DE-N4 (Nit). D5's "once shipped" set is too wide** (lines 187-190). The history index
  also holds author-class paths, and in an adoption it holds states newer than R, so a
  path R does not ship yet would be reported as removed. Restrict to owned-class paths
  and, in an adoption, to states in R's history.
- **DE-N5 (Nit). D5 skips files that end up not written** (lines 183-184). The owner can
  decline the default `AGENTS.md` re-render (`"rerender": []`); then its stale names are
  never reported. Scan every instruction file and mark what the planned re-render fixes.
- **DE-N6 (Nit). "Each file is then a proposal" is not always true** (lines 138-148). A
  stamp whose output hash equals the file (values lost later) gives `writable`, and
  `AGENTS.md` is re-rendered by default.
- **DE-N7 (Nit). A stamp-only `apply` commits as "upgrade to <version>"** with "0
  written", and the closing message says "Upgraded to". Give it its own subject.
- **DE-N8 (Nit). The Migration Plan overstates when D3 takes effect** (lines 256-257). Its
  engine part acts in the upgrade to this release, but its Phase 4 skill text comes from
  the base's own `SKILL.md`, one release late for stamped bases; the plan's warning
  carries the route, which partly mitigates it.
- **DE-N9 (Nit). D1's Bootstrap should say which source the plan reads, and the problem
  statement is only a reference** (lines 100-106, 5). The plan keeps the clone as SOURCE
  with `--to X.Y.Z` and the zip only supplies the engine: an adoption onto an older R
  reads R from the clone's tag, and with the zip as source it falls back to a download and
  fails offline. Add a short summary of the four findings.

Not verifiable from the supplied context: graft's exact bytes and behaviour, the content
of commit `604c2ad`, and "`.gitignore` is the same in every release since 0.4.0".

## Structure (egm-structural)

Verdict: revise; no Blocker, 5 Major, 8 Nit. The hierarchy passes (H1, six H2, D1-D6 as
H3); Goals and Non-Goals are covered; Alternatives and Risks only partly.

- **ST-M1 (Major), lines 43-45.** The code span with graft's comment escapes backticks
  with `\``, which CommonMark does not honour inside a code span: the rendered comment is
  broken, and D6 depends on its exact bytes. Fix: a fenced block, pointed to from D6.
- **ST-M2 (Major).** No rejected alternative for D2 (a `claimed_tag` field, as
  `claimed_repository` beside a `null` `repository`), D4 (refresh the stamp on an
  up-to-date plan; record the hash when the owner takes the proposal), the release check
  (a graft-only test; all patterns), or D3's key discovery (a key-listing function in
  `render.py`; reliance on the error text is not recorded).
- **ST-M3 (Major), Risks.** No security entry for D2 (an unverified tag in the field a
  download verifies) and no entry for the release check.
- **ST-M4 (Major).** The end-to-end route of goal 3 is spread over four places: how many
  commits, which "the commit" means, that the warning never mentions `apply`/`commit`,
  and how it fits "one commit per cycle". Fix: one numbered route naming who acts.
- **ST-M5 (Major), cross-document.** The baseline scenario "Render inputs missing" (THEN
  "rendered files are only reported as proposals") contradicts D3, and the delta neither
  modifies nor removes it. Fix: a MODIFIED entry for its requirement; name the existing
  requirements each decision affects.
- **ST-N1 (Nit).** D6 bundles two decisions, the release check has no goal, and the
  Migration line "D3–D6 act in the upgrade" does not hold for an author-class check.
- **ST-N2 (Nit).** Decision blocks use different orders and labels ("Rejected" vs "Not
  taken"); use "Deferred (Qn)" for a deferral.
- **ST-N3 (Nit).** User-facing strings: blockquote vs inline quotes; say which are exact.
- **ST-N4 (Nit).** Q2 has no question sentence; D6's exemption does not cite Q2.
- **ST-N5 (Nit).** The interim route for D1/D2 appears twice, with the `git archive`
  command spelled three ways.
- **ST-N6 (Nit).** `604c2ad` and requirement names cited without paths or full names.
- **ST-N7 (Nit).** Context bullets differ in form and order, and one describes a defect.
- **ST-N8 (Nit).** No trace from decisions to findings, requirements and tasks; the
  proposal lists D5 before D4.

## Style (egm-style)

Verdict: no Blocker, 7 Major, 17 Nit. The tone fits the house style.

- **SY-M1 (Major), lines 84-87.** The folder name `<repo name>-<version>-<commit12>` does
  not fit `cleanup`, which deletes only `kb-upgrade-…` folders in the temp directory.
  Read literally, "Phase 8 deletes it" is false. (The code nests the named folder in a
  `kb-upgrade-…` folder and lists that one; the text has to say so.)
- **SY-M2 (Major), lines 100-106.** Nothing says where a clone's X.Y.Z comes from; two
  implementations could install different trees.
- **SY-M3 (Major), line 63.** "Later releases re-render them by default" holds only for
  `AGENTS.md`; the others are re-rendered on request.
- **SY-M4 (Major), lines 199-200.** "A base's own skills are never named" goes too far: an
  edited skill the owner kept at a path the template removed is named.
- **SY-M5 (Major), lines 238-246.** Risks state behaviour the document does not support:
  that `apply` refuses when `.kb-onboard.json` changed (cite it), that only bases from
  before 0.2.0 lack the file, and that D4 triggers only on a missing entry (also on a
  differing one).
- **SY-M6 (Major), lines 43-44.** The same broken code span as ST-M1.
- **SY-M7 (Major), line 258.** "Act from the release after this one" reads as "ships in
  the next release"; the workaround command is spelled three ways (`git archive` without
  `--format` writes a tar to stdout).
- **SY-N1-N17 (Nit).** Goals go further than their decisions (goal 4: slash-less names;
  goal 5: only on 0.4.0+ with no other edits); "matches the new template" on the same
  version; "(now …)" states a guess as fact; "now equals the new file" needs its
  condition; the README non-goal names no work; "way out" and "route" mixed and the route
  scattered; line 49 blames `plan` instead of the engine; a misquoted SKILL phrase; line
  184 misreadable; `finish()` not introduced; ": it lags behind" repeats; D4's heading;
  D6's heading and bullets; D6's release check never reaches a base; Q2 states no
  question; CONTRIBUTING's description of the check; small wordings.
