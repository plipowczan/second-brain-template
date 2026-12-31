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

`relink` joins no path. But it puts the new name after the folder a link already has:
`relink --old Old --new DEV/New` makes `[[AI/DEV/New]]` from `[[AI/Old]]`. That link leads
nowhere, and `/b:lint` does not list it, because it looks at the last part of a link only. In a
merge the old note is deleted next.

## What Changes

- **`rename` refuses a new name with `/`, `\` or `:`**, before it looks for the note. Exit code
  2, `nothing was changed`, and a message that names the new name and the character.
- **`relink` refuses a new name with `/` or `\`**, in the same way.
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

A name with a folder is refused also where it would do no harm, in a base in which no link to
the old note has a folder. The name without the folder does the same there.

Non-goals:

- `? * " < > |` in a new name. Windows refuses them with nothing changed, and on Linux and macOS
  the note stays in its folder. Whether a name has to be allowed on every system is a question
  of its own, also for the skills that create notes.
- `#`, `|`, `^`, `[` and `]` in a new name. They are part of a link, not of a path: a link to
  `C# notes` is read as a heading in `C`. That happened before this change too.
- Whether the note that `relink` points to exists.
- Notes that were moved by an earlier rename. `CHANGELOG.md` says where they are.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-refactoring`: which new names are refused.

## Impact

- `refactor.py` and `test_refactor.py` (brain-refactor), `tests/run_tests.py`.
- `SKILL.md` of brain-refactor. Its frontmatter stays, so the Codex stub does too.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- For every other new name the script prints and changes what it did before.
- No new dependency, placeholder or manifest class; no release.
