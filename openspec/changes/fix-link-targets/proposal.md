# Proposal

## Why

Four scripts read links, each with its own code: `build_indexes.py`, `lint_links.py`, `okf_export.py`
and `refactor.py`. #80 taught the last one that `[[templates/tool]]` names a file and no note, and
left the other three as they were. Seen in bases made by hand on Windows, with 0.9.1:

| Command | Base | Result |
|---|---|---|
| `/b:lint` after `tool` was renamed | `_raw/tool`, and a note with `[[_raw/tool]]` | the link is listed as broken, and it is right |
| `/b:lint` | `AI/tool`, no `_raw/tool`, and a note with `[[_raw/tool]]` | the link passes, and the source is gone |
| `/b:reindex` | `AI/tool`, `templates/tool`, `DEV/Ref` with `Template: [[templates/tool]]` | `graph.md` has `DEV/Ref -> AI/tool` |
| `/b:export --okf` | the note `Mint` with `source: "[[_raw/processed/Mint]]"` | the note is its own source |
| `move --old AI/Main --to DEV/Sub` | `AI/Main` with `[[../_raw/src]]` and `![[./near.png]]` | both links stay and name no file from the new folder |
| `rename --old Old --new New` | `AI/Old`, and a note with `[[old]]` | `{"changed": []}`, and the link is broken |

## What Changes

- **A path into a folder whose files are no notes leads to no note**, in `graph.md`, in lint and in the
  export, as in `/b:refactor` since #80. These are the folders directly below `content/` that hold no
  notes: `templates/`, `_raw/`, `_outputs/`, `_indexes/`, `ATTACHMENTS/` and hidden ones.
- **Lint checks such a link as a file.** A path into `_raw/`, `_outputs/` or `_indexes/` is broken when
  there is no such file. Links into `templates/` and `ATTACHMENTS/` and to pictures pass, as before.
- **`refactor.py move` gives the relative links of the moved note the path below `content/`**, when
  they name a file or lead to a note, and would name something else from the new folder.
- **`refactor.py` does not count letter case**, when no note has the name as the link writes it.
- The skill texts say so, and the remark that lint may list a right link after a rename is gone.

### The decision: four small changes and no common module

- Each script runs on its own in a base, and a base may have been upgraded in part. So the rule is
  written in each of them, and a test in each pins the same cases. A test of the export already
  compares it with `graph.md`.
- `build_indexes.py` writes the indexes when it is imported, so the others could not use its code.

### The decision: a retired note is a note

`_graveyard/` is no folder of files here. `[[_graveyard/Old]]` is read as before in all four scripts.
What a link to a retired note means is the matter of #79 and #80.

### The decision: letter case comes last

- Obsidian and lint do not count it. `graph.md` does, and stays so: it shows a target in other letters
  as it is written. Changing that would change the incoming links in every base.
- So `refactor.py` first reads a link as `graph.md` does. Only a link that leads to no note there is
  looked up without regard to case, first by its path and then by its name.
- A note in use comes before a retired one, also when the retired one has the very letters of the
  link. Lint takes the link for one to the note in use, and lists it as broken once that note is gone.
  For a merge of the retired one nothing tells which of them such a link means, so `relink` refuses, as
  it does since #80 when both have the same letters.
- The folders of files are compared letter for letter, in all four scripts, as the folders on the disk
  are. `[[_RAW/articles/old]]` names a source all the same, so `refactor.py` does not go on to look for a
  note `Old`. It reads such a link as in 0.9.1.

### The decision: a relative link gets the full path

- `[[../../AI/Other]]` would be right too, and wrong again after the next move. A path below `content/`
  holds from every folder, and it is what this script writes everywhere else.
- A link that names the same file from the new folder stays: `[[../_raw/src]]` after a move from `AI/`
  to `DEV/`.
- A link to a file that does not exist stays. There is nothing it could be changed to.

Non-goals:

- A relative link to one of two notes with the same name. `graph.md` reads `[[../DEV/New]]` by its name
  and shows `AI/New` for it. All four scripts follow `graph.md` here, so the link stays at a move,
  and a rename or a merge of `AI/New` still takes it for a link to that note, as in 0.9.1. To read
  `./` and `../` as paths would change all four, and the edges in existing bases. It is a change of its
  own. `SKILL.md` says how to find these links.
- Letter case in `graph.md`, see above.
- Links that an earlier move left behind. `CHANGELOG.md` says where to look.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-refactoring`: letter case, and the relative links of a moved note.
- `vault-indexes`: a path to a file that is no note leads to no note.
- `lint-report`: such a path is checked as a file.
- `okf-export`: such a path means no note, in a header too.

## Impact

- `build_indexes.py` (brain-reindex), `lint_links.py` (brain-lint), `okf_export.py` (brain-export),
  `refactor.py` (brain-refactor), their tests, and `tests/run_tests.py`.
- `SKILL.md` of brain-reindex, brain-lint and brain-refactor. The frontmatter stays, so the Codex stubs
  do too.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- Existing bases: after `/b:reindex` a note may have fewer incoming links in `graph.md`, and lint may
  list more orphans and more broken links into `_raw/`. All of them were hidden before.
- No new dependency, placeholder or manifest class; no release.
