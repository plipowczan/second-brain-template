# Proposal

## Why

One note can stop `/b:reindex` for the whole base. `build_indexes.py` uses the values of a
frontmatter as YAML gives them, and YAML gives text only for some of them:

| In a note | What happens | Which index files are left |
|---|---|---|
| `title: 2024`, `title: 2026-01-02`, `title: [a, b]` | `AttributeError`: a number has no `lower()` | a new `graph.md`, the old `catalog.md` and `vault-map.md` |
| `type: [a, b]` | `TypeError`: a list cannot be counted | new `graph.md` and `catalog.md`, the old `vault-map.md` |
| `tags: 5` | `TypeError`: a number is no list | the old ones |
| `title: "\ud83d\ude00"`, the way JSON writes an emoji | `UnicodeEncodeError`: PyYAML reads two halves of a character, and UTF-8 cannot hold a half | a new `graph.md`, **an empty `catalog.md`**, the old `vault-map.md` |

The error names a line of the script, not the note. `/b:lint` and `/b:export --okf` read all of
these notes without stopping.

The build also stops when `content/_indexes` is missing, although `brain-reindex` says to use it
"when an index file is missing".

## What Changes

- **Every value is shown as its text.** `title: 2024` is `2024`. `type: [a, b]` is
  `['a', 'b']`, as a list in `summary` already is. A `tags` value that is no list is one tag.
- **Two halves that belong together become the character**, in every key. A half on its own
  becomes U+FFFD, the replacement character, also in a file name, where Windows and Linux
  allow one.
- **`content/_indexes` is made when it is missing.** Without `content/` the script stops with
  one line that says so and makes nothing: it was most likely started in the wrong folder.
- **The three files are written at the end.** A build that stops for another reason leaves the
  old indexes as they were.

### The decision: the text of the value, not the file name

A list is no title, so its entry could have fallen back to the file name, as for a note without
a title. The text was chosen because the script already shows a list in `summary`, `date` or
inside `tags` that way, because the entry then shows what the note says, and because `/b:lint`
names the note: under `title_filename_mismatch`, or under `bad_type` for a type.

Non-goals:

- The text as it is written. YAML reads `title: 007` as 7 and `title: 12:30` as 750, and the
  entry shows that number. Quotes around the value keep it as it is.
- A note that is not UTF-8. It stops `/b:reindex` and `/b:lint` alike, so what to do with it is
  one decision for both. That is a follow-up.
- A build when the script is imported. It still builds then.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vault-indexes`: what the indexes show for a value that is not text or holds halves of a
  character, and when the files are written.

## Impact

- `.claude/skills/brain-reindex/scripts/build_indexes.py` and `test_build_indexes.py`.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- Entries of notes that the script could read before stay as they are.
- No new dependency, placeholder or manifest class; no release.
