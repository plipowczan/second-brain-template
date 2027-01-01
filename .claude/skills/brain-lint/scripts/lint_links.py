#!/usr/bin/env python3
"""Broken wikilinks and orphan notes. Run from the vault root (the folder that holds
content/); prints {"broken", "orphan_count", "orphans"} as JSON.

Importable: scan() walks the notes and resolves their links, and metrics.py builds its
link metrics on it, so lint and the review count orphans the same way.

A link resolves by the last part of its target, the note's file name without `.md`,
with a case-insensitive fallback; folders in the target do not pick a file. A note is an
orphan when no link anywhere (its own included) resolves to its name, compared without
case.

One exception: a path into a folder such as templates/ or _raw/ names a file there, which is
no note, also when a note has its name. Such a link is broken when there is no such file.
Links to templates/, attachments and images or PDFs are valid in any case."""
import json
import os
import posixpath
import re
import sys

ROOT = "content"
EXCLUDE_TOP = {"_raw", "_indexes", "_outputs", "_graveyard", "templates", "ATTACHMENTS", ".obsidian"}
# Those of them whose files are no notes; a retired note, in _graveyard/, is one.
FILE_FOLDERS = EXCLUDE_TOP - {"_graveyard"}
EXCLUDE_FILES = {"WRITING_STYLE.md", "WRITING_STYLE_ANALYSIS.md", "_index.md"}
LINK = re.compile(r'\[\[([^\]]+)\]\]')
FILE_EXT = (".jpg", ".jpeg", ".webm", ".gif", ".svg", ".webp")


def name_key(name):
    """The form in which lint compares note names: case does not count."""
    return name.lower()


def walk_notes(root=ROOT):
    """[(path, name)] for every note under root, in os.walk order. path is root joined
    with the note's relative path, with forward slashes; name is the file name without
    `.md`. Skips the infrastructure folders, templates, meta files and `_` files."""
    notes = []
    for dp, dn, fns in os.walk(root):
        rel = os.path.relpath(dp, root)
        if rel != ".":
            top = rel.split(os.sep)[0]
            if top in EXCLUDE_TOP or top.startswith("."):
                dn[:] = []
                continue
        for fn in fns:
            if not fn.endswith(".md"):
                continue
            if fn.endswith(".template.md") or fn in EXCLUDE_FILES:
                continue
            if fn.startswith("_"):
                continue  # underscore prefix = infrastructure, not a note (as in build_indexes.py)
            notes.append((os.path.join(dp, fn).replace("\\", "/"), fn[:-3]))
    return notes


def file_paths(root=ROOT):
    """The paths below root, in lower case, of the files in the folders whose files are no
    notes; one that ends with `.md` also without it."""
    _, folders, _ = next(os.walk(root), (root, [], []))
    found = set()
    for top in folders:
        if top in FILE_FOLDERS or top.startswith("."):
            for dp, _, fns in os.walk(os.path.join(root, top)):
                found.update(os.path.relpath(os.path.join(dp, fn), root).replace("\\", "/").lower()
                             for fn in fns)
    return found | {p[:-3] for p in found if p.endswith(".md")}


def named_file(tgt, at, files, notes):
    """The path, in lower case, when a target in the note `at` is one into a folder whose files
    are no notes, else None. As in refactor.py (`names`): with `./` or `../` in front it starts at
    the folder of `at`, and it may name a note in a folder called templates further down. `files`
    is file_paths(), `notes` the paths of the notes, also in lower case. Compared as text: a link may
    hold `..` or the address of another computer, and the system would look there."""
    dots = re.match(r"(\.\.?/)+", tgt)
    top, *rest = tgt[dots.end() if dots else 0:].split("/")
    if not rest or not (top in FILE_FOLDERS or top.startswith(".")):
        return None
    path = (posixpath.normpath(posixpath.join(posixpath.dirname(at), tgt)) if dots else tgt).lower()
    if path not in files and (path in notes if dots else any(n.endswith("/" + path) for n in notes)):
        return None
    return path


def strip_code(t):
    """Remove fenced blocks and inline code spans, whose links are examples."""
    t = re.sub(r'```.*?```', '', t, flags=re.DOTALL)
    t = re.sub(r'`[^`\n]*`', '', t)
    return t


def link_targets(text):
    """The target of every wikilink outside code, in order: alias (`|`, also the
    table-escaped `\\|`) and heading (`#`) removed, blanks dropped."""
    out = []
    for raw in LINK.findall(strip_code(text)):
        tgt = raw.replace("\\|", "|").split("|")[0].split("#")[0].strip()
        if tgt:
            out.append(tgt)
    return out


def scan(root=ROOT):
    """Walk the notes under root and resolve every link. Returns a dict:

    - notes: [(path, name)] as walk_notes() gives them;
    - incoming: the set of names links resolve to (a link's last part when a note has
      exactly that name, else its lower-case form);
    - broken: {path: [target, ...]} for links that resolve to nothing, in walk order;
    - orphans: names of the notes no link resolves to, sorted (a name twice when two
      orphan files share it);
    - orphan_notes: [(path, name)] of those notes, in walk order;
    - edges: [(source path, target name)], one per link that resolves to a note,
      self-links included; the target is the form that went into incoming;
    - other_links: [(source path, target)] for valid links that name no note: files in
      templates/, _raw/ and such, attachments, images and PDFs;
    - unreadable: paths of the notes that are not UTF-8, in walk order. Links to them count,
      the links in them are not known. lint_scan.py names them, so the script does not."""
    notes = walk_notes(root)
    names = set()
    paths = set()
    at = {}
    for p, name in notes:
        relp = at[p] = os.path.relpath(p, root).replace("\\", "/")[:-3]
        names.add(name)
        paths.add(relp)
        paths.add(relp.lower())
    names_l = {name_key(n) for n in names}
    files = file_paths(root)

    broken, incoming, edges, other, unreadable = {}, set(), [], [], []
    for p, _ in notes:
        try:
            with open(p, encoding="utf-8") as f:
                text = f.read()
        except UnicodeDecodeError:
            unreadable.append(p)
            continue
        for tgt in link_targets(text):
            base = tgt.split("/")[-1]
            low = tgt.lower()
            file = named_file(tgt, at[p], files, paths)
            note = file is None and (tgt in paths or low in paths or base in names
                                     or name_key(base) in names_l)
            ok = (note or file in files or (file or tgt).startswith("templates/")
                  or low.endswith(".png") or low.endswith(".pdf")
                  or "ATTACHMENTS" in tgt or low.endswith(FILE_EXT))
            if not ok:
                broken.setdefault(p, []).append(tgt)
            elif not note:
                other.append((p, tgt))
            elif base in names:
                incoming.add(base)
                edges.append((p, base))
            else:
                incoming.add(name_key(base))
                edges.append((p, name_key(base)))

    incoming_l = {name_key(x) for x in incoming}
    orphan_notes = [(p, n) for p, n in notes if n not in incoming and name_key(n) not in incoming_l]
    return {"notes": notes, "incoming": incoming, "broken": broken,
            "orphans": sorted(n for _, n in orphan_notes), "orphan_notes": orphan_notes,
            "edges": edges, "other_links": other, "unreadable": unreadable}


def report(result):
    """The JSON object the script prints."""
    return {"broken": result["broken"], "orphan_count": len(result["orphans"]),
            "orphans": result["orphans"]}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # avoid cp1252 crash on non-Latin content
    print(json.dumps(report(scan(ROOT)), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
