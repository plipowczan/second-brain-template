# Proposal

## Why

One note saved in another encoding stops the tools for the whole base. A Windows editor can
save a note in a code page such as cp1250 or in UTF-16, and a copy can damage one byte. Every
script that opens the note then ends with a `UnicodeDecodeError` that names a byte, not the file:

| Command | Script | Today |
|---|---|---|
| `/b:reindex` | `build_indexes.py` | stops, the old indexes stay |
| `/b:lint` | `lint_scan.py`, `lint_links.py`, `note_types.py init` | stop, no report |
| `/b:review` | `metrics.py`, on top of `lint_links.py` | no metrics |

The scheduled maintenance stops at its first step. The owner has to find the file by hand.
`/b:export --okf` already handles such a note: it leaves it out for the reason `unreadable`.

## What Changes

- **The note is named, and the others are read.** `/b:reindex` prints a line `NOT READ` with
  the path and the line of the first byte that is not UTF-8. `/b:lint` lists it in a new issue
  class `unreadable`, the word the export uses.
- **It stays a note, known by its file name.** It counts in the totals, and links to it lead to
  it. Its catalog entry says that it was not read. No other class of lint lists it, because
  nothing in it was checked.
- **The metrics count it** the same way, so `/b:lint` and `/b:review` keep the same number of
  notes and orphans. Its own links and dates are not in the numbers, so the lists name it.
- **The pre-commit hook still blocks.** Today it blocks because the lint stops. Without a change
  a note whose type nobody can check would pass, so the hook blocks on `unreadable` too.

### The decision: no guess at the encoding

The scripts could read the note in a code page, or put a replacement character for every byte
they cannot read. The first is a guess, and a wrong one shows other letters without an error.
The second puts broken titles into the indexes. Saving the file as UTF-8 takes the owner a
moment and is right for every other tool too.

Non-goals:

- A byte-order mark in front of the frontmatter. The note is UTF-8, and lint lists it under
  `missing_frontmatter`.
- A `vault-map.md` that is not UTF-8. `/b:reindex` still stops on it, because it cannot keep its
  "Recent Changes".
- `/b:refactor` and `/b:gaps`, which also stop on such a file. `/b:refactor` changes files before
  it meets the note, so it needs a decision of its own. That is a follow-up.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vault-indexes`: a note that is not UTF-8 is listed by its file name.
- `lint-report`: the issue class `unreadable`, and the hook blocks on it.
- `vault-metrics`: such a note counts, and the lists name it.

## Impact

- `build_indexes.py` (brain-reindex); `lint_scan.py`, `lint_links.py` and `metrics.py`
  (brain-lint); `.githooks/pre-commit`; their tests and `tests/run_tests.py`.
- `SKILL.md` of brain-reindex, brain-lint and brain-review, and `okf.md` of brain-export.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- `lint_scan.py` prints one more key in `issues` and `counts`. `lint_links.py` prints what it
  printed before. On a base in which every note is UTF-8 nothing else changes.
- No new dependency, placeholder or manifest class; no release.
