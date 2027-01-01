---
name: brain-refactor
description: 'Use when the user says "rename note", "move note", "merge notes", "split note", or "refactor [[Note]]". Renames, moves, merges, or splits notes while repairing every wikilink, rebuilds the indexes and writes one row to the operation log. Do NOT use for finding notes to retire or merge (use `/b:curate`).'
---

# REFACTOR

## When to use

Restructuring notes without breaking wikilinks: rename, move, merge, or split.

Run all commands from the repo root (the scripts resolve `content/` relative to
the current directory). After any operation, rebuild indexes:
`python .claude/skills/brain-reindex/scripts/build_indexes.py`.

## Rename or move

```bash
python .claude/skills/brain-refactor/scripts/refactor.py rename --old "Old Title" --new "New Title"
```
Renames the file, rewrites every link that leads to it (preserving `|alias`
and `#heading`), and updates the note's own `title:`. When several notes are named `Old Title`,
give the one you mean with its folder below `content/`: `--old "FOLDER/Old Title"`, or
`--old "./Old Title"` when it is in `content/` itself. A link to a template, a source or a saved
answer, such as `[[templates/Old Title]]`, stays as it is: it names that file, not the note. One
to a note in a folder such as `AI/templates/` is changed. Letter case does not count, as in
`/b:lint`: `[[old title]]` is changed too, unless a note has the name just as the link writes it.

A link with `./` or `../`, such as `[[../AI/Old Title]]`, leads to the note with that path, read from
the folder of the note the link is in. When no note has the path, its name counts, as for any link.

Another note, in another folder, may have the new name already. The rename goes on, and links that
would lead to the wrong one of the two get the folder. The result then lists the other note under
`same_name`: tell the user, who may want another name.

```bash
python .claude/skills/brain-refactor/scripts/refactor.py move --old "Title" --to "FOLDER"
```
Moves the file into another folder below `content/`, such as `DEV` or `DEV/Sub`, or `.` for
`content/` itself, and keeps every link at its note. `--old` and `same_name` are as above. The
folder has to exist: make a new one first, when the user wants one. To change the title too, run
both commands, in either order.

The links of the moved note itself that start with `./` or `../`, such as `[[../_raw/talk]]`, get the
path below `content/`, `[[_raw/talk]]`, when they lead to a note, a source or a picture.

Never move a note with `git mv` or by hand. When another note has the same name, `[[Title]]` can
lead to that one afterwards, or a link to that one can lead to the moved note, also in notes that
have nothing to do with it. `/b:lint` does not report either.

`move` does not retire a note: use `/b:curate`. It does bring one back, with
`--old "_graveyard/Title"`. Its links with `./` or `../` were written before it was retired, so they
stay when they name a note, a source or a picture from the new folder.

`refactor.py links --old "Title"` lists the links that lead to a note, and changes nothing. Use it
instead of `graph.md` to be sure that there is none: `graph.md` does not show links in a
frontmatter.

## When the script refuses

`rename`, `move` and `relink` do all of it or nothing. They end with code 2 and
`nothing was changed` when

- **a note cannot be read**, most often because it is not UTF-8. Each one is on a line
  `NOT READ content/AI/Old.md: not UTF-8 (line 8)`. It may link to the old title, and
  after the change nobody would see that link break. Pass every line on to the user: the
  file has to be saved as UTF-8. Convert it yourself only when the user names the
  encoding; a wrong guess garbles letters without an error.
- **a link cannot hold the new name**: `rename` and `relink` take no `#`, `^`, `|`, `[` or `]`, no
  blank at an end and no empty name. `[[C# notes]]` is read as a heading in the note `C`. Ask for
  another name, such as `C sharp notes`. When `relink` refuses the name of a note that exists,
  rename that note first.
- **the new name of `rename` is a path**: it takes no `/`, `\` or `:`, on every system. Each
  of them is part of a path on some system, and the note would leave its folder. Ask for
  another name, such as `Book - part` for `Book: part`. To put the note in another folder,
  use `move`.
- **no folder for notes has the path** given to `move`. The message lists the folders. Pass the
  one the user means as it is written there, capital letters included.
- **a link would need a folder it cannot hold**: `no link can lead to "C#/New"`. Another note has
  the name, so the folder has to be in the link, and `[[C#/New]]` is read as a heading in the note
  `C`. Ask for another name for the folder or for one of the two notes.
- **the script cannot tell which note is meant**, in `--old` or in `--new` of `relink`: several
  notes have the name, or no note has the path. The message lists the notes with that name.
  Pass the one the user means, as it is written there, and ask when you do not know: a link to
  the wrong one looks right, and `/b:lint` does not report it.
- **the old note of `relink` is retired, and a link may mean another note with its name**:
  `nothing tells whether these links mean "_graveyard/AI/Old" or DEV/Old: [[Old]]`. The file was
  moved before its links were changed. This is the one case for git or for a move by hand: put the
  file back where it was. `move` would keep these links at `DEV/Old`. Then run `relink` with
  `--old "AI/Old"`, and retire the note again with `/b:curate`. If the user says that these links
  mean the other note, leave the file where it is, write the path of that note into them by hand,
  such as `[[DEV/Old]]`, and run the same command again.
- **the system refuses a write**: a new name with a character it does not allow (on
  Windows `? * " < >`), or a note that is read-only or open in another program. The
  line names the file. Ask for another name, or have the file released.
- **`another program saved it while this ran`**: an editor saved the note after the script
  had read it. What it saved is kept.

Then run the same command again. Do not repair links by hand instead, except for a retired note
as above, when the user says which note a link means.

With a line `NOT PUT BACK`, `nothing was changed` is missing: that file could not be restored, or
somebody saved it again first. Show every such line to the user, who compares the file with git or
a backup.

## Merge B into A

1. Append B's body into A (de-duplicate overlapping content).
2. Re-point links: `python .claude/skills/brain-refactor/scripts/refactor.py relink --old "B" --new "A"`.
   When another note has A's name too, and that may be B, give A with its folder below
   `content/`: `--new "FOLDER/A"`, or `--new "./A"` when A is in `content/` itself. The same
   goes for B: `--old "FOLDER/B"`. Then only the links that lead to B are changed, and those to
   the other note with its name stay. A link without a folder leads to the note `graph.md`
   shows for it, the first of the two.
   When it refuses, stop here and keep B: go on with this step once the cause is gone.
3. Delete B's file.
4. Reindex.

## Split A into A + C

1. Create the new note C (correct frontmatter) and move the relevant section into it.
2. Add `[[C]]` from A and `[[A]]` from C so the two stay connected.
3. Reindex.

## After every operation

Rebuild indexes and run `/b:lint` to confirm no broken links were introduced.

Then **log the operation** in the operation log, one row (the operation is `rename`,
`move`, `merge` or `split`; `relinked` counts the notes whose links were repaired):

```bash
python .claude/skills/brain-reindex/scripts/oplog.py append --op refactor --count <operation>=1 --count relinked=N --note <the note as it is now> --note <its old path, or the note merged into it, or the new note split off>
```

Note paths are relative to `content/`, without `.md`. Earlier rows keep the old path:
the log is history and is never rewritten. Write no row when another skill runs this
one (`/b:curate` merging or archiving a note): that skill writes the row. When
`oplog.py` is missing, skip the row and say so.

## Calibration

Refactor goes wrong when a refusal is worked around (links edited by hand, B deleted
although `relink` changed nothing), when a note is moved with `git mv`, and when a merge drops a
sentence only B had. Right:
the script changed every link or none, B's file goes last, and `/b:lint` lists no broken
link that was not there before.

## Closing message

```
<Renamed | Moved | Merged | Split>: [[<old>]] → [[<new>]]
Links repaired: <n> notes
Indexes: rebuilt · Lint: <no new broken links | the broken links>
```

After a refusal: `Nothing changed: <the lines NOT READ, or the file and the reason>`, and
what the user has to do.
