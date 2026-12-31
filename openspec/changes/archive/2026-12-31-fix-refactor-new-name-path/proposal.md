# Proposal

## Why

`refactor.py rename` joins the folder of the note and the new name into a path. A new name that
is a path itself takes the note somewhere else. Seen on Windows, for a note in `content/AI`:

| `--new` | Where the note goes | Exit code |
|---|---|---|
| `C: notes` | ` notes.md` in the current folder, outside `content/`; the links `[[C: notes]]` lead nowhere | 0 |
| `Sub/New`, when `Sub` exists | `content/AI/Sub/New.md` | 0 |
| `../DEV/New` | `content/DEV/New.md` | 0 |
| `Sub\New` | nowhere: a Python error, because the name is also used as the replacement in a regular expression | 1 |
| `Book: part` | nowhere: the system refuses the name | 2 |

The first result comes from `os.path.join`: `C:` is a drive, and a path with a drive replaces
the one before it.

`relink` joins no path. But it puts the new name after the folder a link already has, and does
not look which note the result leads to. Two notes may share a name: the style guide asks for the
folder in a link to one of them. Seen for `content/AI/New.md` and `content/DEV/New.md`, when
`content/AI/Old.md` is merged into the second one:

| `--new` | `[[Old]]` | `[[AI/Old]]` |
|---|---|---|
| `DEV/New` | `[[DEV/New]]` | `[[AI/DEV/New]]`, which `graph.md` takes for `AI/New` |
| `New` | `[[New]]`, which `graph.md` takes for `AI/New` | `[[AI/New]]` |

The exit code is 0, and `/b:lint` lists none of these links, because it looks at the last part of
a link only. In a merge the old note is deleted next.

## What Changes

- **`rename` refuses a new name with `/`, `\` or `:`**, before it looks for the note. Exit code
  2, `nothing was changed`, and a message that names the new name and the character.
- **`relink` takes the path of a note** below `content/`, without `.md`, and `./New` for a note
  in `content/` itself. A path that leads to no note is refused.
- **`relink` refuses a name that several notes have**, and lists them. A name that one note has,
  or none, is taken as before.
- **`relink` puts the new target in place of the whole old one**, folder included. The heading
  and the alias stay. `rename` still keeps the folder, because the note stays in it.
- `brain-refactor/SKILL.md` says so under "When the script refuses". The sentence that told the
  agent never to pass such a name goes away.

### The decision: `:` is refused on every system

Only Windows reads `:` as part of a path. On Linux and macOS `Book: part.md` is an ordinary
file, and renaming a note to it worked. It is refused there too, because

- a base moves between systems, by git or by a synced folder. One file with `:` in its name is
  enough for git on Windows to check out nothing at all (`error: invalid path`);
- the owner notices that on another machine and later, not at the rename;
- the same command then does the same everywhere, and so do its tests. `\`, which only Windows
  reads as part of a path, is treated alike.

The price is that an owner who works on Linux or macOS only cannot give a note such a name with
`/b:refactor` any more. A note that has one already is not touched, and can be renamed.

### The decision: `relink` takes `:`

`relink` makes no file. Its new name is that of a note which exists, and on Linux and macOS that
name may have a `:`. Refusing it would block a merge into this note and protect nothing.

### The decision: how `relink` reads the new name

Refusing every name with a folder is simpler, but then a merge into one of two notes with the
same name cannot be done right: the name alone leads to one of them, whichever was meant.

- A path is compared, letter for letter, with the paths of the notes. The system is not asked
  whether the file exists: Windows and macOS would take `dev/new` for `DEV/New`, and any system
  `AI/../DEV/New`, which are no targets of a link.
- `graph.md` takes `[[New]]` for `content/New.md` when there is one, also when `AI/New.md`
  exists. `relink` refuses the bare name all the same, since the caller may not know of the first
  note. `./New` says it is meant. `/New` would too, but Git Bash on Windows turns an argument like
  that into a path of its own. The link is `[[New]]`.
- Notes in `_graveyard/` do not count. The indexes and lint leave them out, so an archived
  `New` does not make `New` ambiguous, and no link is pointed there.
- A name no note has is taken, as before: `/b:lint` lists such a link.
- With `New` in `DEV/` only, `[[AI/Old]]` became `[[AI/New]]`, the path of no note. The graph
  finds the note by its name, until somebody makes `AI/New.md`. So the folder goes there too.

Non-goals:

- `? * " < > |` in a new name. Windows refuses them with nothing changed, and on Linux and macOS
  the note stays in its folder. Whether a name has to be allowed on every system is a question
  of its own, also for the skills that create notes.
- `#`, `|`, `^`, `[` and `]` in a new name. They are part of a link, not of a path: a link to
  `C# notes` is read as a heading in `C`. That happened before this change too.
- `--old` in `relink`. It is a name, and links to every note with that name are changed.
- Notes that were moved by an earlier rename. `CHANGELOG.md` says where they are.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-refactoring`: which new names are refused, and which note `relink` points links to.

## Impact

- `refactor.py` and `test_refactor.py` (brain-refactor), `tests/run_tests.py`.
- `SKILL.md` of brain-refactor. Its frontmatter stays, so the Codex stub does too.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- For every other new name `rename` prints and changes what it did before. `relink` does too, but
  for links that name the folder of the old note.
- No new dependency, placeholder or manifest class; no release.
