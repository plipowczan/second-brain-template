# Proposal

## Why

`/b:export --okf` reads a header only when the first line of the note is exactly `---`
(OKF 0.3 §4). A first line that is `---` once white space and byte order marks are stripped,
such as `--- `, is refused with the reason `header` (design D3 of `add-okf-export`). Any
other first line that starts with `---` (`----`, `---x`, `--- # c`, `--- &x`) makes
`read_header` answer that the note has no header. The note is then copied as a note without
one, and `held_back` never sees the marks below that line: a `publish: false`,
`draft: true` or `private: true` there is lost, and the note leaves the base.

Other readers in this repository take such a file for a note with a header.
`lint_scan.split_fm` opens the header at any first line that starts with `---`, so lint
reads `publish: false` below it, and the owner has every reason to think the note is
marked. Reproduced with `--preview` on a temporary base: a note with `publish: false` below
each of the four first lines, with LF and with CRLF, was in the copy; the one below `--- `
was not. So was a note with only CR line ends: lint reads it in text mode and sees its
header, while the export sees one long first line that starts with `---`.

The export is not released yet. This closes the gap before the release that ships it.

## What Changes

- **`read_header` refuses a first line that starts with `---` but is not exactly `---`**,
  the line break (LF or CRLF) not counted, with the detail
  `line 1: the opening line is not exactly ---`. The note stays home with the reason
  `header`, as every note does whose header cannot be read.
- **The existing rule runs first.** A first line that is `---` once white space and byte
  order marks are stripped keeps its detail, `the first line of the file is not exactly ---`,
  which the tests of `lint_scan.py` compare with.

Decisions taken here, each the smaller choice:

- **Refuse, do not read.** Reading the lines below `----` as a header would make the export
  guess at a header that readers following OKF do not see. Refusing keeps the rule of D3: a
  note whose header OKF cannot read stays home, and the owner fixes one line.
- **The test is literal**: the first line of the file, as stored, starts with `---`. A note
  that opens with a byte order mark, a space or a blank line before `--- # c` is still
  copied as a note without a header. No reader in this repository takes those for a header
  (`lint_scan.split_fm` needs the file to start with `---`), so no mark is lost there.
- **A note without a header keeps its later lines.** A line `----` further down, a rule, is
  text as before, and such a note is still copied.
- **A new requirement, not a change of "A note whose header cannot be read stays out".**
  `fix-deep-okf-headers` rewrites that requirement, and two full-text modifications of one
  requirement would overwrite each other when the second is archived.

Non-goals:

- `/b:lint` naming these first lines. It reports nothing for `--- # c` or `--- &x`, and
  `invalid_yaml` for `----` and `---x`, so the export's `detail` is the only exact pointer.
  A follow-up.
- A change to how `build_indexes.py` or `lint_scan.py` reads a header.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `okf-export`: a first line that starts with `---` but is not exactly `---` keeps the note
  at home with the reason `header` and a detail that names line 1.

## Impact

- `.claude/skills/brain-export/scripts/okf_export.py` and `test_okf_export.py`.
- `CHANGELOG.md`: the `[Unreleased]` entry of `/b:export --okf`, which is not released yet.
- A note that opens with `----` and no header meant, such as a rule on its first line, now
  stays home too; the detail names the line to change.
- No new dependency, placeholder or manifest class; no release.
