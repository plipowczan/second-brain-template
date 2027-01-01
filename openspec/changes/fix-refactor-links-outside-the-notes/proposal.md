# Proposal

## Why

A review of #78 found two cases in which `refactor.py` ends with code 0 and the links are wrong.
Seen in empty bases on Windows:

| Command | Base | Result |
|---|---|---|
| `rename --old Old --new tool` | `AI/Old`, `DEV/tool`, `templates/tool` | `Template: [[templates/tool]]` becomes `Template: [[DEV/tool]]` |
| `rename --old tool --new New` | `DEV/tool`, `templates/tool` | it becomes `[[templates/New]]`, which is no template. So it was before #78 |
| `relink --old tool --new New` | the same | it becomes `[[New]]`. So it was before #78 |
| `relink --old _graveyard/TOOLS/Old --new New`, after the file was moved there | an older `_graveyard/Old` | `{"changed": []}`. `[[Old]]` and `[[TOOLS/Old]]` stay broken. `--old Old` is refused; before #78 it changed both |
| `relink --old _graveyard/AI/Old --new New`, after the file was moved there | `DEV/Old` | `{"changed": []}`. `[[AI/Old]]` leads to `DEV/Old` by now |

The same happens with links into `_raw/`, `_outputs/` and `ATTACHMENTS/`. The script does not read
these folders, so it takes the last part of such a link for the name of a note.

The review had a third remark, a link that gets a folder it cannot hold, such as `[[C#/New]]`. #79
takes care of it, because it changes that part of the script.

## What Changes

- **A link into a folder whose files are no notes stays as it is**, in every command. These are the
  folders directly below `content/` that the script does not read: `templates/`, `_raw/`,
  `_outputs/`, `_indexes/`, `ATTACHMENTS/` and hidden ones. A link to a note in a folder of that name
  further down, such as `AI/templates/Invoice`, is changed as before.
- **`relink` for a retired note changes the links with its path**, as it is or as it was before the
  note was retired, and leaves those with the path of another note. A link that may mean either of
  two notes, such as the name alone, makes it refuse. It lists these links, and says what to do: undo
  the move of the file, change the links, move it again.
- `brain-refactor/SKILL.md` says both, and which link lint may list afterwards.

### The decision: a link to a file is known by its first folder

- Not by whether the file exists. `[[_raw/inbox/talk]]` names a source also after the source was
  moved. No note is meant either way.
- `graph.md` is not the measure here. It takes `[[templates/tool]]` for a link to a note `tool`, by
  the last part. Obsidian opens the template, and lint counts it as one. Changing the indexes is
  another change.
- A base may have notes in `AI/templates/`, and Obsidian writes `[[templates/Invoice]]` or
  `[[../templates/Invoice]]` for a link to one. So the script first looks for that note: from the
  folder the link is in when it starts with `./` or `../`, and else for a path with that end. Only a
  link that names no note is left alone.
- What such a link names depends on the folder it is in. So when the note with the link is moved, or
  another note gets a path with that end, the link gets the full path of the note it named.
- All of this compares text. A note may come from the web, and a link in it may look like
  `[[templates/../..]]` or hold the address of another computer. The system would look there.
- `[[templates/tool]]` with a template `tool` means the template, also next to `AI/templates/tool`:
  a path that starts at `content/` comes first, as in Obsidian.

### The decision: refuse, and do not guess

- `[[Old]]` may mean `DEV/Old` or the retired note, and the script cannot know. Before the file was
  moved it could: `graph.md` led to one of them. So the way out is to go back there, with git or by
  hand. `refactor.py move` is no way back: it leaves each link at the note it leads to now, which is
  the wrong one here. The message and `SKILL.md` say so.
- `[[AI/Old]]` says which one it means: `_graveyard/AI/Old` had that path. So does a link with the
  path of any other note, in use or retired. Neither makes `relink` refuse.
- The same goes for two retired notes. `[[DEV/Old]]` means `_graveyard/DEV/Old`, and a merge of
  `_graveyard/AI/Old` must not take it along: lint listed the link as broken until then, and would be
  silent afterwards. `[[Old]]` may mean either, and so `relink` refuses. `--old Old` is refused too,
  as since #78.
- A note in the result, next to code 0, would be read over. An empty list was.
- In a merge into the very note the links lead to, all of them are meant.

Non-goals:

- The order of the steps in `/b:curate`, which made these links. #79 changes it.
- `graph.md` and the edges it shows for links to templates.
- Lint, which takes a link into `_raw/` or `_outputs/` for one to a note with that name, and lists it
  as broken once there is no such note. `SKILL.md` says to leave the link.
- Links that an earlier run changed. `CHANGELOG.md` says how to find them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-refactoring`: which links name no note, and what `relink` does for a retired note.

## Impact

- `refactor.py` and `test_refactor.py` (brain-refactor), `tests/run_tests.py`.
- `SKILL.md` of brain-refactor. Its frontmatter stays, so the Codex stub does too.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- The spec: only new requirements, so this change can be archived before or after
  `fix-refactor-links-lead-elsewhere` (#78).
- No new dependency, placeholder or manifest class; no release.
