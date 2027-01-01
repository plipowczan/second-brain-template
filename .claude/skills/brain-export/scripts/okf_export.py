#!/usr/bin/env python3
"""Copy the base, or chosen folders of it, into a new folder that conforms to OKF 0.3, so
that a tool that knows neither Obsidian nor this template sees the links between the notes.

    python okf_export.py [--root VAULT] [--preview] [--out FOLDER] [--title TEXT] [FOLDER ...]

The copy is for the owner's own tools: titles and text of the notes are in it unchanged.
There is no privacy layer, so --public is refused. The base is only read.

FOLDER is relative to content/; without one the whole base is copied. --root is the folder
that holds content/ (default: the current one). --out defaults to a new folder next to the
base, `<base folder>-okf-YYYY-MM-DD`. --title is the title of the copy (default: the name of
the base's folder).

--preview converts everything in memory, runs the checks and prints the report, and writes
nothing. An export writes the same files to a temporary folder beside the target, reads them
back, checks them and renames the folder. It prints the same report, one JSON object:

    mode            "preview" or "export"
    title, target   the title; the folder that would be or was written
    folders         {topic folder: notes in the copy}, "(root)" for loose notes
    notes           in_scope, exported, without_type, left_out {reason: number}
    left_out        [{path, reason, detail}], detail only for "header" and "unreadable"
    links           wikilinks by what became of them: to_note is a link now, not_in_copy,
                    no_such_note, same_note and file are text. ordinary counts the links
                    [text](path) and definitions [x]: path to local files, which stay as
                    written, in_headers the wikilinks left in header values
    sources         url, note, description
    readable_links  links to a note that a reader of plain Markdown links sees: before in the
                    exported notes as they are in the base, after in the copy
    problems        failed checks; empty when all passed

Exit codes: 0 done; 1 refused or could not run, nothing was written; 2 a check failed, there
is no copy; 3 the run failed and its temporary folder could not be removed (the path is on
stderr); 130 interrupted, there is no copy."""

import argparse
import datetime as dt
import json
import os
import posixpath
import re
import shutil
import stat
import sys
import tempfile
import time
import unicodedata
from collections import Counter, namedtuple
from pathlib import Path
from urllib.parse import quote, unquote

try:
    import yaml
except ImportError:
    print("okf_export: PyYAML is missing. Install it with: pip install -r requirements.txt",
          file=sys.stderr)
    sys.exit(1)

# What build_indexes.py (brain-reindex) takes for a note, so that the notes here are the
# nodes of graph.md. That script cannot be imported: importing it rewrites the indexes.
NOT_NOTES = {"_raw", "_indexes", "_outputs", "_graveyard", "templates", ".obsidian"}
# Folders directly below content/ whose files are no notes, and so are the hidden ones: a link
# with such a path names a file there, also when a note has its name.
FILE_FOLDERS = NOT_NOTES - {"_graveyard"} | {"ATTACHMENTS"}
META_FILES = {"WRITING_STYLE.md", "WRITING_STYLE_ANALYSIS.md", "_index.md"}
RESERVED = {"index.md", "log.md"}
NO = {"false", "no", "n", "off", "0"}
WIKILINK_KINDS = ("to_note", "not_in_copy", "no_such_note", "same_note", "file")
NOTICE = ("This copy is for its owner's own tools. Titles and text of the notes are in it "
          "unchanged, so do not send it on.")


class Refused(Exception):
    """The run cannot start; the message says why."""


class LeftBehind(Exception):
    """The temporary folder could not be removed."""


class HeaderError(ValueError):
    """A header OKF cannot read; the message says why."""


# --- Notes and names -----------------------------------------------------------------

def walk(content):
    """(notes, others): the notes of the base as paths below content/, in the order in which
    build_indexes.py resolves names, and every other file."""
    def fail(error):        # os.walk passes over a folder it cannot open without a word
        raise error

    notes, others = [], set()
    for folder, _, files in os.walk(content, onerror=fail):
        rel = os.path.relpath(folder, content).replace("\\", "/")
        parts = [] if rel == "." else rel.split("/")
        for name in files:
            path = "/".join(parts + [name])
            note = (name.endswith(".md") and not name.endswith(".template.md")
                    and name not in META_FILES and not name.startswith("_")
                    and not NOT_NOTES.intersection(parts))
            notes.append(path) if note else others.add(path)
    notes.sort(key=lambda p: p[:-3].lower())
    return notes, others


def fold(name):
    return unicodedata.normalize("NFC", name).lower()


class Names:
    """Which note a name in a wikilink means: resolve() of build_indexes.py (the exact path, which
    starts at the folder of the note with the link when it has `./` or `../` in front, else the
    first note with that file name, but none for a path into a folder such as templates/), then
    the file name without regard to case, as lint does. Notes are named by their path without
    `.md`."""

    def __init__(self, notes):
        self.paths = {n[:-3] for n in notes}
        self.stems, self.folded = {}, {}
        for path in (n[:-3] for n in notes):
            stem = path.rsplit("/", 1)[-1]
            self.stems.setdefault(stem, path)
            self.folded.setdefault(fold(stem), path)

    def find(self, name, at):
        """The note that `name` means in the note `at`, or None."""
        if name in self.paths:
            return name
        if name.startswith(("./", "../")):
            near = posixpath.normpath(posixpath.join(posixpath.dirname(at), name))
            if near in self.paths and near.split("/")[-1] == name.split("/")[-1]:  # not a folder
                return near
        top, *rest = re.sub(r"^(\.\.?/)+", "", name).split("/")
        if rest and (top in FILE_FOLDERS or top.startswith(".")):
            return None
        stem = name.rsplit("/", 1)[-1]
        return self.stems.get(stem) or self.folded.get(fold(stem))


def select(notes, folders, content):
    """The notes in the named folders and below, or all of them; and the folders' real names."""
    known = set()
    for note in notes:
        parts = note.split("/")[:-1]
        known.update("/".join(parts[:n]) for n in range(1, len(parts) + 1))
    chosen = set()
    for given in folders:
        name = given.replace("\\", "/").removeprefix("./").strip("/")
        # relative to content/; `content/TOPIC` means TOPIC only when there is no folder
        # content/content/TOPIC, with notes or without
        for name in dict.fromkeys((name, name.removeprefix("content/"))):
            found = {name} & known or {k for k in known if fold(k) == fold(name)}
            if found or (content / name).is_dir():
                break
        if not found:
            raise Refused(f"{given!r} is no folder with notes below content/. Name folders only, "
                          "for example TOPIC/SUB; tags and single notes cannot be chosen.")
        chosen |= found
    scope = [n for n in notes if not folders or any(n.startswith(c + "/") for c in chosen)]
    return scope, sorted(chosen)


# --- Headers -------------------------------------------------------------------------

# text[start:end] is the YAML, text[body:] the note's body; data is None for an empty header.
Header = namedtuple("Header", "start end body data node")


# How many values the aliases of a frontmatter may add to those written in it.
MAX_REPEATED = 10_000


def repeated_too_often(root):
    """The top-level key of a composed frontmatter at which its aliases, followed, have met
    more than MAX_REPEATED values beyond those written in it, or None. Such a frontmatter must
    not be loaded: an alias of an alias doubles, so a few lines stand for more than memory
    holds, and the loader copies the pairs of a merge (`<<`). A text counts once more for
    every 100 characters. A value that holds itself is not followed again, but a mapping that
    merges one it lies in counts as too much, because the loader then copies in circles.
    Copied into each script that loads a frontmatter; test_alias_limit.py of brain-lint
    compares the copies."""
    def cost(node):
        return 1 + (len(node.value) // 100 if node.id == "scalar" else 0)

    def inside(node):
        return ([] if node.id == "scalar" else node.value if node.id == "sequence" else
                [x for pair in node.value for x in pair])

    left, seen, todo = MAX_REPEATED, set(), [root] if root else []
    while todo:     # what is written: every node once
        node = todo.pop()
        if id(node) not in seen:
            seen.add(id(node))
            left += cost(node)
            todo.extend(inside(node))
    if not root or root.id != "mapping":
        parts = [(root, root)] if root else []
    else:
        left -= cost(root)     # met here, not on the walk below
        parts = [(key, x) for key, value in root.value for x in (key, value)]
    for name, part in parts:
        todo, open_ = [(part, False)], {id(root)} - {id(part)}     # open_: on the way down
        while todo:
            node, leaving = todo.pop()
            if leaving:
                open_.discard(id(node))
                continue
            left -= cost(node)
            if left < 0:
                return name
            if node.id == "scalar" or id(node) in open_:
                continue
            open_.add(id(node))
            for key, value in node.value if node.id == "mapping" else ():
                if key.tag == "tag:yaml.org,2002:merge" and not open_.isdisjoint(
                        map(id, [value] + (value.value if value.id == "sequence" else []))):
                    return name
            todo.append((node, True))
            todo.extend((x, False) for x in reversed(inside(node)))
    return None


def read_header(text):
    """The header of a file as OKF reads it (§4), or None when the file has none."""
    lines = text.split("\n")
    if lines[0].removesuffix("\r") != "---":
        number, first = next(((n, x) for n, x in enumerate(
            (y.replace("\ufeff", "").strip() for y in lines), 1) if x), (1, ""))
        if first == "---":
            raise HeaderError("the first line of the file is not exactly ---")
        # `----` or `--- # c` opens no header here, but lint reads the lines below it as
        # one: a `publish: false` there would be lost. With a byte-order mark, a space or a
        # blank line in front lint reads none either, but it was meant as one all the same
        if first.startswith("---"):
            raise HeaderError(f"line {number}: the opening line is not exactly ---")
        return None
    start = end = len(lines[0]) + 1
    for number, line in enumerate(lines[1:], 2):
        # `--- ` ends it for other tools, so it makes the header unreadable below; an
        # indented `---` is a line of a YAML value
        if line.rstrip() == "---":
            break
        end += len(line) + 1
    else:
        raise HeaderError("no closing --- line")
    if line.removesuffix("\r") != "---":
        raise HeaderError(f"line {number}: the closing line is not exactly ---")
    try:
        node = yaml.compose(text[start:end], Loader=yaml.SafeLoader)
        # Before it is loaded: neither could be, or not in any time worth waiting for.
        loop = in_itself(node)
        if loop:
            raise HeaderError(f"line {loop.start_mark.line + 2}: a value that holds itself "
                              "through an alias")
        many = repeated_too_often(node)
        if many:
            raise HeaderError(f"line {many.start_mark.line + 2}: aliases that repeat more than "
                              f"{MAX_REPEATED} values")
        data = yaml.safe_load(text[start:end])
    except HeaderError:
        raise
    except Exception as e:     # one note must not end the export; the same words as in lint
        mark = getattr(e, "problem_mark", None) or getattr(e, "context_mark", None)
        problem = getattr(e, "problem", None) or (str(e).splitlines() or [""])[0]
        if not isinstance(e, (yaml.YAMLError, ValueError)):     # KeyError says only "'x'"
            problem = f"{type(e).__name__}: {problem}"
        raise HeaderError((f"line {mark.line + 2}: " if mark else "") + problem) from e
    if data is not None and not isinstance(data, dict):
        raise HeaderError("not a list of `key: value` lines")
    if data is None and "".join(lines[number:]).lstrip().startswith("---"):
        raise HeaderError("an empty header, and another --- line right after it")
    twice = repeated_key(node)
    if twice:
        raise HeaderError(f"line {twice.start_mark.line + 2}: the key {twice.value!r} is there twice")
    for at, dashes in enumerate(lines[1:number - 1]):
        if dashes.strip() == "---" and not in_written_value(node, at):
            raise HeaderError(f"line {at + 2}: an indented --- outside a | or > or quoted value")
    deep = too_deep(node)
    if deep:
        raise HeaderError(f"line {deep.start_mark.line + 2}: more than {MAX_NESTING} lists and "
                          "mappings inside one another")
    return Header(start, end, end + len(line) + 1, data, node)


# The walks below keep the nodes still to visit in a list, not on the stack: PyYAML composes
# a header a few hundred levels deep, deeper than a walk that calls itself per level can go.

# How many lists and mappings a header may hold inside one another, aliases followed. The copy
# writes a header in braces or with aliases out with PyYAML, which calls itself per level.
MAX_NESTING = 100


def children(node):
    """The nodes in a list or mapping, keys too, in the order of the text."""
    return node.value if isinstance(node, yaml.SequenceNode) else \
        [x for pair in node.value for x in pair]


def in_written_value(node, line):
    """Whether a line of the header lies inside a block scalar (| or >) or a quoted one. An
    indented `---` anywhere else is more likely a mistyped end than part of a value."""
    todo, seen = [node], set()
    while todo:
        node = todo.pop()
        if node is None or id(node) in seen:
            continue
        seen.add(id(node))
        if isinstance(node, yaml.ScalarNode):
            end = node.end_mark
            if (node.style in ("|", ">", '"', "'") and node.start_mark.line < line
                    and (line < end.line or line == end.line and end.column > 0)):
                return True
            continue
        todo.extend(children(node))
    return False


def in_itself(node):
    """The first list or mapping that holds itself, as `a: &x [*x]` does, or None. PyYAML loads
    it, but it cannot be written out again."""
    todo, open_, done = [(node, False)], set(), set()     # open_: the nodes on the way down
    while todo:
        node, leaving = todo.pop()
        if leaving:
            open_.discard(id(node))
            done.add(id(node))
        elif node is None or isinstance(node, yaml.ScalarNode) or id(node) in done:
            continue
        elif id(node) in open_:
            return node
        else:
            open_.add(id(node))
            todo.append((node, True))
            todo.extend((child, False) for child in reversed(children(node)))
    return None


def repeated_key(node):
    """The first key written twice in one mapping, at any depth, in the order of the text, or
    None."""
    todo, seen = [node], set()
    while todo:
        node = todo.pop()
        if isinstance(node, tuple):         # a key, and the keys before it in its mapping
            key, keys = node
            if (key.tag, key.value) in keys:
                return key
            keys.add((key.tag, key.value))
        elif node is None or isinstance(node, yaml.ScalarNode) or id(node) in seen:
            continue
        elif isinstance(node, yaml.SequenceNode):
            seen.add(id(node))
            todo.extend(reversed(node.value))
        else:
            seen.add(id(node))
            keys = set()
            for key, value in reversed(node.value):
                todo.append(value)
                if isinstance(key, yaml.ScalarNode):
                    todo.append((key, keys))
    return None


def too_deep(root):
    """The first list or mapping past MAX_NESTING of them on the deepest way down, aliases
    followed, or None when no way is that deep. No value may hold itself (in_itself)."""
    def inner(node):
        return [c for c in children(node) if not isinstance(c, yaml.ScalarNode)]

    depth, todo = {}, [root]        # lists and mappings from a node down, the node included
    while todo:
        node = todo[-1]
        if node is None or isinstance(node, yaml.ScalarNode) or id(node) in depth:
            todo.pop()
            continue
        missing = [c for c in inner(node) if id(c) not in depth]
        if missing:                 # their depth first; then this node again
            todo.extend(missing)
            continue
        depth[id(node)] = 1 + max((depth[id(c)] for c in inner(node)), default=0)
        todo.pop()
    if depth.get(id(root), 0) <= MAX_NESTING:
        return None
    node = root
    for _ in range(MAX_NESTING):
        node = max(inner(node), key=lambda c: depth[id(c)])
    return node


def held_back(data):
    """The mark with which the owner keeps a note in, or None."""
    for key, value in (data or {}).items():
        key = str(key).strip().lower()
        text = "" if value in (None, [], {}) else str(value).strip().lower()
        if key in ("draft", "private") and text and text not in NO:
            return f"marked {key}"
        if key == "publish" and text in NO:
            return "marked publish: false"
    return None


# --- Code and links ------------------------------------------------------------------

FENCE = re.compile(r"((?:[ \t]*>)*)[ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)*(`{3,}|~{3,})(.*)")
FENCE_END = re.compile(r"((?:[ \t]*>)*)[ \t]*(`{3,}|~{3,})\s*")
QUOTE = re.compile(r"(?:[ \t]*>)*")
# Not after a `\`, not `[[1]](https://…)`, which is a Markdown link with the text `[1]`.
WIKILINK = re.compile(r"(?<!\\)(!?)\[\[(?!\[)(?=[^\]\n]*[^\]\s])((?:(?!\[\[)[^\]\n])+)\]\]"
                      r"(?!\([ \t]*<?[A-Za-z][A-Za-z0-9+.-]*:)")
INLINE = re.compile(r"(?<!\\)\]\([ \t]*(<[^<>\n]*>|(?:[^\s()<>]|\([^\s()<>]*\))+)"
                    r"(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*\)")
DEFINITION = re.compile(r"^ {0,3}\[(?!\^)[^\]\n]+\]:[ \t]*(<[^<>\n]*>|\S+)", re.M)
NOT_LOCAL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:|//|#|$")


def mask(text):
    """The text with every character of code replaced by NUL, so that positions stay. Code is
    a fenced block, also in a quote or after a list bullet, and a code span within one line.
    Lines indented by four spaces are not code: that depends on the lists around them, and
    lint does not take them for code either."""
    out, fence, depth = [], None, 0
    for line in text.split("\n"):
        if fence and QUOTE.match(line)[0].count(">") < depth:
            fence = None        # the quote that held the block is over
        if fence is None:
            m = FENCE.match(line)
            if m and not (m[2][0] == "`" and "`" in m[3]):
                fence, depth = m[2], m[1].count(">")
                out.append("\0" * len(line))
            else:
                out.append(mask_spans(line))
            continue
        out.append("\0" * len(line))
        m = FENCE_END.fullmatch(line)
        if m and m[1].count(">") == depth and m[2][0] == fence[0] and len(m[2]) >= len(fence):
            fence = None
    return "\n".join(out)


def mask_spans(line):
    i = line.find("`")
    if i < 0:
        return line
    out, i = list(line), 0
    while i < len(line):
        if line[i] == "\\":
            i += 2
        elif line[i] != "`":
            i += 1
        else:
            ticks = re.match("`+", line[i:])[0]
            close = re.search(f"(?<!`){ticks}(?!`)", line[i + len(ticks):])
            stop = i + len(ticks) + (close.end() if close else 0)
            if close:
                out[i:stop] = "\0" * (stop - i)
            i = stop
    return "".join(out)


def wikilinks(text):
    """Every wikilink outside code, as regex matches: group 1 is the `!` of an embed. The
    text between the brackets is text[m.start(2):m.end(2)], as the match can hold NULs."""
    return list(WIKILINK.finditer(mask(text)))


def local_links(text):
    """The targets of ordinary links and reference definitions to local files, as written."""
    masked = mask(text)
    masked = WIKILINK.sub(lambda m: "\0" * len(m[0]), masked)
    found = [m[1].strip("<>") for rx in (INLINE, DEFINITION) for m in rx.finditer(masked)]
    return [t for t in found if not NOT_LOCAL.match(t)]


def link_goal(here, target, paths):
    """The file among paths that a link in the file `here` leads to (§6), or None."""
    path = unquote(re.split("[#?]", target)[0])
    path = path.lstrip("/") if path.startswith("/") else posixpath.join(posixpath.dirname(here), path)
    path = posixpath.normpath(path)
    return path if path in paths else None


def note_links(files, paths):
    """How many links in the bodies of the files lead to a note among paths."""
    return sum(is_note(link_goal(rel, target, paths) or "")
               for rel, text in files.items() for target in local_links(body_of(text)))


def is_note(path):
    return path.endswith(".md") and path.rsplit("/", 1)[-1] not in RESERVED


def body_of(text):
    header = read_header(text)
    return text[header.body:] if header else text


def link_path(here, note):
    """The target of a link from the file `here` to a file, both as paths in the copy."""
    return quote(posixpath.relpath(note, posixpath.dirname(here) or "."))


# --- Text that Markdown must not read as formatting ----------------------------------

def literal(text):
    """A plain name or title as Markdown text."""
    text = re.sub(r"([\\`*\[\]<|])", r"\\\1", text)
    return re.sub(r"(?<![^\W_])_|_(?![^\W_])", r"\\_", text)


def split_link(inner):
    """(name of the note, visible text as Markdown) of what stands between the brackets."""
    m = re.match(r"(.*?)\\?\|(.*)", inner)      # `\|` is the pipe of a link in a table
    target, alias = (m[1], m[2].strip()) if m else (inner, "")
    name, _, rest = (x.strip() for x in target.partition("#"))
    if alias:
        text = re.sub(r"(?<!\\)\[", r"\\[", alias)
        if (len(text) - len(text.rstrip("\\"))) % 2:
            text += "\\"
        return name, text
    headings = [h.strip() for h in rest.split("#") if h.strip()]
    shown = [h for h in headings if not h.startswith("^")] if name else headings
    first = [(name if rest else target.strip()).rsplit("/", 1)[-1]] if name else []
    return name, literal(" > ".join(first + shown) or target.strip())


def visible(text):
    """The text with every wikilink replaced by what it shows."""
    return WIKILINK.sub(lambda m: split_link(m[2])[1], text)


def plain(text):
    """Text that stands where a link stood, so that it does not start a list or a heading."""
    return re.sub(r"^(\d{1,9})([.)])(?=\s|$)", r"\1\\\2", re.sub(r"^([-+>#])", r"\\\1", text))


# --- The conversion ------------------------------------------------------------------

class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def dump(data):
    return yaml.dump(data, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=10**9,
                     default_flow_style=False)


def value_end(node):
    """Where a value ends in the YAML; PyYAML puts the end of a block list or mapping behind
    the comments and blank lines that follow it."""
    if isinstance(node, yaml.ScalarNode) or node.flow_style or not node.value:
        return node.end_mark.index
    last = node.value[-1]
    return value_end(last[1] if isinstance(node, yaml.MappingNode) else last)


class Converter:
    def __init__(self, names, others, exported):
        self.names, self.exported = names, exported
        self.others = others
        self.other_names = {fold(p.rsplit("/", 1)[-1]) for p in others}
        self.other_names |= {n[:-3] for n in self.other_names if n.endswith(".md")}
        self.links, self.sources = Counter(), Counter()

    def note(self, rel, text, header):
        """The note as it stands in the copy."""
        if header is None:
            return self.body(rel, text)
        body = self.body(rel, text[header.body:])
        block = self.header(rel, text[header.start:header.end], header)
        if yaml.safe_load(block) is None:      # an empty header is no mapping (§11.1)
            return ("\r\n" if text[:header.start].endswith("\r\n") else "\n") + body
        self.links["in_headers"] += len(WIKILINK.findall(block))
        return text[:header.start] + block + text[header.end:header.body] + body

    def body(self, rel, text):
        out, at = [], 0
        for m in wikilinks(text):
            out += text[at:m.start()], self.link(rel, text[m.start(2):m.end(2)], bool(m[1]))
            at = m.end()
        return "".join(out) + text[at:]

    def link(self, rel, inner, embed):
        name, text = split_link(inner)
        if not name:
            self.links["same_note"] += 1
            return plain(text)
        note = self.names.find(name, rel)
        if note:
            if note + ".md" in self.exported:
                self.links["to_note"] += 1
                return f"[{text}]({link_path(rel, note + '.md')})"
            self.links["not_in_copy"] += 1
            return plain(text)
        last = name.rsplit("/", 1)[-1]
        if embed or fold(last) in self.other_names:
            self.links["file"] += 1
            return plain(literal(last) if embed else text)
        self.links["no_such_note"] += 1
        return plain(text)

    def header(self, rel, block, header):
        """The YAML of the header with `description` and `sources`; other lines keep their bytes."""
        eol = "\r\n" if block.endswith("\r\n") else "\n"
        node, data = header.node, header.data
        if data is None:
            return block
        if node.flow_style or any(isinstance(t, yaml.AliasToken) for t in yaml.scan(block)):
            block = dump(data).replace("\n", eol)     # no line of its own for every key
            node = yaml.compose(block, Loader=yaml.SafeLoader)
        pairs = [(k, v) for k, v in node.value if isinstance(k, yaml.ScalarNode)]
        keys = {k.value for k, _ in pairs}
        edits = [(k.start_mark.index, k.end_mark.index, "description") for k, _ in pairs
                 if k.value == "summary" and "description" not in keys]
        old = [(k, v) for k, v in pairs if k.value in ("source", "sources")]
        entries = [self.source(rel, item) for k, _ in old for item in listed(data[k.value])]
        if old and not (keys.isdisjoint({"source"}) and entries == data["sources"]):
            new = dump({"sources": entries}) if entries else ""
            for key, value in old:
                start = key.start_mark.index - key.start_mark.column
                stop = len(block[:value_end(value)].rstrip())
                stop = block.find("\n", stop) + 1 or len(block)
                indent = " " * key.start_mark.column
                edits.append((start, stop, "".join(indent + x + eol for x in new.splitlines())))
                new = ""
        for start, stop, text in sorted(edits, reverse=True):
            block = block[:start] + text + block[stop:]
        return block

    def source(self, rel, value):
        """One entry of `sources` with a `resource`."""
        if isinstance(value, dict):
            entry = dict(value)
            given = entry.get("resource") or entry.get("title") or "source without an address in the base"
            kind, resource, title = self.resource(rel, str(given))
            entry["resource"] = resource
            if title:
                entry.setdefault("title", title)
        else:
            while isinstance(value, list) and len(value) == 1 and isinstance(value[0], list):
                value = value[0]
            if isinstance(value, list):         # [[Note]] without quotes is a list in a list
                value = f"[[{', '.join(map(str, value))}]]"
            kind, resource, title = self.resource(rel, str(value).strip())
            entry = {"resource": resource, **({"title": title} if title else {})}
        self.sources[kind] += 1
        return entry

    def resource(self, rel, value):
        """(kind, resource, title or None) for a source as the note `rel` names it."""
        if re.fullmatch(r"(?:[A-Za-z][\w+.-]*://|(?:doi|urn|mailto):)\S+", value):
            return "url", value, None
        link = WIKILINK.fullmatch(value)
        path = value.removeprefix("content/")
        note = (self.names.find(split_link(link[2])[0], rel) if link
                else path[:-3] if path.endswith(".md") and path[:-3] in self.names.paths else None)
        if note and note + ".md" in self.exported:
            return "note", "/" + quote(note + ".md"), None
        if note or path in self.others or path.startswith("_raw/"):
            return "description", f"file of the base, not in this copy: {note + '.md' if note else path}", None
        web = re.findall(r"https?://[^\s<>\"']+", value)
        if len(web) == 1:
            url = web[0]
            while url[-1] in ".,;:!?]" or (url[-1] == ")" and url.count(")") > url.count("(")):
                url = url[:-1]
            return "url", url, value
        text = visible(value)
        if text.startswith("/") or not re.search(r"\s", text):    # §6.2 would read it as a path
            text = f"source as written in the base: {text}"
        return "description", text, None


def listed(value):
    items = value if isinstance(value, list) else [value]
    return [x for x in items if x not in (None, "", [], {})]


def index_files(notes, title, folders):
    """{path: text} of an index.md for every folder. notes is {path: header data or None}."""
    dirs = {""}
    for rel in notes:
        parts = rel.split("/")[:-1]
        dirs.update("/".join(parts[:n]) for n in range(1, len(parts) + 1))
    out = {}
    for folder in sorted(dirs):
        here = posixpath.join(folder, "index.md")
        subs, own = [], []
        for sub in sorted((d for d in dirs if d and posixpath.dirname(d) == folder), key=fold):
            n = sum(rel.startswith(sub + "/") for rel in notes)
            subs.append(f"* [{literal(posixpath.basename(sub))}]({link_path(here, sub + '/index.md')})"
                        f" - {n} note{'' if n == 1 else 's'}")
        for rel, data in notes.items():
            if posixpath.dirname(rel) != folder:
                continue
            data = data or {}
            name = one_line(data.get("title")) or posixpath.basename(rel)[:-3]
            text = one_line(data.get("description")) or one_line(data.get("summary"))
            own.append((fold(name), f"* [{literal(name)}]({link_path(here, rel)})"
                        + (f" - {literal(text)}" if text else "")))
        sections = [(head, lines) for head, lines in
                    (("# Folders", subs), ("# Notes", [x for _, x in sorted(own)])) if lines]
        text = ""
        if not folder:
            part = f" (folders: {', '.join(folders)})" if folders else ""
            text = '---\nokf_version: "0.3"\n' + dump({"title": title, "description": (
                f'The owner\'s own copy of the base "{title}"{part}, for their own tools: titles and '
                "text of the notes are unchanged, so do not send it on.")}) + "---\n\n"
            sections[0][1].insert(0, NOTICE + "\n")
        out[here] = text + "\n".join(f"{head}\n\n" + "\n".join(lines) + "\n" for head, lines in sections)
    return out


def one_line(value):
    if value in (None, "", [], {}):
        return ""
    return re.sub(r"\s+", " ", WIKILINK.sub(lambda m: m[2].split("|")[-1], str(value))).strip()


def convert(root, folders, title):
    """(files, own, report): the copy as {path: text}, the local links its notes had before as
    {path: [target]}, and the report without the keys that need the finished copy."""
    content = root / "content"
    notes, others = walk(content)
    scope, chosen = select(notes, folders, content)
    texts, headers, left_out = {}, {}, []
    for rel in scope:
        reason = by_path(rel) or ("symbolic link" if through_link(content, rel) else None)
        detail = None
        if not reason:
            try:
                rel.encode("utf-8")
                texts[rel] = (content / rel).read_bytes().decode("utf-8")
                headers[rel] = read_header(texts[rel])
                reason = held_back(headers[rel].data) if headers[rel] else None
            except HeaderError as e:
                reason, detail = "header", str(e)
            except UnicodeError:
                reason, detail = "unreadable", "not UTF-8"
            except OSError as e:
                reason, detail = "unreadable", e.strerror or type(e).__name__
        if reason:
            texts.pop(rel, None)
            headers.pop(rel, None)
            left_out.append({"path": rel, "reason": reason, **({"detail": detail} if detail else {})})
    reasons = Counter(x["reason"] for x in left_out)
    if not texts:
        held = ", ".join(f"{why} {n}" for why, n in sorted(reasons.items())) or "there is no note"
        raise Refused(f"nothing to export: {held}.")

    converter = Converter(Names(notes), others, set(texts))
    files = {rel: converter.note(rel, text, headers[rel]) for rel, text in texts.items()}
    own = {rel: local_links(body_of(text)) for rel, text in texts.items()}
    data = {rel: h.data if h else None for rel, h in headers.items()}
    files.update(index_files(data, title, chosen))
    topics = Counter(rel.split("/")[0] if "/" in rel else "(root)" for rel in texts)
    links = {kind: converter.links[kind] for kind in WIKILINK_KINDS}
    links["ordinary"] = sum(map(len, own.values()))
    links["in_headers"] = converter.links["in_headers"]
    return files, own, {
        "folders": dict(sorted(topics.items())),
        "notes": {"in_scope": len(scope), "exported": len(texts),
                  "without_type": sum(not (d or {}).get("type") for d in data.values()),
                  "left_out": dict(sorted(reasons.items()))},
        "left_out": left_out,
        "links": links,
        "sources": {kind: converter.sources[kind] for kind in ("url", "note", "description")},
        "readable_links": {"before": note_links(texts, set(notes)), "after": None},
    }


def through_link(content, rel):
    """Whether the note, or a folder above it below content/, is a symbolic link or a Windows
    junction, which os.walk goes into. What a link leads to may lie outside the base or in a
    folder that stays home. The junction test reads the reparse tag, as os.path.isjunction
    does from Python 3.12 on."""
    path = content
    for part in rel.split("/"):
        path = path / part
        try:
            tag = getattr(os.lstat(path), "st_reparse_tag", None)
        except OSError:     # reading the note says why
            return False
        if path.is_symlink() or tag is not None and tag == stat.IO_REPARSE_TAG_MOUNT_POINT:
            return True
    return False


def by_path(rel):
    """Why the place of a note keeps it out, or None."""
    *folders, name = rel.split("/")
    lower = {f.lower() for f in folders}
    if "private" in lower:
        return "private folder"
    if any(x.startswith(("_", ".")) for x in (*folders, name)):
        return "infrastructure"
    if "templates" in lower:
        return "template"
    return "reserved name" if name.lower() in RESERVED else None


# --- The checks ----------------------------------------------------------------------

def check(files, own):
    """What keeps {path: text} from being a good copy, as a list of messages: OKF 0.3 §11.1,
    a wikilink outside code, a link or source path to a file that is not there. own holds the
    local links the notes had before; where those lead is their author's business."""
    problems = [] if "index.md" in files else ["index.md: missing"]
    for rel, text in sorted(files.items()):
        name = rel.rsplit("/", 1)[-1]
        try:
            header = read_header(text)
        except HeaderError as e:
            problems.append(f"{rel}: header: {e}")
            continue
        if header and header.data is None:
            problems.append(f"{rel}: header: empty")
            continue
        body = text[header.body:] if header else text
        breach = None
        if name == "index.md":
            breach = index_breach(rel, header, body)
        elif name.lower() in RESERVED:
            breach = "the name is reserved"
        if breach:
            problems.append(f"{rel}: {breach}")
        problems += [f"{rel}: wikilink left: {body[m.start():m.end()]}" for m in wikilinks(body)]
        written = Counter(local_links(body)) - Counter(own.get(rel, ()))
        problems += [f"{rel}: the link {t} leads nowhere" for t in written if not link_goal(rel, t, files)]
        for entry in listed(header.data.get("sources")) if header else []:
            resource = entry.get("resource") if isinstance(entry, dict) else None
            if not resource:
                problems.append(f"{rel}: a source has no resource")
            elif str(resource).startswith("/") and not link_goal(rel, str(resource), files):
                problems.append(f"{rel}: the source {resource} leads nowhere")
    return problems


def index_breach(rel, header, body):
    """How an index.md breaks the layout of §8, or None."""
    if rel != "index.md" and header:
        return "only the index.md at the top has a header"
    if rel == "index.md" and (not header or header.data.get("okf_version") != "0.3"):
        return 'okf_version: "0.3" is missing'
    entries = None      # of the current section
    for line in filter(str.strip, body.splitlines()):
        if re.match(r"#{1,6} \S", line):
            if entries == 0:
                break
            entries = 0
        elif entries is None:
            return "text before the first heading"
        elif re.match(r"\* \[.+\]\(\S+\)", line):
            entries += 1
    return None if entries else "a heading without entries"


# --- Writing -------------------------------------------------------------------------

def today():
    return dt.date.today().isoformat()


def free_name(path):
    """The path itself or, when it is taken, the path with -2, -3 …"""
    n, candidate = 1, path
    while os.path.lexists(candidate):
        n += 1
        candidate = path.with_name(f"{path.name}-{n}")
    return candidate


def target_folder(root, out):
    """The folder to write, or Refused."""
    if out is None:
        return free_name(root.parent / f"{root.name}-okf-{today()}")
    out = Path(out)
    real = out.resolve()
    for base in (root, (root / "content").resolve()):
        if real == base or base in real.parents:
            raise Refused(f"{real} is inside the base {root}: every note would be in it twice. "
                          "Name a folder outside it.")
    if os.path.lexists(out):
        raise Refused(f"{real} exists already. A free name: {free_name(real)}")
    if not real.parent.is_dir():
        raise Refused(f"the folder {real.parent} does not exist.")
    return real


def write_files(folder, files):
    for rel, text in files.items():
        path = folder / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def read_files(folder):
    found = {}
    for here, _, names in os.walk(folder):
        for name in names:
            path = Path(here) / name
            found[path.relative_to(folder).as_posix()] = path.read_bytes().decode("utf-8", "replace")
    return found


def patiently(action, *args):
    """Windows refuses to rename or delete a folder while a virus scanner or an indexer has a
    file of it open, which is over in a moment."""
    for _ in range(10):
        try:
            return action(*args)
        except PermissionError:
            time.sleep(0.2)
    return action(*args)


def move(folder, out):
    if os.path.lexists(out):
        raise FileExistsError(f"{out} appeared during the export")
    patiently(os.rename, folder, out)


def export(files, own, out):
    """(problems, files read back). Write the copy, check it and give it its name; whatever
    goes wrong, the temporary folder is gone afterwards or LeftBehind names it."""
    folder = Path(tempfile.mkdtemp(prefix=out.name + "-", suffix=".unfinished", dir=out.parent))
    try:
        write_files(folder, files)
        found = read_files(folder)
        problems = [f"{rel}: not what was written" for rel in sorted(files.keys() | found.keys())
                    if files.get(rel) != found.get(rel)] + check(found, own)
        if not problems:
            move(folder, out)
        return problems, found
    finally:
        stopped_by = sys.exc_info()[1]
        if os.path.lexists(folder):
            try:
                patiently(shutil.rmtree, folder)
            except BaseException as e:      # a second Ctrl+C too: the folder has to be named
                raise LeftBehind(f"could not remove the unfinished copy: {folder} "
                                 f"({e or type(e).__name__})") from stopped_by


# --- Command line --------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):       # argparse exits with 2, which here means a failed check
        self.print_usage(sys.stderr)
        self.exit(1, f"okf_export: {message}\n")


def run(args):
    if args.public:
        raise Refused("--public does not work with --okf. This version has no privacy layer for "
                      "OKF: titles, names and file names would leave with the copy. "
                      "`/b:export --public` without --okf still makes a redacted zip.")
    root = Path(args.root).resolve()
    if not (root / "content").is_dir():
        raise Refused(f"no content/ in {root}. Run it from the top of the base, or pass --root.")
    out = target_folder(root, args.out)
    title = args.title or root.name
    files, own, report = convert(root, args.folders, title)
    if args.preview:
        problems, found = check(files, own), files
    else:
        problems, found = export(files, own, out)
    notes = {rel: text for rel, text in found.items() if is_note(rel)}
    if not problems:
        report["readable_links"]["after"] = note_links(notes, set(found))
    report = {"mode": "preview" if args.preview else "export", "title": title, "target": str(out),
              **report, "problems": problems}
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 2 if problems else 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = Parser(prog="okf_export.py", description=__doc__,
                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*", metavar="FOLDER", help="folder below content/ (default: all)")
    ap.add_argument("--root", default=".", help="the folder that holds content/")
    ap.add_argument("--preview", action="store_true", help="write nothing, print the report")
    ap.add_argument("--out", help="the folder to create")
    ap.add_argument("--title", help="title of the copy")
    ap.add_argument("--public", action="store_true", help="refused, with the reason")
    args = ap.parse_args(argv)
    try:
        return run(args)
    except Refused as e:
        print(f"okf_export: {e}", file=sys.stderr)
        return 1
    except LeftBehind as e:
        cause = e.__cause__
        why = f"{type(cause).__name__} {cause}".strip() if cause else "a check failed"
        print(f"okf_export: {e}\nThe export had stopped because of: {why}", file=sys.stderr)
        return 3
    except OSError as e:
        print(f"okf_export: {e}. There is no copy.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("okf_export: interrupted. There is no copy.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
