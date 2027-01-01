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
  `_outputs/`, `_indexes/`, `ATTACHMENTS/` and hidden ones.
- **`relink` for a retired note changes the links that may mean it**, or refuses:
  - When no note in use has the name, every link with it is broken, and all are changed. The name
    alone is enough then, also with several retired notes of that name.
  - When one has the name, the links lead to that one by now. `relink` refuses, lists them, and says
    what to do: undo the move of the file, change the links, move it again.
- `brain-refactor/SKILL.md` says both, and which link lint may list afterwards.

### The decision: a link to a file is known by its first folder

- Not by whether the file exists. `[[_raw/inbox/talk]]` names a source also after the source was
  moved. No note is meant either way.
- `graph.md` is not the measure here. It takes `[[templates/tool]]` for a link to a note `tool`, by
  the last part. Obsidian opens the template, and lint counts it as one. Changing the indexes is
  another change.
- `[[../templates/tool]]` counts too, as Obsidian writes it with relative paths.

### The decision: refuse, and do not guess

- `[[Old]]` may mean `DEV/Old` or the retired note, and the script cannot know. Before the file was
  moved it could: `graph.md` led to one of them. So the way out is to go back there, with git or by
  hand. `refactor.py move` is no way back: it leaves each link at the note it leads to now, which is
  the wrong one here. The message and `SKILL.md` say so.
- `[[AI/Old]]` more likely means the retired note. To change that one and leave `[[Old]]` would be
  half of the work, with code 0.
- A note in the result, next to code 0, would be read over. An empty list was.
- A link with the path of a note says which one it means, and never makes `relink` refuse. So does
  a merge into the very note the links lead to: then all of them are meant.
- When only retired notes have the name, a link cannot lead to the wrong one. Asking which of them
  is meant would be a question without a difference.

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
- This change modifies requirements that `fix-refactor-links-lead-elsewhere` (#78) adds, so that one
  is archived first.
- No new dependency, placeholder or manifest class; no release.
