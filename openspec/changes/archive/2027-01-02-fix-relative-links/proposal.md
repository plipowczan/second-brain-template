# Proposal

## Why

`[[../DEV/New]]` names a path from the folder of its note. Obsidian can insert links in this form: its
setting "New link format" has the option "Relative path to file". `graph.md`, the export and
`/b:refactor` read such a link by its name alone. With one note of that name this gives the same note.
With two it may give the other one. Seen on Windows with 0.9.1 and with `main` after #82, in a base with
`AI/New`, `DEV/New`, `AI/Q` with `[[../DEV/New]]` and `DEV/Q2` with `[[./New]]`:

| Command | Result |
|---|---|
| `/b:reindex` | `graph.md` has both links at `AI/New` |
| `rename --old AI/New --new Fresh` | both links become `[[AI/Fresh]]`, and nothing says that they meant `DEV/New` |
| `relink --old AI/New --new Target` | both become `[[Target]]` |
| `rename --old DEV/New --new Fresh`, `move --old DEV/New --to ZED` | neither is changed, and both lead to `AI/New` afterwards |
| `links --old DEV/New` | lists none |

#82 left this as a change of its own, because it changes edges in existing bases.

## What Changes

- **A link with `./` or `../` leads to the note whose path it names from the folder of its own note**, in
  `graph.md`, in `/b:export --okf`, in a header too, and in every command of `refactor.py`.
- **A path that no note has is read by its name**, as before.
- **After a rename or a move such a link leads to the note it led to before.** It is changed when it
  would lead elsewhere: also when it was read by its name, and a note gets the path it names.
- The remark in `SKILL.md` on links to write in by hand is gone.

### The decision: the name still counts when no note has the path

- `[[../DEV/New]]` with the only `New` in `AI/` leads to `AI/New` in `graph.md`, as `[[DEV/New]]` does. A
  base may hold many such links from notes that were moved by hand. To show them as leading to no
  note would take edges away and repair nothing.
- So a base without two notes of one name gets the same `graph.md` as before.

### The decision: letter case counts for the path

- `[[../dev/New]]` is read like `[[dev/New]]`: `graph.md` compares paths letter for letter and goes on to
  the name. `refactor.py` and the export follow it, and only then look without regard to case.
- A merge of a retired note is the one place where this shows without two notes in use. With
  `_graveyard/DEV/old` and the note `AI/Old`, `[[../ai/old]]` has the path of the second one in other
  letters. Until now `relink` refused because of it. Now it leaves the link, as it does `[[ai/old]]`.

### The decision: a note that comes back from `_graveyard/` keeps its links

- `/b:curate` moves the file and leaves its links as they are. So `[[./New]]` in `_graveyard/Q` was
  written in the folder the note was in, and from `_graveyard/` it names nothing. Read by its name it may
  give the other one of two notes, and `move` would write that one in.
- So such a link stays when it names a note or a file from the new folder. Every other one is treated
  as in any note.

### The decision: a folder is no note

- `[[../AI/]]` names a folder. When the path ends in `/` or `..`, it is not taken for the note `AI`.

Non-goals:

- Lint. It counts the notes that are linked by their names, so a link to one of two notes with the
  same name counts for both, with a folder in the link or without. That stays.
- Links that an earlier rename or merge changed. `CHANGELOG.md` says where to look.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-refactoring`: a relative link leads to the note with its path. The requirement that such a link
  stays when the indexes read it otherwise is removed.
- `vault-indexes`: the same rule for `graph.md`.
- `okf-export`: the same note as `graph.md`, in the text and in a header.

## Impact

- `build_indexes.py` (brain-reindex), `okf_export.py` (brain-export), `refactor.py` (brain-refactor),
  their tests, and `tests/run_tests.py`.
- `SKILL.md` of brain-refactor and brain-reindex. The frontmatter stays, so the Codex stubs do too.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- Existing bases: after `/b:reindex` a relative link to one of two notes with the same name may be at the
  other one in `graph.md`. Nothing else changes there.
- No new dependency, placeholder or manifest class; no release.
