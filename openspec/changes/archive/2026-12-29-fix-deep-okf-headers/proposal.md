# Proposal

## Why

`okf_export.read_header` reads every note's header before the copy is written (design D3 of
`add-okf-export`). PyYAML composes a header a few hundred lists deep. Its own limit, at about
480 levels with the default stack, raises a `RecursionError` inside the `try` around the
parser, so such a note stays home with the reason `header`. Below that limit two things
fail outside the `try`:

- **The walks over the header.** `repeated_key`, `in_itself` and `in_written_value` call
  themselves once or twice per level. Around 360 levels they raise `RecursionError`. One
  such note ends the whole run with a traceback and exit code 1: no report, no copy.
- **The writer of the copy.** A header in braces, or one with an alias, is written out again
  with `yaml.dump`, which calls itself about three times per level. From about 330 levels it
  raises `RecursionError` while the copy is being built, after every check of `read_header`
  passed, so making the walks iterative alone is not enough.

Where exactly each fails depends on how much stack the caller has already used, so the same
note may pass when the notes are read and fail when the finished copy is read again.

## What Changes

- **The three walks keep their way in a list, not on the stack.** They give the same answers
  as before, the first key written twice still in the order of the text, for a header of any
  depth that PyYAML composes. `lint_scan.yaml_defects` walks the same way.
- **A header with more than 100 lists and mappings inside one another cannot be read.**
  `read_header` counts them along the deepest way down, aliases followed, because the
  writer expands every alias. The note stays home with the reason `header` and a detail
  that gives the line. 100 levels is far more than any note holds, and few enough that
  PyYAML and the checks of the finished copy stay well clear of the stack's limit.

Decisions taken here:

- **A fixed limit, not `RecursionError` caught where it happens.** A caught error gives a
  verdict that depends on the stack left, and `read_header` runs both on the notes and on
  the finished copy, from different depths. A fixed number gives one verdict for one header
  wherever it is read, as D3 asks of the one strict reader. It also covers the writer, which
  runs outside `read_header`.
- **Counted with aliases followed.** That is what `yaml.dump` sees once `Dumper` expands the
  aliases. A header shallow as written but deep through its aliases is refused too.
- **The depth check runs last.** A header that was refused before keeps its detail, so the
  test of `lint_scan` that compares its findings with the export's details stays valid.

Non-goals:

- `/b:lint` naming such a header. Its composer gives up at about 330 levels (`invalid_yaml`),
  so a header between 101 and that depth is named only by the export's `detail`. A
  follow-up.
- A header whose aliases double the size of a value line by line. It is shallow, but the
  writer expands it, and the time it takes doubles with every line. A different problem,
  not one of depth. A follow-up.
- Any other rule of D3.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `okf-export`: a header with more than 100 lists and mappings inside one another, aliases
  followed, cannot be read; an unreadable header keeps only its own note out.

## Impact

- `.claude/skills/brain-export/scripts/okf_export.py` and `test_okf_export.py`.
- `CHANGELOG.md`: the `[Unreleased]` entry of `/b:export --okf`, which is not released yet.
- No new dependency, placeholder or manifest class; no release.
