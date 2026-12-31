#!/usr/bin/env python3
"""Note surgery with link integrity.

Primitives:
  rename  — rename a note file, rewrite every wikilink that targets it (keeping
            |alias and #heading), and update the note's own `title:`.
  relink  — rewrite wikilink targets across the vault WITHOUT renaming a file
            (used by the refactor skill to merge notes).

Merge and split are orchestrated by the refactor skill on top of these.

Both do all of it or nothing. Every note is read before the first one is written, and a note
that cannot be read, such as one that is not UTF-8, ends the run with its name: it may hold
links to the old title, and nobody would see them break. When the system refuses a write, or an
editor saved a note in the meantime, what was written before it is put back. Only the links and
the title change: line ends stay.

--new is a name for `rename`, which refuses one with `/`, `\\` or `:` on every system. `relink`
points to another note: it takes its name or, as two notes may share one, its path below content/
without `.md`, such as `AI/New`, or `./New` for a note in content/ itself. It refuses a path that
leads to no note and a name that several notes have.

Usage:
  python refactor.py rename --old "Old Title" --new "New Title"
  python refactor.py relink --old "Old Title" --new "Target Title"
  python refactor.py relink --old "Old Title" --new "FOLDER/Target Title"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

CONTENT = "content"
EXCLUDE = {"_raw", "_indexes", "_outputs", "templates", ".obsidian", "ATTACHMENTS"}
WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")


class RefactorError(Exception):
    pass


def iter_notes(root=CONTENT):
    for dp, dn, fns in os.walk(root):
        rel = os.path.relpath(dp, root)
        if rel != ".":
            top = rel.split(os.sep)[0]
            if top in EXCLUDE or top.startswith("."):
                dn[:] = []
                continue
        for fn in fns:
            if fn.endswith(".md"):
                yield os.path.join(dp, fn)


def find_note(title, root=CONTENT):
    matches = [p for p in iter_notes(root) if os.path.basename(p)[:-3] == title]
    if not matches:
        raise RefactorError(f"no note titled {title!r}")
    if len(matches) > 1:
        raise RefactorError(f"ambiguous title {title!r}: {sorted(matches)}")
    return matches[0]


def rewrite_link_target(inside, old, new, keep_folder=True):
    """Given the text inside [[...]], return the rewritten inside if its target
    basename equals `old`, else None (leave untouched). A renamed note is still in the
    folder the link may name; another note may be in another one."""
    target = inside
    alias = heading = ""
    if "|" in target:
        target, rest = target.split("|", 1)
        alias = "|" + rest
    if "#" in target:
        target, rest = target.split("#", 1)
        heading = "#" + rest
    base = target.split("/")[-1]
    if base != old:
        return None
    prefix = target[: len(target) - len(base)] if keep_folder else ""
    return f"{prefix}{new}{heading}{alias}"


def rewrite_text(text, old, new, keep_folder=True):
    def repl(m):
        out = rewrite_link_target(m.group(1), old, new, keep_folder)
        return f"[[{out}]]" if out is not None else m.group(0)
    return WIKILINK.sub(repl, text)


def shown(path):
    return path.replace("\\", "/")


def plan(old, new, root, src=None):
    """Every note that has to change, as (path, its bytes now, its bytes then). `src` is the
    note that gets the new title; without it the links go to another note. Writes nothing;
    raises when a note cannot be read."""
    changes, not_read = [], []
    for p in iter_notes(root):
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
        new_txt = rewrite_text(txt, old, new, keep_folder=src is not None)
        if p == src:
            new_txt = re.sub(
                r'(?<![^\r\n])(title:\s*")' + re.escape(old) + r'(")',
                r"\g<1>" + new + r"\g<2>", new_txt)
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


def move(a, b):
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
            move(src, dst)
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
                move(dst, src)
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


def link_to(new, root):
    """The target of a link to the note `new`, a name or a path below `root`. Raises when that
    may be the wrong note: such a link looks right, and lint takes it."""
    notes = [os.path.relpath(p, root)[:-3].replace(os.sep, "/") for p in iter_notes(root)]
    notes = sorted(n for n in notes if not n.startswith("_graveyard/"))  # retired
    name = re.split(r"[/\\]", new)[-1]
    same = [n if "/" in n else f"./{n}" for n in notes if n.split("/")[-1] == name]
    if new == name:
        if len(same) < 2:
            return new
        why = f'{len(same)} notes have the name "{new}"'
    else:
        path = new[2:] if new.startswith("./") else new
        if path in notes:
            return path
        why = f'no note has the path "{new}"'
    way = (f"the one you mean: {' or '.join(same)}" if same else
           "the path of a note below content/, with / and without .md")
    raise RefactorError(f"nothing was changed: {why}. Give {way}")


def relink(old, new, root=CONTENT):
    changes = plan(old, link_to(new, root), root)
    apply(changes)
    return {"changed": sorted(shown(p) for p, _, _ in changes)}


def rename(old, new, root=CONTENT):
    # Listed, not taken from `os.path`: what is a letter on one system is part of a path on
    # another, and a base moves between them.
    found = [s for s in "/\\:" if s in new]
    if found:
        raise RefactorError(f'nothing was changed: the new name "{new}" holds {" ".join(found)}. '
                            "It is the name of a note, not a path: leave out / \\ :")
    src = find_note(old, root)
    dst = os.path.join(os.path.dirname(src), new + ".md")
    if os.path.exists(dst):
        raise RefactorError(f"target already exists: {dst}")
    changes = plan(old, new, root, src)
    apply(changes, src, dst)
    return {"renamed": [shown(src), shown(dst)],
            "changed": sorted(shown(p) for p, _, _ in changes)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Note surgery with link integrity.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("rename", "relink"):
        sp = sub.add_parser(name)
        sp.add_argument("--old", required=True)
        sp.add_argument("--new", required=True)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # a code page may lack a letter of a file name
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        result = rename(args.old, args.new) if args.cmd == "rename" else relink(args.old, args.new)
    except RefactorError as e:
        print(f"refactor error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
