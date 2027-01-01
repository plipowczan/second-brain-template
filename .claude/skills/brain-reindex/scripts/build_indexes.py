"""Full rebuild of the three vault indexes from all notes under content/.

Deterministic: parses frontmatter + wikilinks from every .md note (excluding
_raw, _indexes, _outputs, _graveyard, templates, .obsidian) and regenerates
vault-map.md, catalog.md, graph.md per CLAUDE.md "Navigation Protocol".
"""
from __future__ import annotations

import os
import posixpath
import re
import sys
import datetime
from collections import Counter, defaultdict

import yaml

CONTENT = "content"
EXCLUDE = {"_raw", "_indexes", "_outputs", "_graveyard", "templates", ".obsidian"}
# Non-note markdown files at the content root (meta docs + unrendered templates).
EXCLUDE_FILES = {"WRITING_STYLE.md", "WRITING_STYLE_ANALYSIS.md", "_index.md"}
# Folders directly below content/ whose files are no notes, and so are the hidden ones. Not
# _graveyard/: a retired note is one. As in refactor.py, lint_links.py and okf_export.py.
FILE_FOLDERS = {"_raw", "_indexes", "_outputs", "templates", ".obsidian", "ATTACHMENTS"}
WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")
# UTC, as the Z says: local time with a Z put every `updated:` hours off outside UTC.
NOW = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rel(path: str) -> str:
    return os.path.relpath(path, CONTENT).replace("\\", "/")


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


def parse_frontmatter(text: str):
    """Return (meta_dict, body). meta is {} if no frontmatter.

    The frontmatter is the block /b:lint takes (brain-lint's lint_scan.split_fm): the file
    starts with `---`, and the block ends at the next line that starts with `---`. An
    indented `---` is a line of a YAML value, such as a `|` block, so it does not end the
    block. A block whose aliases repeat too much counts as one that does not load. Every
    note whose header is lost here is a note lint names: as missing frontmatter, or as
    frontmatter that does not load. test_build_indexes.py runs both on the same headers.
    The body is the text after the closing line."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    fm_text = text[3:end]
    after = text.find("\n", end + 1)
    body = "" if after == -1 else text[after + 1:]
    try:
        aliases = "&" in fm_text and "*" in fm_text
        if aliases and repeated_too_often(yaml.compose(fm_text, Loader=yaml.SafeLoader)):
            return {}, body
        meta = yaml.safe_load(fm_text) or {}
        if not isinstance(meta, dict):
            meta = {}
    except Exception:     # an impossible date is a ValueError; one note never stops the build
        meta = {}
    return meta, body


def as_text(value) -> str:
    """A value of a frontmatter as text that UTF-8 can hold. YAML gives a number, a date, true
    or a list for a value without quotes. Its escapes can write a character as two halves
    (surrogates), as JSON does for an emoji: two that belong together become the character, a
    half on its own U+FFFD. An integer too long for Python to write out is `[...]`, as in
    lint_scan.py."""
    try:
        text = str(value)
    except ValueError:
        return "[...]"
    return text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def not_utf8_line(path: str) -> int:
    """The line of the first byte of the file that is not UTF-8, as lint_scan.py names it."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as e:
        data = data[:e.start]
    return len((data + b"x").splitlines())


def first_summary_line(body: str) -> str:
    for line in body.split("\n"):
        s = line.strip()
        if not s:
            continue
        if s.startswith("#") or s.startswith("---") or s.startswith("```"):
            continue
        if s.startswith("Template:"):
            continue
        # strip markdown emphasis / wikilink brackets for readability
        s = re.sub(r"\[\[([^\]|]+)(\|[^\]]+)?\]\]", r"\1", s)
        s = s.lstrip("-*> ").strip()
        if s:
            return s
    return ""


def extract_links(body: str):
    """Ordered, de-duped wikilink targets (alias + header stripped)."""
    seen = []
    for m in WIKILINK.finditer(body):
        inner = m.group(1).replace("\\|", "|")  # Obsidian table-escaped pipe
        raw = inner.split("|")[0].split("#")[0].strip()
        if raw and raw not in seen:
            seen.append(raw)
    return seen


# ---- scan ----
if not os.path.isdir(CONTENT):
    sys.exit(f"no {CONTENT}/ in {os.getcwd()}: run this from the root of the base")
notes = []  # list of dicts
not_read = []  # (path below content/, line) of each note that is not UTF-8
for dirpath, dirnames, filenames in os.walk(CONTENT):
    parts = rel(dirpath).split("/")
    if any(p in EXCLUDE for p in parts):
        dirnames[:] = []
        continue
    for fn in filenames:
        if not fn.endswith(".md"):
            continue
        if fn.endswith(".template.md") or fn in EXCLUDE_FILES:
            continue
        # Underscore-prefixed means "infrastructure, not a note" in this vault --
        # it is how _raw/, _indexes/, _outputs/, _graveyard/ are already skipped
        # above. The same has to hold for loose files, or a config file like
        # content/_privacy.md is indexed as an untyped root "note", contradicting
        # the guarantee that file states about itself.
        if fn.startswith("_"):
            continue
        full = os.path.join(dirpath, fn)
        relpath = as_text(rel(full))     # a file name can hold half a character too
        try:
            with open(full, encoding="utf-8") as f:
                meta, body = parse_frontmatter(f.read())
        except UnicodeDecodeError:
            # Still listed, by its file name: links to it lead somewhere, and a reader of the
            # catalog sees why there is no more. Guessing the encoding could garble it.
            meta, body = {"summary": "not read: the file is not UTF-8"}, ""
            not_read.append((relpath, not_utf8_line(full)))
        relnoext = relpath[:-3]
        folder = os.path.dirname(relpath).replace("\\", "/")
        if folder == "":
            folder = "(root)"
        stem = os.path.basename(relnoext)
        title = as_text(meta.get("title") or stem).strip()
        ntype = as_text(meta.get("type") or "untyped")
        tags = meta.get("tags") or []
        if not isinstance(tags, (list, dict, set)):     # one tag, not a list of them
            tags = [tags]
        tags = [t for t in (as_text(tag).strip() for tag in tags) if t]
        date = meta.get("date")
        date = as_text(date).strip() if date is not None else ""
        summary = meta.get("summary") or first_summary_line(body)
        summary = re.sub(r"\s+", " ", as_text(summary)).strip()
        notes.append({
            "relpath": relnoext, "folder": folder, "stem": stem,
            "title": title, "type": ntype, "tags": tags, "date": date,
            "summary": summary, "links": extract_links(body),
        })

notes.sort(key=lambda n: n["relpath"].lower())
path_set = {n["relpath"] for n in notes}
stem_map = {}
for n in notes:
    stem_map.setdefault(n["stem"], n["relpath"])


def resolve(raw: str, at: str) -> str:
    """The note a link in the note `at` leads to: the one with this path, else the first one with
    its last part as the name. With `./` or `../` in front the path starts at the folder of `at`.
    A path into a folder such as templates/ names a file there and no note, so it stays as it is
    written, like the target of any link that leads to none."""
    if raw in path_set:
        return raw
    if raw.startswith(("./", "../")):
        near = posixpath.normpath(posixpath.join(posixpath.dirname(at), raw))
        if near in path_set and near.split("/")[-1] == raw.split("/")[-1]:  # not `../`, a folder
            return near
    top, *rest = re.sub(r"^(\.\.?/)+", "", raw).split("/")
    if rest and (top in FILE_FOLDERS or top.startswith(".")):
        return raw
    stem = raw.split("/")[-1]
    if stem in stem_map:
        return stem_map[stem]
    return raw


# ---- graph ----
incoming = defaultdict(list)
outgoing = {}
edge_count = 0
for n in notes:
    outs = []
    for raw in n["links"]:
        tgt = resolve(raw, n["relpath"])
        outs.append(tgt)
        edge_count += 1
        if tgt in path_set:
            incoming[tgt].append(n["relpath"])
    if outs:
        outgoing[n["relpath"]] = outs

graph_lines = [
    "---", f"updated: {NOW}", f"nodes: {len(notes)}", f"edges: {edge_count}",
    "---", "# Link Graph", "", "## Outgoing",
]
for src in sorted(outgoing, key=str.lower):
    graph_lines.append(f"{src} -> " + ", ".join(outgoing[src]))
graph_lines += ["", "## Incoming"]
for tgt in sorted(incoming, key=str.lower):
    srcs = sorted(set(incoming[tgt]), key=str.lower)
    graph_lines.append(f"{tgt} <- " + ", ".join(srcs))


# ---- catalog ----
by_folder = defaultdict(list)
for n in notes:
    by_folder[n["folder"]].append(n)


def folder_sort_key(fld):
    return (fld != "(root)", fld.lower())


cat_lines = ["---", f"updated: {NOW}", f"entries: {len(notes)}", "---", "# Note Catalog"]
for fld in sorted(by_folder, key=folder_sort_key):
    cat_lines.append("")
    cat_lines.append(f"## {fld}")
    for n in sorted(by_folder[fld], key=lambda x: x["title"].lower()):
        tags = ", ".join(n["tags"])
        links = ", ".join(n["links"]) if n["links"] else "-"
        cat_lines.append(
            f"- **{n['title']}** | {n['type']} | {n['date']} | [{tags}] | {n['summary']} | → {links}"
        )


# ---- vault-map ----
tag_counter = Counter()
for n in notes:
    tag_counter.update(n["tags"])

vm = ["---", f"updated: {NOW}", f"total_notes: {len(notes)}", "---", "# Vault Map", "",
      "## Folders", "| folder | notes | types | top-tags |", "|--------|------:|-------|----------|"]
for fld in sorted(by_folder, key=folder_sort_key):
    fnotes = by_folder[fld]
    tcount = Counter(n["type"] for n in fnotes)
    types = ", ".join(f"{t}({c})" for t, c in tcount.most_common())
    ftags = Counter()
    for n in fnotes:
        ftags.update(n["tags"])
    top = ", ".join(t for t, _ in ftags.most_common(5))
    vm.append(f"| {fld} | {len(fnotes)} | {types} | {top} |")

vm += ["", "## Tag Cloud"]
cloud = " ".join(f"{t}:{tag_counter[t]}" for t in sorted(tag_counter, key=str.lower))
vm.append(cloud)

vm += ["", "## Recent Changes"]
dated = [n for n in notes if re.match(r"\d{4}-\d{2}-\d{2}", n["date"])]

# Recent Changes is a hand-maintained CHANGE LOG ("what changed and why"), not a
# derived listing. Nothing in the frontmatter records that -- only git history and
# the agent that made the edit know it -- so a rebuild must PRESERVE an existing
# section verbatim. Regenerating it would silently overwrite curated narrative with
# "the 15 newest notes by date", which also made every scheduled kb-maintain run
# report a substantive diff and open a no-op PR.
# The derived listing below is a fallback for a vault that has no section yet.
VAULT_MAP = os.path.join(CONTENT, "_indexes", "vault-map.md")
existing_recent = ""
if os.path.exists(VAULT_MAP):
    with open(VAULT_MAP, encoding="utf-8") as f:
        m = re.search(r"^## Recent Changes\n(.*)\Z", f.read(), re.M | re.S)
    if m:
        existing_recent = m.group(1).strip("\n")

if existing_recent:
    vm.append(existing_recent)
else:
    dated.sort(key=lambda n: n["date"], reverse=True)
    for n in dated[:10]:
        snip = n["summary"][:75]
        vm.append(f"- {n['date']} {n['relpath']} ({snip})")


# ---- write ----
# Only now that all three are built: a build that stops leaves the old ones as they were.
os.makedirs(os.path.join(CONTENT, "_indexes"), exist_ok=True)
for name, lines in (("graph.md", graph_lines), ("catalog.md", cat_lines), ("vault-map.md", vm)):
    with open(os.path.join(CONTENT, "_indexes", name), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

if hasattr(sys.stdout, "reconfigure"):     # a code page may lack a letter of a file name
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
print(f"OK notes={len(notes)} edges={edge_count} "
      f"incoming_targets={len(incoming)} tags={len(tag_counter)} dated={len(dated)}")
for relpath, line in sorted(not_read):
    print(f"NOT READ {CONTENT}/{relpath}: not UTF-8 (line {line}). Only its file name is in the "
          "indexes: save the file as UTF-8 and run this again.")
