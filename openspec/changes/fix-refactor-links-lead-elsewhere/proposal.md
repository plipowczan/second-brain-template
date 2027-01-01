# Proposal

## Why

Four times `refactor.py` ends with code 0 and leaves links that lead to the wrong note or to none.
Seen in empty bases on Windows, with `graph.md` rebuilt after each run:

| Command | Base | Result |
|---|---|---|
| `rename --old Old --new "C# notes"` | `[[Old]]` | `[[C# notes]]`, the heading ` notes` of a note `C`. The same with `]`; with `\|` on Linux and macOS, which allow it in a file name |
| `rename --old Old --new New` | `DEV/Old`, `AI/New` | `[[Old]]` becomes `[[New]]`, which leads to `AI/New` |
| the same | `AI/Old`, `DEV/New` | `[[New]]` led to `DEV/New` and now leads to `AI/New`. The note with that link is not even listed as changed |
| `relink --old Old --new New` | `AI/Old`, `DEV/Old` | `[[DEV/Old]]` becomes `[[New]]` too, though only `AI/Old` is merged |
| `relink --old AI/Old --new New` | the same | nothing changes. A merge deletes `AI/Old` next |
| either | `[[Old\|alias]]`, a link in a table | is not changed |

`/b:lint` lists only the first and the last. It looks at the last part of a link, so a link to the
other of two notes with one name looks right to it.

The cause of all but the first is the same: the script compares the last part of a link with a name,
and does not ask which note the link leads to.

## What Changes

- **The script reads links as `graph.md` does.** A link leads to the note with its path, else to
  the first note, by path, that has its last part as the name. `\|` is read as `|`, and blanks
  around the target do not count.
- **`rename` leaves every link at its note.** A link to the renamed note gets the folder when
  another note has the new name. A link to that other note gets its folder when it would lead
  to the renamed one from now on. The result names the other notes in a new key `same_name`,
  which is there only when there is one.
- **`relink` changes the links that lead to the note `--old`**, and no others.
- **`--old` takes a path** in both commands, in the form `relink --new` has: `AI/Old`, or `./Old`
  for a note in `content/` itself. A name that several notes have is refused with the list, and
  so is a path that leads to no note.
- **Both refuse a new name with `#`, `^`, `|`, `[` or `]`**, an empty one, and one with a blank at
  an end.
- `brain-refactor/SKILL.md` says so under "Rename or move", "When the script refuses" and "Merge
  B into A".

### The decision: a name that is taken gets the folder, and is not refused

Refusing would be less code. But two notes with one name in two folders are allowed, and the style
guide says what to do then: add the folder to the link. A refusal would leave the owner to rename
the file and repair the links by hand, which is what this script is for. #76 decided the same for
a merge into one of two notes.

- Links to the other note are changed only when they would lead elsewhere. `[[New]]` that leads to
  `AI/New` before and after stays as it is.
- A link to the renamed note gets the folder also when the name alone would do today. Which of the
  two is first depends on the names of the folders, and other programs choose in their own way.
- A link that only a retired note answers, `[[Old]]` with `_graveyard/Old`, stays when another note
  is renamed to `Old`. No link is pointed at a retired note.
- The owner may not know that the name is taken. So the result says it, and the skill passes it on.

### The decision: how `--old` is read

- Letter for letter, as `--new` in `relink`, for the same reasons.
- Notes in `_graveyard/` count, other than for `--new`. `/b:curate` moves a note there and then
  repairs its links. With a second note `Old` in the base, `Old` alone would by then mean that one,
  and its links would be changed without an error. `rename` counted them before too.
- A name that no note has is taken by `relink`, as before: it repairs the links that an earlier
  rename or a deleted note left behind.
- `[[Old]]` leads to the first of two notes. It changes when that one is merged or renamed, and
  stays when it is the other. Whoever wrote the link may have meant the other one, but no script
  can know; the graph, and the answers built on it, had it at the first one.

### The decision: which signs are refused, and in `relink` too

| Sign | A link with it, read by `graph.md` and lint | |
|---|---|---|
| `#` | a heading | refused |
| `\|` | an alias | refused |
| `]` | no link, or one that ends early | refused |
| `^`, `[` | the right note | refused, because Obsidian lists `^` (it marks a block) and `[[` among the signs that may not work in a link. One rule for both brackets is easier to remember |

`relink` took `:`, because `[[Book: part]]` leads to that note. With these signs it is the other
way round: the note `C# notes` may exist, but no link leads to it. So `relink` refuses them, also
in a path, and says to rename that note first. `rename` takes such a name in `--old`.

A blank at an end is dropped when a link is read, so `[[ New]]` leads to `New`. An empty name made
the file `.md` and the links `[[]]`.

Non-goals:

- `%%`, which Obsidian lists too. Everything in the template reads it right.
- Links whose letters differ in case only, `[[old]]`. Lint and Obsidian take them for `Old`,
  `graph.md` does not, and the script leaves them, as before.
- `[[_graveyard/Old]]`, when there is a retired note `Old` and one in use. `graph.md` does not know
  the first one and takes the second. The script leaves the link: it names the retired note.
- Links that an earlier run left in the wrong place. `CHANGELOG.md` says how to find them.
- Moving a note with `git mv`. No script runs then.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `note-refactoring`: which links are changed, how the old note is named, and which new names are
  refused.

## Impact

- `refactor.py` and `test_refactor.py` (brain-refactor), `tests/run_tests.py`.
- `SKILL.md` of brain-refactor. Its frontmatter stays, so the Codex stub does too.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- In a base where no two notes share a name, both commands change the same links as before, and
  those in tables.
- No new dependency, placeholder or manifest class; no release.
