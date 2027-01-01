# Proposal

## Why

Two instructions move a file and leave its links for later, or to themselves. With two notes of one
name in two folders, links then lead to the other note, and no command reports it. Seen in empty
bases on Windows, with `graph.md` rebuilt after each step:

| Instruction | Base | Result |
|---|---|---|
| `/b:curate`, archive: move `AI/Old` to `_graveyard/`, then repair the links | `AI/Old`, `DEV/Old` | `[[AI/Old]]` and `[[Old]]` lead to `DEV/Old`. `relink --old _graveyard/Old` changes nothing and ends with code 0 |
| the same, to `_graveyard/AI/` | `AI/Old`, `_graveyard/Old` | `[[AI/Old]]` and `[[Old]]` lead nowhere. `relink --old Old` is refused, and with `_graveyard/AI/Old` it changes nothing and ends with code 0 |
| `/b:refactor`, move: `git mv` of `AI/New` to `ZED/` | `AI/New`, `DEV/New` | `[[New]]` and `[[AI/New]]` lead to `DEV/New` |
| the same, `ZED/New` to `AI/` | `DEV/New`, `ZED/New` | `[[New]]` led to `DEV/New` and now leads to `AI/New`, also in notes that never linked to the moved one |
| `/b:curate`, restore: move the file back to `AI/` | `_graveyard/Old`, `DEV/Old` | the same with `[[Old]]` |

`SKILL.md` of brain-refactor said that moving the file alone breaks no link, because links go by
file name. That holds only while no other note has the name.

## What Changes

- **`refactor.py move --old <note> --to <folder>`** moves a note and leaves every link at its note,
  all of it or nothing, as `rename` does. `SKILL.md` no longer tells anyone to use `git mv`.
- **`/b:curate` changes the links first.** Then no link may lead to the note, and only then the file
  goes to `_graveyard/`. A note is brought back with `move`.
- **`refactor.py links --old <note>`** lists the links that lead to a note, and changes nothing.
- **A link with a folder gets the folder the note is in**, after `move` and after `rename`.
- **A link is never given a folder it cannot hold.** `[[C#/New]]` is read as a heading in `C`. When
  the name alone leads to the note, it is used. When it does not, the command refuses.
- `brain-curate/SKILL.md` follows the pattern for skills (`CONTRIBUTING.md`), because this change
  has a reason of its own: a description in quotes, `## Calibration`, `## Closing message`.

### The decision: a command, not an instruction

"First the links, then the file" works for a note that is retired, because its links go to another
note or become text. It does not work for a note that moves:

- `relink --old AI/New --new ZED/New` is refused before the move, because there is no `ZED/New`
  yet, and after it, because there is no `AI/New` any more. Only editing by hand would be left,
  which the skill forbids.
- The links that go wrong may be those to the *other* note. Nobody who follows an instruction about
  the moved note looks for them.
- Three steps would do it: `rename` to a free name, `git mv`, `rename` back. Each link is then
  written twice, a stop half-way leaves the note under the wrong name, and somebody has to
  remember it.

`rename` has all of it already: it knows where each link leads before and after (`leads`), writes
all or nothing, and undoes what it did. `move` is the same function with another path.

### The decision: what `move` takes

- `--old` as in `rename`: a name, or the path when several notes have it.
- `--to` is a folder, letter for letter, or `.` for `content/` itself. Windows takes `dev` for
  `DEV`, and the links would get `dev/`, which leads to no note.
- A folder that does not exist is refused, with the list of folders. A typing error would otherwise
  make a new one. The skill makes it first when the owner wants one.
- A folder the indexes leave out, `_graveyard/` too, is refused. No link may lead there, so the
  links would need another note, and `move` does not know which. That is the work of `/b:curate`.
- A note can be moved *out of* `_graveyard/`. Links that led to another note of that name stay with
  it.
- The name stays. To change it too, run `rename` as well. One command for both would need the
  checks of both for a case that two commands cover.

### The decision: how links are written

- As `rename` does: the folder when another note has the name, also when the name alone would do
  today.
- A link that had a folder keeps one, the new one. `[[AI/New]]` would still be found by its name in
  `graph.md`, but it names a folder the note is not in, and a second `New` would take it over.
- `rename` now does the same. `[[Gone/Old]]`, which leads to `DEV/Old`, became `[[Gone/New]]` and
  becomes `[[DEV/New]]`. Bases have such links from moves with `git mv`.
- A folder with `#`, `|` or `]` breaks the link, so it is refused when the link needs it. `^` and
  `[` are refused in a *new* name only: `graph.md` and lint read them, and a base may have such a
  note or folder. One link to it must not stop every rename and move.

### The decision: links to a retired note without a replacement

The old text said "repair or stub" and not what a stub is. Now the text of the link takes its
place. A link left as it is would be broken, or lead to the other note of that name.

### The decision: a list from the script, not from `graph.md`

Somebody has to know which links to turn into text, and that none was overlooked. `graph.md` cannot
say it, because `build_indexes.py` reads links in the body of a note only:

- With `related: "[[AI/Old]]"` in a frontmatter it has no line `AI/Old <- …`. The file would move,
  and the link would mean `DEV/Old`. `/b:lint` reports nothing.
- A note that is not UTF-8 is in the indexes with its file name alone.

`relink` has neither problem: it reads whole files and refuses when it cannot read one. `links`
reads the same way, so it finds what `relink` would change. It leaves out the links of the note
itself, which go with it. Searching by hand for the name was the smaller change, but `[[Old]]` may
mean another `Old`, and the script knows which.

Non-goals:

- `[[old]]` for a note `Old`. Lint and Obsidian take it, `graph.md` does not.
- Links that an earlier move or retirement left in the wrong place. `CHANGELOG.md` says how to find
  them.
- A command that turns links into text. The agent does it, and `links` shows what is left.
- Links in a frontmatter in `graph.md`. That would change the indexes of every base.
- Markdown links with a path, `[text](../AI/New.md)`. The indexes do not read them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-refactoring`: moving a note, the folder in a link, the list of links to a note, and the
  order in which a note is retired.

## Impact

- `refactor.py` and `test_refactor.py` (brain-refactor), `tests/run_tests.py`.
- `SKILL.md` of brain-refactor and brain-curate, and the Codex stub of brain-curate, whose
  description changes.
- `content/_graveyard/.gitkeep` says how to bring a note back. It is seeded, so an existing base
  keeps its text.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- `rename` does what it did, apart from links with a folder the note is not in and folders with a
  sign a link cannot hold.
- No new dependency, placeholder or manifest class; no release.
