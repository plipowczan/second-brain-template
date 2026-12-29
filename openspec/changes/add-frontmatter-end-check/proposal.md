# Proposal

## Why

`/b:export --okf` keeps a note at home, with the reason `header`, when its frontmatter cannot
be read the way OKF 0.3 reads it (design D3 of `add-okf-export`). `/b:lint` lists most of
these notes too, as `missing_frontmatter`, `invalid_yaml` or `duplicate_key`. It is silent on
two mistakes, so for them the export's `detail` is the only pointer:

- **An indented `---` inside the frontmatter**, outside a block scalar (`|`, `>`) or a quoted
  value: `publish: false` followed by ` ---`. It is most likely an end line typed with a
  space in front. YAML reads it as part of the value above it, so lint sees
  `publish: false ---` and nothing wrong, while `build_indexes.py` ends the header at that
  line and loses every key below it. The export refuses the note, because the mark the
  owner set would be lost.
- **A closing line with something after its `---`**, such as `--- ` or `----`.
  `lint_scan.split_fm` takes the first line that starts with `---` for the end. A reader
  that follows OKF needs a line that is exactly `---`, so it reads on: it finds no end, or
  takes the body for YAML. After `----`, `build_indexes.py` loses the whole header too.

Three readers in this repository then disagree on where the header ends, and the owner learns
of it only from an export.

## What Changes

- **A new issue class `frontmatter_end` in `lint_scan.py`**, one finding per line, as
  `<path> (line=N, problem=…)`. The problem is worded as the export words it: `an indented
  --- outside a | or > or quoted value`, or `the closing line is not exactly ---`.
- **The same rule as the export.** The indented line is found as `okf_export.read_header`
  finds it: a line that is `---` once white space is stripped, not inside a block scalar or
  a quoted value of the composed YAML (`in_written_value`). The closing line is the line
  `split_fm` ends at, which must be exactly `---`; the line break (LF or CRLF) is not part
  of it. A test runs both scripts on the same headers and compares the verdicts and lines.
- **`not_checked` names `frontmatter_end` when PyYAML is missing**, next to `invalid_yaml`
  and `duplicate_key`.
- **brain-lint** describes the class and its next steps; **brain-export**'s `okf.md` says
  that lint lists these notes now.

Decisions taken here, each the smaller choice:

- **A new class, not details of `invalid_yaml`.** Both headers load in PyYAML, and
  `invalid_yaml` means that PyYAML cannot load the header (decided in
  `add-okf-lint-checks`). Folding them in would make that definition false, and the fix is
  a different one: remove the space in front, or what follows `---`.
- **One class for both mistakes.** Both are about the line where the header ends, as the
  layout breaches of `index.md` and `log.md` share `reserved_name`.
- **It does not block the pre-commit hook**, like the other classes that follow OKF. The
  note still has its frontmatter, and the hook blocks only what hides a note's type.
- **A copy of the rule, not an import.** `okf_export.py` exits at import when PyYAML is
  missing, which would end the lint instead of naming `not_checked`; and an upgrade can
  leave an owner-edited `brain-export` next to a newer lint. The rule is a few lines; the
  test that compares the two scripts keeps them together, as `okf_export.py` does with the
  name lookup of `build_indexes.py` (design D5 of `add-okf-export`).
- **The class needs PyYAML as a whole.** Without the composed YAML the indented line cannot
  be told apart from a line of a block scalar. A class half checked would read as clean for
  the other half, so the closing line is not checked alone either.
- **Lint keeps the end it has always taken**, the first line that starts with `---`, so
  `parse_fm`, `complete_fm` and every other class read the notes as before. The new class
  says when that line is not the end other readers take.
- **The indented line is not checked when the YAML does not compose.** `invalid_yaml`
  names that note already, and the export stops at the same point.

Non-goals:

- The other two headers the export refuses and lint does not name: a first line with spaces
  after its `---`, and a value that holds itself through an alias (`a: &x [*x]`). They are
  follow-ups.
- A change to how `build_indexes.py` or `okf_export.py` reads a header.
- A change to a note. Lint reports, the owner decides.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `lint-report`: a new issue class `frontmatter_end`, named in `not_checked` without PyYAML
  and not blocking the pre-commit hook.

## Impact

- `.claude/skills/brain-lint/scripts/lint_scan.py` and `test_lint_scan.py`;
  `.claude/skills/brain-lint/SKILL.md`; `.claude/skills/brain-export/okf.md`;
  `tests/run_tests.py` (the hook lets the class through).
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- The next `/b:lint` of a base may list notes it did not list before. Nothing blocks.
- No new dependency, placeholder or manifest class; no release.
