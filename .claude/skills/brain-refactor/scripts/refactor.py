#!/usr/bin/env python3
"""Note surgery with link integrity.

Primitives:
  rename  — rename a note file, rewrite every wikilink that leads to it (keeping
            |alias and #heading), and update the note's own `title:`.
  move    — put a note into another folder that exists, and keep every link at its note.
  relink  — point every wikilink that leads to one note to another one, WITHOUT renaming
            a file (used by the refactor skill to merge notes).
  links   — list the wikilinks that lead to one note, and the notes they are in. Changes nothing.

Merge and split are orchestrated by the refactor skill on top of these.

The first three do all of it or nothing. Every note is read before the first one is written, and
a note that cannot be read, such as one that is not UTF-8, ends the run with its name: it may hold
links to the old title, and nobody would see them break. When the system refuses a write, or an
editor saved a note in the meantime, what was written before it is put back. Only the links and
the title change: line ends stay. `links` reads the same notes and ends in the same way when it
cannot read one: graph.md shows neither that nor a link in a frontmatter.

Two notes may share a name, in two folders. A link leads to the note graph.md shows for it: the
one with the path in the link, else the first one with its last part as the name. With `./` or `../`
in front the path starts at the folder of the note with the link. Where graph.md shows none, letter
case does not count, as in lint. After a rename or a move every link leads to the note it led to
before; where it would lead to another one, it gets the folder. The result then names the notes that
share the name, as `same_name`. When a link needs a folder it cannot hold, such as `C#`, nothing is
changed.

A link with the path of a template, a source or another file that is no note stays as it is, also
when a note has the same name. When a note is moved, its own links with `./` or `../` to a file or a
note get the path below content/: from the new folder they would name another one. A note that
comes back from `_graveyard/` has links that were written in another folder. One that names a note
or a file from the new folder stays.

When --old of `relink` is a note in `_graveyard/`, a link with its path is meant, with that folder
in front or without, and one with its name when no other note has it. When another one has, nothing
tells which of the two such a link means, and `relink` refuses.

--old, and --new of `relink`, is the name of a note or, when several have it, its path below
content/ without `.md`, such as `AI/New`, or `./New` for a note in content/ itself. A path that
leads to no note is refused, and so is a name that several notes have. --new of `rename` is a
name only: one with `/`, `\\` or `:` is refused on every system. Neither takes a new name that a
link cannot hold: one with `#`, `^`, `|`, `[` or `]`, or with a blank at an end.

--to is the path of a folder below content/, such as `DEV` or `DEV/Sub`, or `.` for content/ itself.
One that does not exist is refused, and so is one the indexes leave out, such as `_graveyard`.

Usage:
  python refactor.py rename --old "Old Title" --new "New Title"
  python refactor.py move --old "Title" --to "FOLDER"
  python refactor.py relink --old "Old Title" --new "Target Title"
  python refactor.py relink --old "FOLDER/Old Title" --new "FOLDER/Target Title"
  python refactor.py links --old "Title"
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys

CONTENT = "content"
EXCLUDE = {"_raw", "_indexes", "_outputs", "templates", ".obsidian", "ATTACHMENTS"}
# As in build_indexes.py, at any depth: graph.md and lint leave out the notes in these.
UNLISTED = {"_raw", "_indexes", "_outputs", "_graveyard", "templates", ".obsidian"}
WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")
RELATIVE = re.compile(r"^(\.\.?/)+")
TARGET_END = re.compile(r"\\?\||#")  # an alias, in a table after `\|`, or a heading
RETIRED = "_graveyard/"
PATH_SIGNS, LINK_SIGNS = "/\\:", "#^|[]"
LINK_ENDS = "#|]"  # the ones that break a link; the others are refused in a new name only


class RefactorError(Exception):
    pass


def below(path, root):
    return os.path.relpath(path, root).replace(os.sep, "/")


def left_out(top):
    """Whether the files in a folder directly below content/ are no notes."""
    return top in EXCLUDE or top.startswith(".")


def iter_folders(root=CONTENT):
    """(a folder that may hold notes, the names of its files)"""
    for dp, dn, fns in os.walk(root):
        top = below(dp, root).split("/")[0]
        if top != "." and left_out(top):
            dn[:] = []
            continue
        yield dp, fns


def iter_notes(root=CONTENT):
    for dp, fns in iter_folders(root):
        for fn in fns:
            if fn.endswith(".md"):
                yield os.path.join(dp, fn)


def note_files(root=CONTENT):
    """{path below root, with / and without .md: the file}"""
    return {below(p, root)[:-3]: p for p in iter_notes(root)}


def other_files(root=CONTENT):
    """The paths below root, in lower case, of the files that are no notes, such as a source or a
    picture. One that ends with `.md` also without it: a link may name it in both ways."""
    notes = set(iter_notes(root))
    files = (os.path.join(dp, fn) for dp, _, fns in os.walk(root) for fn in fns)
    found = {below(p, root).lower() for p in files if p not in notes}
    return found | {p[:-3] for p in found if p.endswith(".md")}


def from_folder(at, target):
    """The path of a target with `./` or `../` in the note `at`. Only text: see `names`."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(at), target))


def names(notes, others):
    """A function that gives what a link with this target, in the note `at`, names: the target, for
    `leads`. One with `./` or `../` starts at the folder of `at`, and gives the path below content/.
    One into a folder such as `templates/` names a file there, which is no note (None), or a note
    in a folder of that name further down, such as `AI/templates/` (its path). graph.md shows such
    a link as it is written. As in Obsidian, one without `./` or `../` starts at content/, or else
    anywhere, first at the folder of `at`. Letter case does not count, as in `leads`. Compared as
    text: a link may hold `..` or the address of another computer, and the system would look
    there."""
    lower = {p.lower(): p for p in sorted(notes, reverse=True)}

    def named(target, at):
        path = from_folder(at, target) if RELATIVE.match(target) else target
        if name_of(path) != name_of(target):  # a folder, such as `../`
            path = target
        if path in notes:
            return path
        top, *rest = RELATIVE.sub("", target).split("/")
        if not rest or not left_out(top):
            return target if letters_count(target) else path
        if RELATIVE.match(target):
            return lower.get(path.lower())
        near, low = from_folder(at, target), target.lower()
        if low in others:
            return None
        return min((p for p in notes if p.lower().endswith(f"/{low}")),
                   key=lambda p: (p.lower() != near.lower(), p.lower(), p != near), default=None)
    return named


def name_of(path):
    return path.split("/")[-1]


def listed(path):
    return UNLISTED.isdisjoint(path.split("/")[:-1])


def letters_count(target):
    """Whether to read a target only as it is written. `_RAW/talk` most likely names a source, and
    `graph.md` shows it for a note `talk`, so it must not lead to a note `Talk` too."""
    top, *rest = RELATIVE.sub("", target).split("/")
    return bool(rest) and top.lower() in {folder.lower() for folder in EXCLUDE}


def as_given(path):
    """How --old and --new name the note at a path: `New` alone would be a name."""
    return path if "/" in path else f"./{path}"


def pick(given, paths, or_else=""):
    """The one of `paths` that --old or --new means, or None when it is a name no note has.
    Raises when it may mean another one: the links would look right, and lint takes them."""
    same = [p for p in paths if name_of(p) == given]
    if len(same) == 1:
        return same[0]
    if same:
        why = f'{len(same)} notes have the name "{given}"'
    elif not re.search(r"[/\\]", given):
        return None
    else:
        for p in paths:  # as text: a system may take `dev/new` or `..` for the folder
            if as_given(p) == given:
                return p
        why = f'no note has the path "{given}"'
        same = [p for p in paths if name_of(p) == re.split(r"[/\\]", given)[-1]]
    way = (f"the one you mean: {' or '.join(sorted(map(as_given, same)))}" if same else
           f"the path of a note below content/, with / and without .md{or_else}")
    raise RefactorError(f"nothing was changed: {why}. Give {way}")


def leads(paths):
    """A function that gives the note a link target leads to, or None. It is the one graph.md
    shows (`resolve` in build_indexes.py), or else the one lint takes it for, without regard to
    letter case. The notes graph.md does not list come last, but a link with the path of such a
    note leads to it: graph.md takes another one for it."""
    def low(p):
        return name_of(p).lower()

    every = sorted(paths, key=lambda p: (not listed(p), p.lower()))
    in_graph = [p for p in every if listed(p)]
    exact = set(paths)
    ways = [(key, {key(p): p for p in reversed(some)}) for key, some in (
        (name_of, in_graph), (str.lower, every), (low, in_graph), (name_of, every), (low, every))]

    def lead(target):
        if target in exact:
            return target
        some = ways if not letters_count(target) else [w for w in ways if w[0] is name_of]
        return next((first[key(target)] for key, first in some if key(target) in first), None)
    return lead


def rewrite_text(text, change):
    """The text with change(target) for the target of each link, unless that is None. The blanks
    around it, the heading and the alias stay."""
    def repl(m):
        inside = m.group(1)
        end = TARGET_END.search(inside)
        cut = end.start() if end else len(inside)
        target = inside[:cut].strip()
        new = change(target) if target else None
        if new is None:
            return m.group(0)
        return f"[[{inside[:cut].replace(target, new, 1)}{inside[cut:]}]]"
    return WIKILINK.sub(repl, text)


def shown(path):
    return path.replace("\\", "/")


def plan(files, change, old, src=None, new=None):
    """Every note that has to change, as (path, its bytes now, its bytes then). `change` gets the
    target of a link and the path of the note it is in, as in `names`. `src` is the
    path below content/ of the note that gets the title `new`. Writes nothing; raises when a
    note cannot be read."""
    changes, not_read = [], []
    for path, p in files.items():
        try:
            with open(p, "rb") as f:
                data = f.read()
            txt = data.decode("utf-8")
        except UnicodeDecodeError as e:
            line = len((data[:e.start] + b"x").splitlines())
            not_read.append(f"{shown(p)}: not UTF-8 (line {line})")
            continue
        except OSError as e:
            not_read.append(f"{shown(p)}: {e.strerror}")
            continue
        new_txt = rewrite_text(txt, lambda target: change(target, path))
        if path == src:
            new_txt = re.sub(
                r'(?<![^\r\n])(title:\s*")' + re.escape(name_of(src)) + r'(")',
                lambda m: m[1] + new + m[2], new_txt)
        if new_txt != txt:
            changes.append((p, data, new_txt.encode("utf-8")))
    if not_read:
        raise RefactorError("\n".join(
            [f"nothing was changed. A note that cannot be read may link to {old!r}:"]
            + [f"NOT READ {n}" for n in sorted(not_read)]
            + ["Save a file that is not UTF-8 as UTF-8, then run this again."]))
    return changes


def put(f, data):
    f.seek(0)
    f.write(data)
    f.truncate()


def move_file(a, b):
    if os.path.exists(b):  # only Windows refuses this on its own
        raise OSError(0, f"{shown(b)} exists")
    os.rename(a, b)


def apply(changes, src=None, dst=None):
    """Rename src to dst, when given, and write the changes. When a step fails, undo the ones
    before it and raise. The rename is first: a name the system refuses then touches no note.

    An editor may save a note after `plan` read it, or before the undo gets to it. So a note is
    written only while it still holds the bytes this script knows of."""
    written, renamed, note = [], False, None

    def place(p):  # where the note is now
        return dst if renamed and p == src else p

    def check(f, known):
        if f.read() != known:
            raise OSError(0, "another program saved it while this ran")

    try:
        if src:
            move_file(src, dst)
            renamed = True
        for note, before, after in changes:
            with open(place(note), "r+b") as f:  # unlike "wb", never makes a file
                check(f, before)
                written.append((note, before, after))
                put(f, after)
    except BaseException as e:  # an interrupt too must not leave half of it
        stuck = []
        for p, before, after in written:
            try:
                with open(place(p), "r+b") as f:
                    if p != note:  # the write of `note` may have ended anywhere
                        check(f, after)
                    put(f, before)
            except OSError as why:
                stuck.append((p, why.strerror))
        if renamed:
            try:
                move_file(dst, src)
                renamed = False
            except OSError as why:
                stuck.append((src, f"its name was {shown(src)}: {why.strerror}"))
        if not stuck and not isinstance(e, OSError):
            raise
        at = dst if note is None else place(note)
        text = f"cannot write {shown(at)}: {getattr(e, 'strerror', None) or type(e).__name__}"
        if stuck:
            text = "\n".join([text] + [f"NOT PUT BACK {shown(place(p))}: {why}" for p, why in stuck]
                             + ["Compare each file named here with git or a backup."])
        else:
            text = f"nothing was changed: {text}"
        raise RefactorError(text) from e


def holds(link):
    """Whether a link with this target is read as it is written."""
    return link == link.strip() and not any(s in link for s in LINK_ENDS)


def check_new(new, signs, advice):
    """Raise when `new` holds one of these signs, or what no link can hold: a blank at an end."""
    found = [s for s in signs if s in new]
    if found:
        raise RefactorError(f'nothing was changed: the new name "{new}" holds {" ".join(found)}. '
                            f"{advice} {' '.join(signs)}")
    if not new or new != new.strip():
        raise RefactorError(f'nothing was changed: the new name "{new}" is empty or has a blank '
                            "at an end, and a link is read without it")


def relink(old, new, root=CONTENT):
    check_new(new, LINK_SIGNS, "No link leads to such a note. First rename it, without")
    files = note_files(root)
    into = pick(new, [p for p in files if listed(p)])
    link = new if into is None or name_of(into) == new else into  # the name when it is enough
    # A note not listed counts here: it may have been retired a moment ago, before its links
    # were changed, and they are the ones that are meant.
    src = pick(old, files, ", or the name alone of a note that is gone")
    named, lead, unclear = names(files, other_files(root)), leads(files), set()
    # The notes a link with its name may mean too: lint does not count letter case.
    others = [p for p in files if src and p != src and (
        name_of(p) == name_of(src) or listed(p) and name_of(p).lower() == name_of(src).lower())]

    def change(written, at):
        target = named(written, at)
        if target is None:
            return None
        note = lead(target)
        if not src or not src.startswith(RETIRED):
            meant = src or name_of(target) == old or (
                name_of(target).lower() == old.lower() and not letters_count(target))
            return link if note == src and meant else None
        if name_of(target) != name_of(src) and note != src:
            return None
        if note and note.lower() == target.lower():
            target = note
        for path in (target, RETIRED + target):  # where the note is, and where it was
            if path in files and (path == target or "/" in written):
                return link if path == src else None
        if others and note != into:
            unclear.add(written)
        return link

    changes = plan(files, change, old)
    if unclear:
        others = [p for p in others if listed(p)] or others
        raise RefactorError(
            f'nothing was changed: nothing tells whether these links mean "{old}" or '
            f"{' or '.join(sorted(map(as_given, others)))}: "
            f"{', '.join(f'[[{t}]]' for t in sorted(unclear))}. Undo the move of its file to "
            f"{RETIRED} with git or by hand, not with `move`, which leaves such links at the other "
            "note. Run this with its path there as --old, then retire it again")
    apply(changes)
    return {"changed": sorted(shown(p) for p, _, _ in changes)}


def the_note(old, files):
    src = pick(old, files)
    if src is None:
        raise RefactorError(f"no note titled {old!r}")
    return src


def place_at(dst, src, files, old, root):
    """Give the note at the path `src` the path `dst`, and every link the target that leads to the
    note it leads to now. The result names the notes changed, and those with the name of `dst`."""
    dst_file = os.path.join(root, *dst.split("/")) + ".md"
    if os.path.exists(dst_file):
        raise RefactorError(f"target already exists: {dst_file}")
    name = name_of(dst)
    same = [p for p in files if p != src and listed(p) and name_of(p) == name]
    others, paths = other_files(root), {dst if p == src else p for p in files}
    named, named_then = names(files, others), names(paths, others)
    before, after = leads(files), leads(paths)
    there = others | {p.lower() for p in paths if p != dst}  # every other file, in lower case

    def change(written, at):
        then, own = dst if at == src else at, False
        if at == src and RELATIVE.match(written):
            path, later = from_folder(src, written), from_folder(dst, written)
            own = path != later  # it names another one from the new folder
            if own and src.startswith(RETIRED) and later.lower() in there:
                return None  # it was written before the note was retired, and is right again
            if own and path.lower() in others:
                return path if holds(path) else name_of(path)
        target = named(written, at)
        note = target and before(target)
        if not note:
            return None
        by_path = note.lower() == target.lower()
        if note != src:
            if not listed(note) and (target == written or not by_path):
                return None  # no link is pointed at a retired note
            still = named_then(written, then)
            if not (own and by_path) and still and after(still) == note:
                return None
            links = [note, name_of(note)]
        else:  # with the folder when the link has one, or another note has the name
            alone = written if name == name_of(src) and "/" not in written else name
            note, links = dst, [dst, alone] if same or "/" in written else [alone, dst]
        for link in links:
            if after(link) == note and holds(link):
                return link
        raise RefactorError(
            f'nothing was changed: no link can lead to "{note}". It needs the folder, because '
            f"the name alone leads elsewhere, and it cannot hold {' '.join(LINK_ENDS)} or a blank "
            "at an end. Give the folder or one of the notes another name first")

    changes = plan(files, change, old, src, name)
    apply(changes, files[src], dst_file)
    result = {"changed": sorted(shown(p) for p, _, _ in changes)}
    if same:
        result["same_name"] = sorted(map(as_given, same))
    return [shown(files[src]), shown(dst_file)], result


def rename(old, new, root=CONTENT):
    # Listed, not taken from `os.path`: what is a letter on one system is part of a path on
    # another, and a base moves between them.
    check_new(new, PATH_SIGNS + LINK_SIGNS,
              "It is the name of a note, and part of links to it: leave out")
    files = note_files(root)
    src = the_note(old, files)
    paths, result = place_at(src[:len(src) - len(name_of(src))] + new, src, files, old, root)
    return {"renamed": paths, **result}


def move(old, to, root=CONTENT):
    files = note_files(root)
    src = the_note(old, files)
    # Compared as text, like the path of a note: a system may take `dev` for DEV, a link does not.
    folders = [f for f in (below(dp, root) for dp, _ in iter_folders(root)) if listed(f"{f}/")]
    if to not in folders:
        raise RefactorError(
            f'nothing was changed: no folder for notes has the path "{to}". A new one has to be '
            "made first, and one the indexes leave out takes no note. Give one of these: "
            + ", ".join(sorted(folders)))
    name = name_of(src)
    paths, result = place_at(name if to == "." else f"{to}/{name}", src, files, old, root)
    return {"moved": paths, **result}


def links(old, root=CONTENT):
    """{a note: its links that lead to the note `old`, as they are written}. Not that note itself:
    what it links to goes with it."""
    files = note_files(root)
    src = the_note(old, files)
    named, lead = names(files, other_files(root)), leads(files)

    def change(written, at):
        target = named(written, at)
        return "" if target is not None and lead(target) == src else None

    def found(text, at):
        return [m[0] for m in WIKILINK.finditer(text)
                if rewrite_text(m[0], lambda target: change(target, at)) != m[0]]

    return {"links": {shown(p): found(data.decode("utf-8"), below(p, root)[:-3])
                      for p, data, _ in sorted(plan(files, change, old)) if p != files[src]}}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Note surgery with link integrity.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for action, given in ((rename, "--new"), (relink, "--new"), (move, "--to"), (links, None)):
        sp = sub.add_parser(action.__name__)
        sp.add_argument("--old", required=True)
        if given:
            sp.add_argument(given, required=True, dest="new")
        sp.set_defaults(action=action)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # a code page may lack a letter of a file name
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        result = args.action(*[args.old, args.new] if "new" in args else [args.old])
    except RefactorError as e:
        print(f"refactor error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
