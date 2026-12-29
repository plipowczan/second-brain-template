# Proposal

## Why

`/b:export --okf` keeps a note at home, with the reason `header`, when its frontmatter cannot
be read the way OKF 0.3 reads it. After `add-frontmatter-end-check`, `/b:lint` lists most of
these notes too. It is still silent on two headers, so for them the export's `detail` is the
only pointer:

- **A first line with white space after its `---`**, such as `--- ` with a space. OKF starts
  a frontmatter only at a first line that is exactly `---`, so a reader that follows it sees
  no frontmatter: the note loses its type, its title and a mark such as `publish: false`.
  The export refuses the note: "the first line of the file is not exactly ---".
  `lint_scan.split_fm` takes any first line that starts with `---`, so lint reads the note as
  before and says nothing. A tab or a non-breaking space after the dashes gives
  `invalid_yaml`, with a reason (`found character '\t' that cannot start any token`, or one
  about line 2) that points away from the first line.
- **A value that holds itself through an alias**, such as `a: &x [*x]`. PyYAML loads it, as a
  list that contains itself, and `build_indexes.py` reads the note. The export refuses it,
  because such a value cannot be written out again: "a value that holds itself through an
  alias". Lint says nothing.

## What Changes

- **`frontmatter_end` also names the first line**: when lint reads a frontmatter in the
  note (the file starts with `---`) and its first line, without its line break, is not
  exactly `---` but is `---` once white space and a byte-order mark are taken away (`--- `, `---` and a tab, `---` and a non-breaking space), as
  `<path> (line=1, problem=the first line of the file is not exactly ---)`. The rule is the
  one `okf_export.read_header` applies. Like the closing line, it is checked whether or not
  the YAML composes, so a tab after the dashes gives this finding next to `invalid_yaml`.
- **A new issue class `alias_loop`**: a list or mapping in the frontmatter that holds itself
  through an alias, as `<path> (line=N)`, N being the line where that value starts, the line
  the export names. One finding per note: the first value the export's walk finds (depth
  first, in the order of the header, a key before its value). A value used twice through an
  alias (`a: &x [1]` and `b: *x`) holds nothing of itself and gives no finding.
- **`not_checked` names `alias_loop` when PyYAML is missing**, next to `invalid_yaml`,
  `duplicate_key` and `frontmatter_end`.
- **Neither blocks the pre-commit hook.**
- **brain-lint** `SKILL.md` describes both and their next steps; **brain-export**'s `okf.md`
  no longer names them as notes lint does not list.

Decisions taken here, each the smaller choice:

- **The first line goes in `frontmatter_end`, not in a class of its own.** It is the other
  line that bounds the frontmatter, and the fix is the same: delete what follows the `---`.
  The class keeps its name, as a frontmatter has two ends; `add-frontmatter-end-check` is not
  released, so its wording in `SKILL.md` and in the scanner's docstring is widened from "the
  end" to "a `---` line that bounds the frontmatter".
- **The export's rule, not a wider one.** A first line such as `----`, `---x` or `--- # c`
  is not refused by the export: it reads such a file as one without a header. Lint takes the
  same file for a note with frontmatter, so the two disagree there too, but which reader is
  right is a question for the export (see Non-goals). Naming only what the export refuses
  keeps the class's claim exact, and the test that compares the two scripts can hold both
  ways.
- **A new class for the alias, not `invalid_yaml`.** PyYAML loads the header and the index
  builder reads it; `invalid_yaml` means that PyYAML cannot load the header (decided in
  `add-okf-lint-checks`, and kept in `add-frontmatter-end-check`). The fix differs too: write
  the value out, or let the alias point at a value it is not part of.
- **A loop is found on the path, not with a set of nodes already seen.** The walks that
  `duplicate_key` and `in_written_value` use stop at a node they saw before, which is right
  for them and would be wrong here: an alias that only repeats a value elsewhere is ordinary
  YAML. The walk keeps the nodes it is inside and the nodes it has finished, as the export's
  `in_itself` does, and does not recurse, so a deeply nested header cannot end the scan.
- **One finding per note.** The export stops at the first loop, and a header with two is a
  rarity; the line named is the one the export names.
- **Neither blocks the hook**, like the other classes that follow OKF. The note keeps its
  type for every tool in the base.
- **A copy of the rule, not an import**, for the reasons of `add-frontmatter-end-check`:
  `okf_export.py` exits at import without PyYAML, and an upgrade can leave an owner-edited
  `brain-export` next to a newer lint. The test that runs both scripts on one table of headers
  gets the new cases.
- **Both need PyYAML**: `alias_loop` reads the composed YAML, and `frontmatter_end` needs
  PyYAML as a whole (decided in `add-frontmatter-end-check`), so the first line is not checked
  alone either.

Non-goals:

- A first line that the export does not refuse but reads as no frontmatter: `----`, `---x`,
  `--- # c`, `--- &x`. Lint takes these files for notes with frontmatter; the export copies
  them as notes without one, and then does not see a `publish: false` in what lint reads as
  the frontmatter. That is a question for the export, a follow-up.
- A blank or indented first line, or a byte-order mark before the `---`: the export refuses
  these too, and lint already lists them under `missing_frontmatter`.
- A change to how `build_indexes.py` or `okf_export.py` reads a header.
- A change to a note. Lint reports, the owner decides.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `lint-report`: `frontmatter_end` also names the first line; a new issue class
  `alias_loop`, named in `not_checked` without PyYAML and not blocking the pre-commit hook.

## Impact

- `.claude/skills/brain-lint/scripts/lint_scan.py` and `test_lint_scan.py`;
  `.claude/skills/brain-lint/SKILL.md`; `.claude/skills/brain-export/okf.md`;
  `tests/run_tests.py` (the hook lets both through).
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- The next `/b:lint` of a base may list notes it did not list before. Nothing blocks.
- No new dependency, placeholder or manifest class; no release.
- This change builds on `add-frontmatter-end-check` (PR #60): it is archived after that one,
  and the requirements it modifies are written from that change's text.
