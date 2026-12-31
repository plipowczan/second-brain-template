#!/usr/bin/env python3
"""Vault health scanner. Walks content/ topic folders, parses frontmatter, reports
issues. The allowed types and their `required` fields (schema_violation) come from
note_types.py: the declaration in schema.yml (`format: 2`), or, without one, the 0.5.1
sources: the keys of schema.yml, else DEFAULT_TYPES, plus the types the owner chose at
onboarding (`NOTE_TYPES` of .kb-onboard.json) without required fields. With a
declaration, a note outside its type's folders is listed (outside_type_folder), and an
unknown type names the closest declared one. A schema.yml that is not valid YAML is an
error (exit 2), so the pre-commit hook blocks.

Five classes follow the Open Knowledge Format (OKF 0.3), so that other tools can read
the notes: frontmatter PyYAML cannot load (invalid_yaml), a key written twice
(duplicate_key), a `---` line that other readers take for an end of the frontmatter and
lint does not, or the other way round (frontmatter_end), a value that holds itself through
an alias (alias_loop), and an index.md or log.md without the layout OKF reserves the name
for (reserved_name). An index.md or log.md that has the layout is not checked as a note.
Without PyYAML the first four cannot be checked, and `not_checked` names them.

A note that is not UTF-8 (unreadable) is in no other class: nothing in it can be checked.

The classes named in WARNINGS (also printed as the report's `warnings` list) are
advisory: a `_raw/` source path that does not exist, contradiction callouts left for the
owner to resolve, and notes outside their type's folders. They never block a commit."""
import os
import re
import sys
import json
from datetime import date

ROOT = "content"
EXCLUDE_TOP = {"_raw", "_indexes", "_outputs", "_graveyard", "templates", "ATTACHMENTS", ".obsidian"}
# Non-note markdown files at the content root (meta docs + unrendered templates).
EXCLUDE_FILES = {"WRITING_STYLE.md", "WRITING_STYLE_ANALYSIS.md", "_index.md"}
DEFAULT_TYPES = {"basic-note", "book-note", "knowledge-note", "tool",
                 "compiled-note", "answer-note", "quote", "quote-note", "dailyjournal"}
TODAY = date.today()
ONBOARD_FILE = ".kb-onboard.json"
WARNINGS = ["missing_source_file", "contradiction", "outside_type_folder"]
CONTRADICTION = re.compile(r'^\s*>\s*\[!contradiction\]', re.I)
FENCE = re.compile(r'^\s*(`{3,}|~{3,})(.*)$')
KEY = re.compile(r'''^["']?([A-Za-z0-9_-]+)["']?:\s*(.*)$''')
YAML_CLASSES = ["invalid_yaml", "duplicate_key", "frontmatter_end", "alias_loop"]
OPENING_END = "the first line of the file is not exactly ---"
INDENTED_END = "an indented --- outside a | or > or quoted value"
CLOSING_END = "the closing line is not exactly ---"
# File names OKF reserves for a folder's list of contents and its history of changes. The
# template's own _outputs/log.md is a table, not an OKF log, and needs no exception here:
# the scan never enters _outputs/ (EXCLUDE_TOP), which holds no notes.
RESERVED = ("index", "log")
ONE_VALUE = ("type", "title", "date", "agent-reviewed")
HEADING = re.compile(r'^ {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$')
LIST_ITEM = re.compile(r'^\s*[-*+]\s+\S')
LINK_ITEM = re.compile(r'^\s*[-*+]\s+\[[^\]]+\]\([^)]+\)')
ISO_DAY = re.compile(r'\d{4}-\d{2}-\d{2}')


def split_fm(text):
    """(block, body), or None without frontmatter. The block starts right after the opening
    `---`, on that line, so line n of the block is line n of the file."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    return text[3:end], text[end + 4:]


def parse_fm(text):
    split = split_fm(text)
    if split is None:
        return None, text
    fm_raw, body = split[0].strip(), split[1]
    fm = {}
    last_key = None
    lines = fm_raw.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            # YAML ignores blank and comment lines, so they do not end a block list. After
            # a scalar value they end the key as before, so no scalar turns into a list.
            cur = fm.get(last_key) if last_key is not None else None
            if not (isinstance(cur, list) or (cur is not None and not _strip_comment(cur))):
                last_key = None
            continue
        item = re.match(r'^(\s*)-\s+(.*)$', line)
        if item and last_key is not None:
            cur = fm.get(last_key, "")
            # Block-style YAML list item: `tags:` followed by `  - book`, or by `- book`
            # without indentation (valid YAML, and what PyYAML's dump writes). An
            # unindented item belongs to the key only when that key has no value yet.
            if item.group(1) or isinstance(cur, list) or not _strip_comment(cur):
                if not isinstance(cur, list):
                    cur = [] if not _strip_comment(cur or "") else [cur]
                    fm[last_key] = cur
                cur.append(item.group(2).strip())
                continue
        m = KEY.match(line)
        if m:
            fm[m.group(1)] = m.group(2).strip()
            last_key = m.group(1)
            joined, used = _flow_continuation(m.group(2), lines[i:])
            if used:
                fm[m.group(1)] = joined
                i += used
        else:
            last_key = None
    return fm, body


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


def too_many_repeats(block):
    """The line of the frontmatter block, 1-based, at which its aliases repeat too much, or
    None, also when the block does not compose. The nodes come from PyYAML's own loader:
    that of yaml_defects makes a value of its own for every alias of a text."""
    import yaml
    if "&" not in block or "*" not in block:     # no alias
        return None
    try:
        key = repeated_too_often(yaml.compose(block, Loader=yaml.SafeLoader))
    except Exception:     # yaml_defects names it
        return None
    return None if key is None else key.start_mark.line + 1


def _as_text(value):
    """One loaded value as text. A nested list or mapping, or a number too long to print, is
    `[...]`: aliases let a few short lines stand for gigabytes once written out."""
    if value is None:
        return ""
    try:
        return "[...]" if isinstance(value, (list, tuple, dict, set)) else str(value)
    except ValueError:
        return "[...]"


def complete_fm(fm, text):
    """Give fm, parse_fm's reading, what it cannot see but a loaded header has, such as the
    keys of `{type: tool, title: N}` or a value on the line after its key: a note is never
    told it lacks a field it carries. The type is always the loaded one, so an empty
    placeholder such as `type: # TODO` is a missing type.
    A field that holds one value comes out as text even when the header gives it a list."""
    try:
        import yaml
        block = split_fm(text)[0]
        data = None if too_many_repeats(block) else yaml.safe_load(block)
    except Exception:     # no PyYAML, or a header that does not load (yaml_defects names it)
        data = None
    for key, value in (data.items() if isinstance(data, dict) else ()):
        if key == "type" or isinstance(key, str) and not fm.get(key):
            fm[key] = ([_as_text(v) for v in value] if isinstance(value, list)
                       else _as_text(value))
    for key in ONE_VALUE:
        if isinstance(fm.get(key), list):
            fm[key] = f"[{', '.join(fm[key])}]"


def _flow_continuation(value, rest):
    """A flow list that spans lines (`sources: [` ... `]`): return the list joined onto
    one line, comments removed, and the number of following lines it took. Return
    (None, 0) when the value opens no list, or when the list does not close before the
    next unindented key, so a stray `[` never swallows the keys after it."""
    parts = [_strip_comment(value)]
    if not parts[0].startswith("[") or _flow_depth(parts[0]) <= 0:
        return None, 0
    for n, line in enumerate(rest, 1):
        if re.match(r'''^["']?[A-Za-z0-9_-]+["']?:(\s|$)''', line):
            return None, 0
        parts.append(_strip_comment(line))
        joined = " ".join(p for p in parts if p)
        if _flow_depth(joined) <= 0:
            return joined, n
    return None, 0


def _flow_depth(raw):
    """Open `[` minus closing `]`, outside quoted strings."""
    depth = 0
    for _, ch in _unquoted(raw):
        depth += (ch == "[") - (ch == "]")
    return depth


def yaml_defects(text):
    """What PyYAML finds wrong with a note's frontmatter, as {class: [detail]}, or None
    when PyYAML is missing. parse_fm above is lenient on purpose, so it reads past both
    defects; build_indexes.py loads the header with PyYAML, as other tools do, and loses
    all of it, or one of the two values."""
    try:
        import yaml
    except ImportError:
        return None

    class Loader(yaml.SafeLoader):
        """An alias (`*k`) composes to the node it points at; keep the line it stands on."""
        def compose_node(self, parent, index):
            at = self.peek_event().start_mark if self.check_event(yaml.AliasEvent) else None
            node = super().compose_node(parent, index)
            if at is None or not isinstance(node, yaml.ScalarNode):
                return node
            return yaml.ScalarNode(node.tag, node.value, at, node.end_mark, node.style)

    out = {k: [] for k in YAML_CLASSES}
    split = split_fm(text)
    if split is None:
        return out
    def failed(e):
        mark = getattr(e, "problem_mark", None) or getattr(e, "context_mark", None)
        line = f"line={mark.line + 1}, " if mark else ""
        problem = getattr(e, "problem", None) or (str(e).splitlines() or [""])[0]
        if not isinstance(e, (yaml.YAMLError, ValueError)):     # KeyError says only "'maybe'"
            problem = f"{type(e).__name__}: {problem}"
        out["invalid_yaml"].append(f"{line}problem={problem}")

    try:
        root = yaml.compose(split[0], Loader=Loader)
    except Exception as e:     # RecursionError too: one note must not end the scan
        failed(e)
        out["frontmatter_end"] = frontmatter_ends(text, None)
        return out
    out["frontmatter_end"] = frontmatter_ends(text, root)
    loop, at = alias_loop(root), too_many_repeats(split[0])
    if loop is not None:     # the finding to fix first, as the export has it
        out["alias_loop"].append(f"line={loop.start_mark.line + 1}")
    elif at:
        out["invalid_yaml"].append(f"line={at}, problem=aliases that repeat more than "
                                   f"{MAX_REPEATED} values")
    try:
        if not at:
            yaml.safe_load(split[0])     # refuses {{date}} as a key and an impossible date
    except Exception as e:     # a value that does not fit its !!tag raises KeyError and the like
        failed(e)
    if root is None:     # an empty block: the missing_* classes name it
        return out
    if not isinstance(root, yaml.MappingNode):
        out["invalid_yaml"] = out["invalid_yaml"] or ["problem=not a list of `key: value` lines"]
        return out
    loader = yaml.SafeLoader("")

    def loaded(key):
        """The key as a loaded header holds it: `yes` and `true` are one key there."""
        try:
            value = loader.construct_object(key)
            hash(value)
            return value
        except Exception:     # `<<` and `=` are instructions; others do not fit their !!tag
            return key.tag, key.value

    todo, seen = [root], set()
    while todo:
        node = todo.pop(0)
        if id(node) in seen or isinstance(node, yaml.ScalarNode):
            continue     # an anchor can make a header refer to itself
        seen.add(id(node))
        if isinstance(node, yaml.SequenceNode):
            todo.extend(node.value)
            continue
        lines = {}
        for key, value in node.value:
            todo.append(value)
            if isinstance(key, yaml.ScalarNode):
                lines.setdefault(loaded(key), []).append((key.value, key.start_mark.line + 1))
        out["duplicate_key"].extend(
            f"key={'|'.join(dict.fromkeys(name for name, _ in at))}, "
            f"lines={'|'.join(str(line) for _, line in at)}"
            for at in lines.values() if len(at) > 1)
    return out


def frontmatter_ends(text, root):
    """The `---` lines that other readers take for an end of the frontmatter and lint does
    not, or the other way round, as `line=N, problem=…` details. The rules are those by
    which brain-export's okf_export.read_header reads a header (OKF 0.3 §4), so that every
    note the export keeps at home for one of its ends is named here; a test runs both on the
    same headers.
    - The first line, when it is not exactly `---` (`--- `, `----`, `--- # c`): a reader that
      follows OKF sees no frontmatter, so the note loses its type and marks. Lint reads on
      as before.
    - An indented `---`, a line that is `---` once white space is stripped, outside a block
      scalar (| or >) or a quoted value: most likely an end typed with a space in front.
      YAML, and with it build_indexes.py, reads it as part of the value above it.
      root is the composed YAML, or None when it did not compose: invalid_yaml names that.
    - The line split_fm ends at, when it is not exactly `---` (`--- `, `----`): a reader
      that follows OKF reads on. Lint still ends there, so no other finding changes. The
      line break, LF or CRLF, is not part of the line."""
    block = split_fm(text)[0].split("\n")     # line n of the block is line n of the file
    out = []
    if block[0].removesuffix("\r"):     # what follows the `---` the file starts with
        out.append(f"line=1, problem={OPENING_END}")
    if root is not None:
        out += [f"line={number}, problem={INDENTED_END}"
                for number, line in enumerate(block[1:], 2)
                if line.strip() == "---" and not in_written_value(root, number - 1)]
    if text.split("\n")[len(block)].removesuffix("\r") != "---":
        out.append(f"line={len(block) + 1}, problem={CLOSING_END}")
    return out


def in_written_value(root, line):
    """Whether a line of the YAML (0-based) lies inside a block scalar (| or >) or a quoted
    one: the test of okf_export.in_written_value, walked without recursion, so that a
    deeply nested header cannot end the scan."""
    import yaml
    todo, seen = [root], set()
    while todo:
        node = todo.pop()
        if node is None or id(node) in seen:
            continue     # an anchor can make a header refer to itself
        seen.add(id(node))
        if isinstance(node, yaml.ScalarNode):
            end = node.end_mark
            if (node.style in ("|", ">", '"', "'") and node.start_mark.line < line
                    and (line < end.line or line == end.line and end.column > 0)):
                return True
            continue
        todo.extend(node.value if isinstance(node, yaml.SequenceNode) else
                    [x for pair in node.value for x in pair])
    return False


def alias_loop(root):
    """The first list or mapping of the composed YAML that holds itself through an alias, as
    `a: &x [*x]` does, or None. PyYAML loads such a header, but brain-export's okf_export
    refuses it, because the value cannot be written out again. The test is its in_itself,
    in the same order (depth first, a key before its value), walked without recursion so
    that a deeply nested header cannot end the scan. A value is a loop only when the walk
    meets it again while still inside it: an alias that repeats a value elsewhere is not."""
    import yaml

    def children(node):
        return iter(node.value if isinstance(node, yaml.SequenceNode) else
                    [x for pair in node.value for x in pair])

    if root is None or isinstance(root, yaml.ScalarNode):
        return None
    inside, done, path = {id(root)}, set(), [(root, children(root))]
    while path:
        node, rest = path[-1]
        child = next(rest, None)
        if child is None:     # every child of node walked
            path.pop()
            inside.discard(id(node))
            done.add(id(node))
        elif id(child) in inside:
            return child
        elif not isinstance(child, yaml.ScalarNode) and id(child) not in done:
            inside.add(id(child))
            path.append((child, children(child)))
    return None


def get_date(fm):
    return _as_date(fm.get("date", ""))


def _as_date(text):
    """The first YYYY-MM-DD in text, or None when there is none or no such day exists."""
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def load_schema(path="schema.yml"):
    """Return {type: {required: [...]}} from schema.yml, or {} if absent/unloadable."""
    try:
        import yaml
    except ImportError:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}
    return data.get("types", {}) or {}


def load_onboard_types(path=ONBOARD_FILE):
    """The note types chosen at onboarding: `NOTE_TYPES` of .kb-onboard.json, a string
    such as `basic-note | knowledge-note | recipe-note` (a JSON list of strings is read
    too). An empty set when the file is missing, unreadable or not in that shape."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return set()
    raw = data.get("NOTE_TYPES") if isinstance(data, dict) else None
    if isinstance(raw, str):
        items = raw.split("|")
    elif isinstance(raw, list):
        items = [i for i in raw if isinstance(i, str)]
    else:
        return set()
    return {t for t in (i.strip().strip("`").strip() for i in items) if t}


def schema_violations(fm, ntype, schema):
    """List required fields missing/empty for this note's type; [] if type unknown."""
    spec = schema.get(ntype)
    if not spec:
        return []
    return [field for field in spec.get("required", []) if not fm.get(field)]


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        inner = value[1:-1]
        return inner.replace("''", "'") if value[0] == "'" else inner
    return value


def _unquoted(raw):
    """Yield (index, char) for each character of a YAML scalar or flow list that is not
    inside a quoted string. A quote opens a string only where a scalar starts (at the
    beginning, or after `[` or `,`), so the apostrophe in `Bob's call` stays literal."""
    quote, at_start, i = None, True, 0
    while i < len(raw):
        ch = raw[i]
        if quote:
            if quote == '"' and ch == "\\":
                i += 2
                continue
            if ch == quote:
                if quote == "'" and raw[i + 1:i + 2] == "'":
                    i += 2
                    continue
                quote = None
        elif at_start and ch in "\"'":
            quote, at_start = ch, False
        else:
            yield i, ch
            if ch in "[,":
                at_start = True
            elif not ch.isspace():
                at_start = False
        i += 1


def _strip_comment(raw):
    """Drop a trailing YAML comment: a `#` at the start or after whitespace, outside a
    quoted string. `https://x.io/a#b` keeps its fragment."""
    for i, ch in _unquoted(raw):
        if ch == "#" and (i == 0 or raw[i - 1].isspace()):
            return raw[:i].strip()
    return raw.strip()


def _flow_items(raw):
    """Items of a flow-style YAML list (`["a", "b"]`); a plain scalar is one item."""
    raw = raw.strip()
    if not (raw.startswith("[") and raw.endswith("]")):
        return [raw]
    inner = raw[1:-1]
    items, last = [], 0
    for i, ch in _unquoted(inner):
        if ch == ",":
            items.append(inner[last:i])
            last = i + 1
    items.append(inner[last:])
    return [i.strip() for i in items if i.strip()]


def source_values(fm):
    """Values of `source` and `sources`, written as a scalar, a block list or a flow list,
    with trailing YAML comments removed."""
    out = []
    for key in ("source", "sources"):
        val = fm.get(key)
        if not val:
            continue
        if isinstance(val, list):
            items = [_strip_comment(i) for i in val]
        else:
            items = _flow_items(_strip_comment(val))
        out.extend(v for v in (_unquote(i) for i in items) if v)
    return out


def missing_sources(fm, root, processed_cache):
    """One detail string per `_raw/` source path that does not exist under root. URLs,
    wikilinks and free-text sources are not paths and are skipped. For a missing
    `_raw/inbox/<name>`, archived copies `_raw/processed/*_<name>` are offered as the fix,
    together with `*_<stem>-<n>.<ext>`, the name ingest gives an archive whose name is
    taken: such a file means a second `<name>` went through the inbox."""
    out = []
    for value in source_values(fm):
        norm = value.replace("\\", "/")
        prefix = "content/" if norm.startswith("content/") else ""
        rel = norm[len(prefix):]
        if not rel.startswith("_raw/"):
            continue
        if os.path.exists(os.path.join(root, *rel.split("/"))):
            continue
        detail = f"source={value}"
        if rel.startswith("_raw/inbox/"):
            if "names" not in processed_cache:
                proc = os.path.join(root, "_raw", "processed")
                processed_cache["names"] = sorted(
                    f for f in os.listdir(proc)
                    if os.path.isfile(os.path.join(proc, f))) if os.path.isdir(proc) else []
            name = rel.rsplit("/", 1)[1]
            stem, ext = os.path.splitext(name)
            copy = re.compile(r'_' + re.escape(stem) + r'(-\d+)?' + re.escape(ext) + r'$')
            found = [f"{prefix}_raw/processed/{f}" for f in processed_cache["names"]
                     if copy.search(f)]
            if len(found) == 1:
                detail += f", fix={found[0]}"
            elif found:
                detail += ", candidates=" + "|".join(found)
        out.append(detail)
    return out


def unfenced_lines(body):
    """The lines of body outside fenced code blocks. As in CommonMark, a fence closes only
    on a line of the same character, at least as long as the opening run and with nothing
    after it, so a ```` block can show ``` examples."""
    fence = None
    for line in body.splitlines():
        m = FENCE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                continue
            yield line
        elif (m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence)
              and not m.group(2).strip()):
            fence = None


def contradiction_count(body):
    """Number of `> [!contradiction]` callouts, ignoring fenced code blocks."""
    return sum(1 for line in unfenced_lines(body) if CONTRADICTION.match(line))


def _is_day(text):
    try:
        return bool(ISO_DAY.fullmatch(text) and date.fromisoformat(text))
    except ValueError:
        return False


def layout_breach(name, at_root, has_fm, body):
    """How an index.md or log.md breaches the layout OKF 0.3 gives it (§8 and §9), or None.
    Only clear breaches count: prose next to the entries is accepted."""
    if has_fm and not (name == "index" and at_root):
        return "has frontmatter"
    if name == "index":
        heading = False
        for line in unfenced_lines(body):
            heading = heading or bool(HEADING.match(line))
            if heading and LINK_ITEM.match(line):
                return None
        return "no list of [title](path) links under a heading"
    days, entries, in_day = [], 0, False
    for line in unfenced_lines(body):
        m = HEADING.match(line)
        if m and len(m.group(1)) == 2:
            if not _is_day(m.group(2)):
                return "heading is not a YYYY-MM-DD date"
            days.append(m.group(2))
            in_day = True
        elif m and len(m.group(1)) == 1:
            in_day = False
        elif in_day and LIST_ITEM.match(line):
            entries += 1
    if not days:
        return "no `## YYYY-MM-DD` heading"
    if days != sorted(days, reverse=True):
        return "newest date is not first"
    return None if entries else "no list entry under a date"


def not_utf8_line(path):
    """The line of the first byte of the file that is not UTF-8. A file in UTF-16, as some
    Windows programs write, breaks off at its first byte, one in a code page such as cp1250 at
    its first letter outside ASCII."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as e:
        data = data[:e.start]
    return len((data + b"x").splitlines())


def iter_notes(root=ROOT):
    """Every note lint checks under root, as {path, name, fm, body, has_fm, raw, unreadable}.
    unreadable is None, or for a note that is not UTF-8 what is wrong and where: such a note
    has no fm, body or raw."""
    for dirpath, dirnames, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        if rel != ".":
            top = rel.split(os.sep)[0]
            if top in EXCLUDE_TOP or top.startswith("."):
                dirnames[:] = []
                continue
        for fn in filenames:
            if not fn.endswith(".md"):
                continue
            if fn.endswith(".template.md") or fn in EXCLUDE_FILES:
                continue
            # Underscore prefix means infrastructure, not a note -- the same rule that
            # skips _raw/, _indexes/ etc. above, and the one build_indexes.py applies
            # to loose files, so a config file like content/_privacy.md is not linted
            # as a note without frontmatter.
            if fn.startswith("_"):
                continue
            path = os.path.join(dirpath, fn)
            text, unreadable = "", None
            try:
                with open(path, encoding="utf-8") as f:
                    text = f.read()
            except UnicodeDecodeError:
                unreadable = f"line={not_utf8_line(path)}, problem=not UTF-8"
            fm, body = parse_fm(text)
            if fm is not None:
                complete_fm(fm, text)
            yield {"path": path.replace("\\", "/"), "name": fn[:-3], "fm": fm or {},
                   "body": body, "has_fm": fm is not None, "raw": text,
                   "unreadable": unreadable}


def scan(root=ROOT, schema=None, extra_types=None, types=None):
    """Scan the notes under root. schema is {type: {required: [...]}}; extra_types are
    further allowed types without required fields. types is note_types.load()'s result:
    with a declaration it adds placement findings and the closest type of an unknown
    one, and its source and problems are reported."""
    schema = schema or {}
    allowed = (set(schema) if schema else set(DEFAULT_TYPES)) | set(extra_types or ())
    if types:
        import note_types
    notes = list(iter_notes(root))

    keys = ["missing_frontmatter", "missing_title", "missing_date", "missing_tags",
            "missing_type", "missing_summary", "bad_type", "stub", "todo", "stale",
            "title_filename_mismatch", "schema_violation", "reserved_name", "unreadable"
            ] + YAML_CLASSES + WARNINGS
    issues = {k: [] for k in keys}
    processed_cache = {}

    for n in notes:
        fm, p, body = n["fm"], n["path"], n["body"]
        if n["unreadable"]:
            issues["unreadable"].append(f"{p} ({n['unreadable']})")
            continue
        for key, details in (yaml_defects(n["raw"]) or {}).items():
            issues[key].extend(f"{p} ({detail})" for detail in details)
        if n["name"] in RESERVED:
            at_root = os.path.dirname(p) == os.fspath(root).replace("\\", "/").rstrip("/")
            breach = layout_breach(n["name"], at_root, n["has_fm"], body)
            if breach is None:
                continue
            issues["reserved_name"].append(f"{p} (layout={breach})")
        markers = contradiction_count(body)
        if markers:
            issues["contradiction"].append(
                f"{p} ({markers} marker{'' if markers == 1 else 's'})")
        if not n["has_fm"]:
            issues["missing_frontmatter"].append(p)
            continue
        if not fm.get("title"):
            issues["missing_title"].append(p)
        if not fm.get("date"):
            issues["missing_date"].append(p)
        if not fm.get("tags") or fm.get("tags") in ("[]", "[ ]"):
            issues["missing_tags"].append(p)
        t = fm.get("type", "")
        if not t:
            issues["missing_type"].append(p)
        elif t not in allowed:
            near = note_types.closest(types, t, p, root) if types else None
            issues["bad_type"].append(f"{p} (type={t}, closest={near})" if near
                                      else f"{p} (type={t})")
        elif types:
            place = note_types.placement(types, t, p, root)
            if place:
                issues["outside_type_folder"].append(place)
        if not fm.get("summary"):
            issues["missing_summary"].append(p)
        clean = re.sub(r'^#.*$', '', body, flags=re.M)
        clean = re.sub(r'Template:.*$', '', clean, flags=re.M)
        clean = re.sub(r'#todo\S*', '', clean)
        if len(clean.strip()) < 200:
            issues["stub"].append(f"{p} ({len(clean.strip())} chars)")
        todos = re.findall(r'#todo\S*', n["raw"])
        if todos:
            issues["todo"].append(f"{p} ({', '.join(sorted(set(todos)))})")
        d = get_date(fm)
        revd = _as_date(fm.get("agent-reviewed", ""))
        if d and (TODAY - d).days > 365:
            if not revd or (TODAY - revd).days > 365:
                issues["stale"].append(f"{p} (date={d})")
        ftitle = fm.get("title", "").strip().strip('"')
        if ftitle and ftitle != n["name"]:
            issues["title_filename_mismatch"].append(f'{p} (title="{ftitle}")')
        if schema and t:
            missing = schema_violations(fm, t, schema)
            if missing:
                issues["schema_violation"].append(f"{p} (type={t} missing={','.join(missing)})")
        for detail in missing_sources(fm, root, processed_cache):
            issues["missing_source_file"].append(f"{p} ({detail})")

    return {"total": len(notes), "issues": issues,
            "counts": {k: len(v) for k, v in issues.items()},
            "warnings": list(WARNINGS),
            "not_checked": [] if yaml_defects("") is not None else list(YAML_CLASSES),
            "types": {"source": types["source"] if types else None,
                      "problems": list(types["problems"]) if types else []}}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # avoid cp1252 crash on non-Latin content
    import note_types
    try:
        types = note_types.load(".")
    except note_types.DeclarationError as e:
        print(f"lint_scan: {e}", file=sys.stderr)
        return 2
    schema, extra = note_types.lint_inputs(types)
    result = scan(ROOT, schema, extra, types)
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
