#!/usr/bin/env python3
"""The note types of this base, as `schema.yml` declares them: for each type its required
frontmatter fields, the templates a new note starts from (each with its folder inside a
topic) and further folders where its notes may live. Ingest, compile, import, lint and
onboarding read the answer here; no skill keeps a list of its own.

    python .claude/skills/brain-lint/scripts/note_types.py show
    python .claude/skills/brain-lint/scripts/note_types.py init [--write]

Run from the base root (or pass --base). `show` prints JSON: `source`, `types` and
`problems`. `init` builds a declaration from the base as it is (the types it accepts
today, their required fields, their templates, the folders where their notes already
live); it prints it, and writes it to `schema.yml` only with --write.

Where the answer comes from (`source`):
- `declaration`: `schema.yml` with `format: 2`. `NOTE_TYPES` is not read.
- `schema-format-1`: `schema.yml` without `format: 2` (the 0.5.1 shape): its types and
  required fields, plus `NOTE_TYPES` of .kb-onboard.json without fields. No folders.
- `builtin`: no `schema.yml`, or one that lists no types: the built-in list plus
  `NOTE_TYPES`, no fields, no folders.
- `builtin-no-pyyaml`: a `schema.yml` this Python cannot read (PyYAML missing): as
  `builtin`.
Placement is checked only with a declaration. A `schema.yml` that is not valid YAML is an
error that names the file and the line (exit 2)."""
import argparse
import difflib
import json
import os
import re
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint_scan  # noqa: E402

SCHEMA = "schema.yml"
TEMPLATES = os.path.join("content", "templates")
BACKUP_DIR = ".kb-upgrade-backup"
DECLARATION = "declaration"
SCHEMA_V1 = "schema-format-1"
BUILTIN = "builtin"
BUILTIN_NO_YAML = "builtin-no-pyyaml"
SPEC_KEYS = {"required", "templates", "folders"}
# The folder a note made from each template of the template release goes to. `init` pairs
# a base's templates with its folders through it; a test keeps it equal to the
# template's own schema.yml.
DEFAULT_TEMPLATE_FOLDERS = {
    "basic_notes.md": "NOTES",
    "knowledge_note_info.md": "KNOWLEDGE/INFO",
    "knowledge_note_how_to.md": "KNOWLEDGE/HOWTO",
    "tool.md": "TOOLS",
    "book.md": "BOOKS",
}
# The order the template lists its own types in; other types follow by name.
BUILTIN_ORDER = ["basic-note", "knowledge-note", "tool", "book-note", "answer-note",
                 "compiled-note"]
HEADER = """\
# The note types of this base. For each type: the fields every note of that type must
# have, the templates a new note starts from, and where its notes live inside a topic
# folder. /b:ingest, /b:compile, /b:import, /b:lint and /b:onboard read this file; no
# skill keeps a list of its own. It belongs to your base: /b:upgrade never overwrites it.
#
# required:  fields /b:lint checks; the optional pre-commit hook blocks a note without one.
# templates: files in content/templates/, each with the folder inside a topic where a
#            note made from it goes. The first template is the default.
# folders:   more folders inside a topic where notes of this type may also live.
#
# A folder covers everything below it, "." is the topic folder itself, and an empty value
# means no folder. A type with no folder at all may live anywhere, and lint never warns
# about where it is.
"""
YAML_WORDS = {"y", "n", "yes", "no", "true", "false", "on", "off", "null", "~"}


class DeclarationError(Exception):
    """schema.yml is not valid YAML."""


# --- reading ---------------------------------------------------------------------------

def read_schema(path):
    """(data, status): status is `absent`, `no-yaml` or `ok`. Invalid YAML raises
    DeclarationError naming the file and the line."""
    if not os.path.isfile(path):
        return None, "absent"
    try:
        import yaml
    except ImportError:
        return None, "no-yaml"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        return yaml.safe_load(text), "ok"
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None) or getattr(e, "context_mark", None)
        where = f", line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        problem = getattr(e, "problem", None) or str(e).splitlines()[0]
        raise DeclarationError(f"{path} is not valid YAML{where}: {problem}") from None


def norm_folder(value):
    """A folder value as written in the declaration: `None` for no folder, the folder
    with `/` separators, or raises ValueError when it is not a path inside a topic."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"{value!r} is not a folder name")
    folder = str(value).strip().replace("\\", "/")
    if not folder:
        return None
    if folder == ".":
        return "."
    while folder.startswith("./"):
        folder = folder[2:]
    folder = folder.rstrip("/")
    parts = folder.split("/")
    if (folder.startswith("/") or re.match(r"^[A-Za-z]:", folder)
            or any(p in ("", ".", "..") for p in parts)):
        raise ValueError(f"{value!r} is not a folder inside a topic")
    return folder


def _names(value, what, problems, label):
    """A list of strings from a YAML list or scalar; anything else is a problem."""
    if value is None:
        return []
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        return [str(value)]
    if isinstance(value, list):
        out = []
        for item in value:
            if isinstance(item, (str, int, float)) and not isinstance(item, bool):
                out.append(str(item))
            else:
                problems.append(f"{label}: {what} has an entry that is not a name: {item!r}")
        return out
    problems.append(f"{label}: {what} should be a list")
    return []


def _dedupe(folders):
    seen, out = set(), []
    for f in folders:
        key = f.casefold()
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def type_entry(required, templates=(), folders=()):
    """One type as `show` reports it, with its accepted folders and new-note folder."""
    templates = [{"file": f, "folder": d} for f, d in templates]
    accepted = _dedupe([t["folder"] for t in templates if t["folder"]] + list(folders))
    if templates and templates[0]["folder"]:
        new_note = templates[0]["folder"]
    else:
        new_note = folders[0] if folders else "."
    return {"required": list(required), "templates": templates, "folders": list(folders),
            "accepted": accepted, "new_note_folder": new_note,
            "default_template": templates[0]["file"] if templates else None}


def parse_declaration(data, base="."):
    """(types, problems) from the parsed YAML of a format-2 schema.yml."""
    problems = []
    raw = data.get("types")
    if not isinstance(raw, dict):
        problems.append("schema.yml: `types` should map each type to its fields, "
                        "templates and folders")
        raw = {}
    types = {}
    for name, spec in raw.items():
        name = str(name)
        if spec is None:
            spec = {}
        if not isinstance(spec, dict):
            problems.append(f"{name}: should hold required, templates and folders")
            spec = {}
        for key in spec:
            if key not in SPEC_KEYS:
                problems.append(f"{name}: unknown key `{key}` (use required, templates, "
                                "folders)")
        required = _names(spec.get("required"), "required", problems, name)
        templates = []
        raw_t = spec.get("templates")
        if isinstance(raw_t, dict):
            pairs = list(raw_t.items())
        else:
            pairs = [(f, None) for f in _names(raw_t, "templates", problems, name)]
        for file, folder in pairs:
            file = str(file)
            try:
                folder = norm_folder(folder)
            except ValueError as e:
                problems.append(f"{name}: template {file}: {e}")
                folder = None
            if not os.path.isfile(os.path.join(base, TEMPLATES, file)):
                problems.append(f"{name}: template {file} does not exist in content/templates/")
            templates.append((file, folder))
        folders = []
        for value in _names(spec.get("folders"), "folders", problems, name):
            try:
                f = norm_folder(value)
            except ValueError as e:
                problems.append(f"{name}: folders: {e}")
                continue
            if f:
                folders.append(f)
        types[name] = type_entry(required, templates, folders)
    if not types and not problems:
        problems.append("schema.yml declares no types")
    return types, problems


def _schema_v1(data, problems):
    """{type: required} from a schema.yml in the 0.5.1 shape."""
    raw = data.get("types") if isinstance(data, dict) else None
    if data is not None and not isinstance(data, dict):
        problems.append("schema.yml is not a mapping")
    if raw is None:
        return {}
    if isinstance(raw, list):
        return {str(t): [] for t in raw if isinstance(t, (str, int))}
    if not isinstance(raw, dict):
        problems.append("schema.yml: `types` should be a mapping")
        return {}
    out = {}
    for name, spec in raw.items():
        req = spec.get("required") if isinstance(spec, dict) else None
        out[str(name)] = _names(req, "required", problems, str(name))
    return out


def load(base="."):
    """The note types of the base at `base`: {source, types, problems}."""
    data, status = read_schema(os.path.join(base, SCHEMA))
    onboard = lint_scan.load_onboard_types(os.path.join(base, lint_scan.ONBOARD_FILE))
    problems = []
    if status == "ok" and isinstance(data, dict) and data.get("format") in (2, "2"):
        types, problems = parse_declaration(data, base)
        return {"source": DECLARATION, "types": types, "problems": problems}
    if status == "ok":
        v1 = _schema_v1(data, problems)
        if v1:
            types = {t: type_entry(req) for t, req in v1.items()}
            for t in sorted(onboard - set(v1)):
                types[t] = type_entry([])
            return {"source": SCHEMA_V1, "types": types, "problems": problems}
        problems.append("schema.yml lists no types, so the built-in list applies")
    source = BUILTIN_NO_YAML if status == "no-yaml" else BUILTIN
    if status == "no-yaml":
        problems.append("PyYAML is not installed, so schema.yml cannot be read and the "
                        "built-in list applies (pip install -r requirements.txt)")
    names = sorted(set(lint_scan.DEFAULT_TYPES) | onboard, key=_order)
    return {"source": source, "types": {t: type_entry([]) for t in names},
            "problems": problems}


def lint_inputs(info):
    """(schema, extra_types) for lint_scan.scan(): the same allowed types and required
    fields lint applied before declarations existed, for every source."""
    return {t: {"required": s["required"]} for t, s in info["types"].items()}, None


def _order(name):
    return (BUILTIN_ORDER.index(name), "") if name in BUILTIN_ORDER else (len(BUILTIN_ORDER), name)


# --- placement -------------------------------------------------------------------------

def note_place(path, root):
    """(topic, folder) of a note below root: folder is its path below the topic folder,
    `.` for the topic folder itself. None for a note directly under root."""
    parts = os.path.relpath(path, root).replace("\\", "/").split("/")
    if len(parts) < 2:
        return None
    return parts[0], "/".join(parts[1:-1]) or "."


def _segments(folder):
    return [s.casefold() for s in folder.split("/")]


def inside(folder, accepted):
    """True when `folder` (below a topic, `.` for the topic folder) equals or lies below
    one of `accepted`, segment by segment and case-insensitively. `.` matches only the
    topic folder itself."""
    for f in accepted:
        if f == ".":
            if folder == ".":
                return True
        elif folder != ".":
            want = _segments(f)
            if _segments(folder)[:len(want)] == want:
                return True
    return False


def placement(info, ntype, path, root):
    """The `outside_type_folder` detail for a note, or None when its place is fine or
    not checked (no declaration, a type without folders, a note outside any topic)."""
    if not info or info["source"] != DECLARATION:
        return None
    spec = info["types"].get(ntype)
    if not spec or not spec["accepted"]:
        return None
    place = note_place(path, root)
    if place is None or inside(place[1], spec["accepted"]):
        return None
    return (f"{path.replace(os.sep, '/')} (type={ntype}, folder={place[1]}, "
            f"accepted={'|'.join(spec['accepted'])})")


def _stem(name):
    """A type name without a trailing `-note`/`-notes`, which almost every type shares and
    which would make unrelated names look alike."""
    stem = re.sub(r"[-_ ]?notes?$", "", name.casefold())
    return stem or name.casefold()


def closest(info, ntype, path, root):
    """The declared type an unknown type most likely means: the closest name (compared
    without a trailing `-note`), else the one type whose accepted folder (other than the
    topic folder) holds the note."""
    if not info or info["source"] != DECLARATION or not info["types"]:
        return None
    stems = {}
    for t in info["types"]:
        stems.setdefault(_stem(t), t)
    match = difflib.get_close_matches(_stem(ntype), list(stems), n=1, cutoff=0.75)
    if match:
        return stems[match[0]]
    place = note_place(path, root)
    if place is None or place[1] == ".":
        return None
    hits = [t for t, s in info["types"].items()
            if inside(place[1], [f for f in s["accepted"] if f != "."])]
    return hits[0] if len(hits) == 1 else None


# --- init ------------------------------------------------------------------------------

class InitRefused(Exception):
    pass


def _plain(s):
    """True when s can be written unquoted and reads back as the same string."""
    if not (re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./ -]*", s) and s == s.strip()
            and "  " not in s and s.lower() not in YAML_WORDS):
        return False
    if not s[0].isdigit():
        return True
    # YAML 1.1 reads many words that start with a digit as numbers or dates (`2024`,
    # `0xFF`, `0b10`, `1.5e-3`, `2024-01-02`): plain only when PyYAML gives back s.
    try:
        import yaml
        return yaml.safe_load(s) == s
    except Exception:
        return False


def yq(s):
    """A YAML scalar for s: plain when that reads back as the same string, else quoted."""
    return s if _plain(s) else json.dumps(s, ensure_ascii=False)


def _flow(items):
    return "[" + ", ".join(yq(i) for i in items) + "]"


def render(types):
    """The text of a format-2 schema.yml for {type: {required, templates, folders}}."""
    lines = [HEADER.rstrip("\n"), "format: 2", "types:"]
    for name, spec in types.items():
        lines.append(f"  {yq(name)}:")
        lines.append(f"    required: {_flow(spec['required'])}")
        if spec["templates"]:
            lines.append("    templates:")
            for file, folder in spec["templates"]:
                lines.append(f"      {yq(file)}:" + (f" {yq(folder)}" if folder else ""))
        if spec["folders"]:
            lines.append(f"    folders: {_flow(spec['folders'])}")
    return "\n".join(lines) + "\n"


def _template_types(base):
    """[(file, type)] for the markdown files in content/templates/, sorted by the
    template release's order, then by name."""
    folder = os.path.join(base, TEMPLATES)
    out = []
    if os.path.isdir(folder):
        for fn in sorted(os.listdir(folder)):
            path = os.path.join(folder, fn)
            if not fn.endswith(".md") or not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as f:
                fm, _ = lint_scan.parse_fm(f.read())
            t = (fm or {}).get("type", "")
            out.append((fn, t.strip().strip("\"'") if isinstance(t, str) else ""))
    order = list(DEFAULT_TEMPLATE_FOLDERS)
    return sorted(out, key=lambda x: (order.index(x[0]) if x[0] in order else len(order), x[0]))


def build(base="."):
    """The declaration `init` would write for the base at `base`, and what it found:
    {types, source, notes, left_out, had_schema, new_info}."""
    info = load(base)
    if info["source"] == DECLARATION:
        raise InitRefused("schema.yml already holds a declaration (format: 2); edit it "
                          "there. Nothing was written.")
    had_schema = os.path.isfile(os.path.join(base, SCHEMA))
    if info["source"] == BUILTIN_NO_YAML:
        raise InitRefused("PyYAML is not installed, so the current schema.yml cannot be "
                          "read. Install it (pip install -r requirements.txt) and run "
                          "init again. Nothing was written.")
    root = os.path.join(base, lint_scan.ROOT)
    # Sorted, so a tie between two spellings of a folder resolves the same on every
    # file system (os.walk order differs).
    notes = sorted(lint_scan.iter_notes(root),
                   key=lambda n: _sort_key(n["path"].replace("\\", "/"))
                   ) if os.path.isdir(root) else []
    used = Counter((n["fm"].get("type") or "") for n in notes if n["has_fm"])

    if info["source"] == SCHEMA_V1:
        required = {t: s["required"] for t, s in info["types"].items()}
    else:
        onboard = lint_scan.load_onboard_types(os.path.join(base, lint_scan.ONBOARD_FILE))
        names = onboard | {t for t in lint_scan.DEFAULT_TYPES if used.get(t)}
        required = {t: [] for t in sorted(names, key=_order)}
    declared = list(required)
    if not declared:
        # A declaration without types makes every type unknown, so the hook would block
        # the base's next note; the fallback keeps the built-in list instead.
        raise InitRefused("no type to declare: schema.yml lists none, .kb-onboard.json has "
                          "no NOTE_TYPES and no note uses a built-in type. Nothing was "
                          "written; lint keeps the built-in list. To declare types, write "
                          "schema.yml by hand in the shape of the template's.")

    # Where each declared type's notes are now, by folder below the topic.
    counts, spellings = Counter(), {}
    for n in notes:
        t = n["fm"].get("type") if n["has_fm"] else None
        if t not in required:
            continue
        place = note_place(n["path"], root)
        if place is None:
            continue
        key = place[1].casefold()
        counts[(key, t)] += 1
        spellings.setdefault(key, Counter())[place[1]] += 1
    by_folder = {}
    for (key, t), c in counts.items():
        by_folder.setdefault(key, {})[t] = c
    chosen = {t: [] for t in declared}
    for key, per_type in by_folder.items():
        for t, c in per_type.items():
            others = [n for u, n in per_type.items() if u != t]
            if c >= 2 and (key == "." or c >= max(others, default=0)):
                chosen[t].append(key)
    for t, keys in chosen.items():
        outer = [k for k in keys if k != "."]
        keys[:] = sorted(
            (k for k in keys if k == "." or not any(
                o != k and _segments(k)[:len(_segments(o))] == _segments(o) for o in outer)),
            key=lambda k: (-counts[(k, t)], k))

    def spelled(key):
        return spellings[key].most_common(1)[0][0]

    templates, left_out = {t: [] for t in declared}, []
    for file, t in _template_types(base):
        if t not in required:
            left_out.append((file, t))
            continue
        keys = chosen[t]
        default = DEFAULT_TEMPLATE_FOLDERS.get(file)
        if default and default.casefold() in keys:
            folder = spelled(default.casefold())
        else:
            folder = spelled(keys[0]) if keys else None
        templates[t].append((file, folder))

    types = {}
    for t in declared:
        used_keys = {f.casefold() for _, f in templates[t] if f}
        types[t] = {"required": required[t], "templates": templates[t],
                    "folders": [spelled(k) for k in chosen[t] if k not in used_keys]}

    new_info = {"source": DECLARATION, "problems": [],
                "types": {t: type_entry(s["required"], s["templates"], s["folders"])
                          for t, s in types.items()}}
    return {"types": types, "source": info["source"], "notes": notes, "root": root,
            "left_out": left_out, "had_schema": had_schema, "new_info": new_info}


def would_warn(result):
    """The `outside_type_folder` details lint would report with the built declaration."""
    out = []
    for n in result["notes"]:
        t = n["fm"].get("type") if n["has_fm"] else None
        if not t:
            continue
        shown = "content/" + os.path.relpath(n["path"], result["root"]).replace("\\", "/")
        detail = placement(result["new_info"], t, shown, "content")
        if detail:
            out.append(detail)
    return out


PLACE = re.compile(r"^(?P<path>.+) \(type=(?P<type>[^,]+), folder=(?P<folder>[^,]+), "
                   r"accepted=(?P<accepted>[^)]*)\)$")


def group(details, root_prefix="content/"):
    """Group `outside_type_folder` details by type and folder:
    [(type, folder, accepted, [topics], [paths])], the largest group first."""
    groups = {}
    for d in details:
        m = PLACE.match(d)
        if not m:
            continue
        key = (m["type"], m["folder"].casefold())
        g = groups.setdefault(key, {"type": m["type"], "folder": m["folder"],
                                    "accepted": m["accepted"], "topics": [], "paths": []})
        rel = m["path"][len(root_prefix):] if m["path"].startswith(root_prefix) else m["path"]
        topic = rel.split("/", 1)[0]
        if topic not in g["topics"]:
            g["topics"].append(topic)
        g["paths"].append(m["path"])
    # Notes arrive in os.walk order, which differs between file systems: sort, so the
    # preview and the report read the same everywhere.
    for g in groups.values():
        g["topics"].sort(key=_sort_key)
        g["paths"].sort(key=_sort_key)
    return sorted(groups.values(), key=lambda g: (-len(g["paths"]), g["type"], g["folder"]))


def _sort_key(s):
    """Case-insensitive order, ties broken by the exact spelling."""
    return (s.casefold(), s)


def preview(result):
    """The text `init` prints: the declaration and what it would mean for lint."""
    text = render(result["types"])
    warn = would_warn(result)
    src = {SCHEMA_V1: "schema.yml (without format: 2) and NOTE_TYPES of .kb-onboard.json",
           BUILTIN: "the built-in list (no schema.yml listing types) and NOTE_TYPES of "
                    ".kb-onboard.json"}[result["source"]]
    topics = {note_place(n["path"], result["root"])[0] for n in result["notes"]
              if note_place(n["path"], result["root"])}
    out = ["Declaration built from this base (written to schema.yml only with --write):",
           "", text,
           f"Types from: {src}.",
           f"Notes looked at: {len(result['notes'])} in {len(topics)} topics."]
    if warn:
        out.append(f"/b:lint would then warn about {len(warn)} "
                   f"note{'' if len(warn) == 1 else 's'} outside its type's folders:")
        for g in group(warn):
            n = len(g["paths"])
            shown = ", ".join(g["paths"][:3]) + (", …" if n > 3 else "")
            out.append(f"  {g['type']} in {g['folder']}/ ({n}, topics: "
                       f"{', '.join(g['topics'])}; accepted: {g['accepted']}): {shown}")
    else:
        out.append("/b:lint would then find every note inside its type's folders.")
    if result["left_out"]:
        out.append("Templates left out, their type is not declared: " + ", ".join(
            f"{f} (type={t or 'none'})" for f, t in result["left_out"]))
    if result["source"] == BUILTIN:
        out.append("Required fields: none, as now (this base has no schema.yml listing "
                   "types, so lint checked no fields).")
    if result["had_schema"]:
        out.append("Comments in the current schema.yml are not carried over.")
    return "\n".join(out) + "\n"


def is_git(base):
    return os.path.exists(os.path.join(base, ".git"))


def write(result, base="."):
    """Write the declaration; without git, back up the previous schema.yml first.
    Returns the backup path or None."""
    path = os.path.join(base, SCHEMA)
    backup = None
    if result["had_schema"] and not is_git(base):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = os.path.join(base, BACKUP_DIR, f"schema-{stamp}.yml")
        os.makedirs(os.path.dirname(backup), exist_ok=True)
        shutil.copy2(path, backup)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(render(result["types"]))
    return backup


# --- command line ----------------------------------------------------------------------

def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("show", "init"):
        p = sub.add_parser(name)
        p.add_argument("--base", default=".", help="the base root (default: here)")
    sub.choices["init"].add_argument("--write", action="store_true",
                                     help="write the declaration to schema.yml")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "show":
            print(json.dumps(load(args.base), indent=1, ensure_ascii=False))
            return 0
        result = build(args.base)
        print(preview(result), end="")
        if args.write:
            backup = write(result, args.base)
            print(f"Wrote {SCHEMA}." + (f" The previous file is in {backup}." if backup else ""))
        return 0
    except DeclarationError as e:
        print(f"note_types: {e}", file=sys.stderr)
        return 2
    except InitRefused as e:
        print(f"note_types: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
