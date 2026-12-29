#!/usr/bin/env python3
"""The dry run of brain-upgrade: build a plan, never write to the instance.

- owned files: three-way decision between the stamp baseline B, the source S and the
  local file L (design D6);
- rendered files: re-render only on request and only while untouched (design D7);
- seeded files: information only; a file the template hands over (owned in the stamp,
  seeded in the source) is kept as it is; author-class leftovers: deleted only when
  pristine;
- `--adopt`: align an unstamped instance with the nearest release R (design D9).
"""

from __future__ import annotations

import difflib
import json
import os
import re
import types
from pathlib import Path

import kbtemplate as kt
import sources

RENDER_PY = ".claude/skills/brain-onboard/scripts/render.py"
AGENTS = "AGENTS.md"


# --- small helpers -------------------------------------------------------------------

def local(instance: Path, path: str) -> str | None:
    return kt.file_hash(instance / path)


def diff_text(path: str, old: bytes | None, new: bytes | None) -> str:
    if (old and kt.is_binary(old)) or (new and kt.is_binary(new)):
        return f"Binary file {path} differs\n"
    a = (old or b"").decode("utf-8", "replace").replace("\r\n", "\n").splitlines(keepends=True)
    b = (new or b"").decode("utf-8", "replace").replace("\r\n", "\n").splitlines(keepends=True)
    return "".join(difflib.unified_diff(a, b, f"a/{path} (local)", f"b/{path} (template)"))


def find_render_py(files: dict[str, bytes], manifest: kt.Manifest) -> bytes | None:
    """The tree's renderer. Only a template file counts: the files `manifest` leaves out
    took no part in the comparison that proved a `--base` (base_tree)."""
    for path in [RENDER_PY] + sorted(files):
        if (path in files and manifest.classify(path) == "owned"
                and path.startswith(".claude/skills/") and path.endswith("/scripts/render.py")):
            return files[path]
    return None


def load_renderer(code: bytes) -> types.ModuleType:
    """The render.py of a given template version, loaded from its bytes."""
    mod = types.ModuleType("kb_template_render")
    exec(compile(code, "render.py", "exec"), mod.__dict__)
    return mod


MISSING_VALUES = "missing values for: "
MISSING_FLAG = "conditional flag not in values: "


def missing_in(error: str) -> tuple[list[str], bool] | None:
    """The keys a RenderError names as missing, and whether they are conditional flags;
    None for any other error."""
    for prefix in (MISSING_VALUES, MISSING_FLAG):
        if error.startswith(prefix):
            return [k.strip() for k in error[len(prefix):].split(",")], prefix == MISSING_FLAG
    return None


def render(code: bytes | None, template: bytes, values: dict) -> tuple[bytes | None, list[str], str | None]:
    """(output, missing keys, error) for one template rendered with `values`."""
    if code is None:
        return None, [], "no render.py in the template"
    mod = load_renderer(code)
    try:
        out = mod.render(template.decode("utf-8"), values)
    except mod.RenderError as e:
        found = missing_in(str(e))
        return (None, found[0], None) if found else (None, [], str(e))
    return out.encode("utf-8"), [], None


def needed_keys(code: bytes | None, template: bytes) -> tuple[list[str], list[str]]:
    """(keys, flags): every value `template` needs, and which of them are conditional
    flags, as the template's own render.py reports them. Rendered with a placeholder
    for each key reported missing, until it renders; a placeholder is truthy, so the
    keys inside conditional blocks count too."""
    if code is None:
        return [], []
    mod = load_renderer(code)
    text = template.decode("utf-8")
    values: dict = {}
    flags: set = set()
    while True:
        try:
            mod.render(text, values)
            break
        except mod.RenderError as e:
            found = missing_in(str(e))
            new = [k for k in (found[0] if found else []) if k not in values]
            if not new:  # rendered, or an error that no value fixes
                break
            if found[1]:
                flags.update(new)
            values.update({k: "placeholder" for k in new})
    return sorted(values), sorted(flags)


def read_values(instance: Path) -> dict | None:
    path = instance / kt.ONBOARD_VALUES
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def values_file(path: str, instance: Path) -> dict:
    """The render inputs `plan --values` passes (design D1): a JSON object, in a file
    outside the base, for a base without .kb-onboard.json. They reach the base only
    through apply, so the dry run still changes nothing."""
    given, root = Path(path).resolve(), instance.resolve()
    if given == root or root in given.parents:
        raise kt.TemplateError(
            f"--values {path} is inside the base. The base changes only through apply, so "
            "the values go in a file outside it, in the temporary folder of the plan and the "
            "decisions. Nothing was changed.")
    if os.path.lexists(instance / kt.ONBOARD_VALUES):
        raise kt.TemplateError(
            f"this base has {kt.ONBOARD_VALUES}, and --values is for a base without it. A key "
            "the new templates add is asked as a QUESTION and answered in the decisions' "
            "\"values\"; a changed answer is an edit of the file itself. Nothing was changed.")
    if kt.is_git_root(instance) and tracked(instance, kt.ONBOARD_VALUES):
        # Deleted from the working tree only: the owner's own values are one restore away.
        raise kt.TemplateError(
            f"{kt.ONBOARD_VALUES} is gone from the working tree, but git still tracks it: "
            f"restore it (git restore {kt.ONBOARD_VALUES}) and plan again without --values. "
            "Nothing was changed.")
    try:
        # utf-8-sig: a byte-order mark, as Windows PowerShell 5 writes one, is accepted.
        values = json.loads(given.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        values = e
    if not isinstance(values, dict):
        raise kt.TemplateError(
            f"--values {path} must hold a JSON object of values, as .kb-onboard.json does "
            f"({values if isinstance(values, Exception) else 'it holds ' + type(values).__name__}). "
            "Nothing was changed.")
    if not values:
        # apply would save an empty .kb-onboard.json, and no file would render with it.
        raise kt.TemplateError(
            f"--values {path} holds no values: write the ones the warning of the dry run "
            "without --values names. Nothing was changed.")
    return values


def tracked(instance: Path, path: str) -> bool:
    return kt.git(instance, "ls-files", "--error-unmatch", "--", path, check=False).returncode == 0


def ignore_rule(instance: Path, path: str) -> dict | None:
    """The rule that makes git ignore `path`, as {file, line, pattern}, or None. `file` is
    what git names: a path in the base (.gitignore, .git/info/exclude) or a global ignore
    file. A negated rule (`!path`) is reported by `-v` too, with exit code 0, but it
    un-ignores the path, so it does not count."""
    r = kt.git(instance, "check-ignore", "-v", "-z", "--no-index", "--stdin", check=False,
               input=path + "\0")
    if r.returncode != 0:
        return None
    fields = r.stdout.split("\0")
    if len(fields) < 4 or not fields[2] or fields[2].startswith("!"):
        return None
    line = int(fields[1]) if fields[1].isdigit() else fields[1]
    return {"file": fields[0], "line": line, "pattern": fields[2]}


def dirty_paths(instance: Path, paths: list[str], allow_untracked=(kt.ONBOARD_VALUES,)) -> list[str]:
    """Planned paths with uncommitted work (modified, staged or untracked). An untracked
    .kb-onboard.json is expected in bases from before 0.2.0: apply only adds keys to it
    and the commit adds the file, so it does not count."""
    if not paths:
        return []
    out = kt.git(instance, "status", "--porcelain", "-z", "--untracked-files=all", "--",
                 *paths).stdout
    found = []
    for rec in out.split("\0"):
        if len(rec) > 3 and rec[2] == " ":
            if rec[:2] == "??" and rec[3:] in allow_untracked:
                continue
            found.append(rec[3:])
    return sorted(set(found) & set(paths))


def check_links(plan: dict, instance: Path) -> None:
    """The dry run already stops when a path it would write or delete is reached through
    a symbolic link or a junction: its hash was read through the link, and a write would
    land wherever the link points, possibly in the owner's notes."""
    for path in write_paths(plan) + [kt.STAMP, kt.ONBOARD_VALUES]:
        link = kt.link_in_path(instance, path)
        if link:
            raise kt.TemplateError(
                f"{path} is reached through a link or junction ({link}). brain-upgrade does "
                "not write through links, so this plan stops here. Nothing was changed. "
                "Replace the link with the real file or folder, then plan again.")


def action(path, kind, *, B=None, S=None, L=None, selected=None, note="", warning=""):
    a = {"path": path, "kind": kind, "B": B, "S": S, "L": L, "selected": selected,
         "choice": None, "note": note}
    if warning:
        a["warning"] = warning
    return a


# --- rendered files ------------------------------------------------------------------

def plan_rendered(instance: Path, manifest: kt.Manifest, new_files: dict[str, bytes],
                  previous: dict, requested: bool, *, adopt_files: dict | None = None,
                  by_default: tuple = (), values: dict | None = None):
    """Entries for CLAUDE.md, AGENTS.md and content/WRITING_STYLE.md.

    `new_files` is the tree whose templates would be rendered now (the source).
    `previous` holds the stamp's rendered entries (upgrade). For an adoption,
    `adopt_files` is release R's tree: the stamp entry is decided against R's rendering.
    `by_default` names the outputs requested even though the owner did not ask, whenever
    their template differs from the one the stamp says they were rendered from and apply
    can act on them. `values` are the render inputs `plan --values` passed; without
    them, .kb-onboard.json.
    Returns (entries, payload {key: bytes}, questions).
    """
    if values is None:
        values = read_values(instance)
    code = find_render_py(new_files, manifest)
    entries, payload, questions = [], {}, []
    git = None
    for out, template in sorted(manifest.rendered.items()):
        tpl = new_files.get(template)
        L = local(instance, out)
        e = {"path": out, "template": template, "L": L, "requested": requested,
             "by_default": False,
             "S_template": kt.content_hash(tpl) if tpl is not None else None,
             "rendered": None, "missing": [], "flags": [], "status": None, "entry": None,
             "record": False}
        prev = previous.get(out)
        r_tpl = None
        if adopt_files is not None:
            r_tpl = adopt_files.get(template)
            r_out = None
            if r_tpl is not None and values is not None:
                r_out, r_missing, _ = render(find_render_py(adopt_files, manifest), r_tpl,
                                             values)
                # Values that leave R's rendering short record the file as not provably
                # untouched; the summary names the keys (design D1).
                e["r_missing"] = r_missing or []
            if r_tpl is not None and L is not None:
                prev = {"template": template, "template_hash": kt.content_hash(r_tpl),
                        "output_hash": L if r_out is not None and kt.content_hash(r_out) == L else None}
            e["requested"] = False
        e["entry"] = prev
        # The stamp keeps the hash of the template the file was last rendered from, also
        # when an upgrade did not re-render it, so a skipped re-render is offered again.
        e["template_changed"] = bool(prev) and tpl is not None and prev.get("template_hash") != e["S_template"]
        if tpl is None:
            e["status"] = "no-template"
        elif values is None:
            e["status"] = "no-values"
            e["missing"], e["flags"] = needed_keys(code, tpl)
            if r_tpl is not None:
                # An adoption renders R's template too: the values must cover both (D1).
                r_keys, r_flags = needed_keys(find_render_py(adopt_files, manifest), r_tpl)
                e["missing"] = sorted(set(e["missing"]) | set(r_keys))
                e["flags"] = sorted(set(e["flags"]) | set(r_flags))
        else:
            out_bytes, missing, err = render(code, tpl, values)
            if err:
                e["status"], e["error"] = "error", err
            elif missing:
                e["status"], e["missing"] = "missing-values", missing
                questions.append({"path": out, "missing": missing})
            else:
                e["rendered"] = kt.content_hash(out_bytes)
                payload[f"render/{out}"] = out_bytes
                if L == e["rendered"]:
                    e["status"] = "current"
                    if adopt_files is None:  # an adoption records R's rendering only
                        e["entry"] = {"template": template, "template_hash": e["S_template"],
                                      "output_hash": L}
                elif prev and prev.get("output_hash") and prev["output_hash"] == L:
                    e["status"] = "writable"
                else:
                    e["status"] = "edited"
        # Only where apply can act: write the file, ask for a value, or show a proposal.
        # Without render inputs a default request would keep the base from being up to date.
        if (adopt_files is None and out in by_default and e["template_changed"] and not requested
                and e["status"] in ("writable", "missing-values", "edited")):
            e["requested"] = e["by_default"] = True
        if tpl is not None:
            payload[f"template/{template}"] = tpl
        e["untouched"] = bool(prev and prev.get("output_hash") and prev["output_hash"] == L)
        if adopt_files is not None:
            e["writable"] = False
        else:
            e["writable"] = e["untouched"]
        # A proposal apply writes whole when the decisions' "take" names it (design D2):
        # an upgrade, a file the stamp records with no output hash, rendered in full, and
        # no link on its path (a file kept as a link stays a proposal, as it always was).
        e["takeable"] = (adopt_files is None and e["status"] == "edited" and bool(prev)
                         and prev.get("output_hash") is None
                         and kt.link_in_path(instance, out) is None)
        if e["takeable"]:
            # In a git base only a commit keeps the file as it was: apply makes no backup
            # there, so a file git does not track (ignored, or never added) is not taken.
            git = kt.is_git_root(instance) if git is None else git
            if git and not tracked(instance, out):
                e["takeable"], e["untracked"] = False, True
        entries.append(e)
    if code is not None:
        payload["render.py"] = code
    return entries, payload, questions


# --- seeded and author ---------------------------------------------------------------

def seeded_info(source: sources.Source, previous: dict | None,
                handed_over=()) -> list[dict]:
    """What changed upstream in seeded files since the stamp (information only). A file
    the template hands over to the base is listed apart (info["handed_over"])."""
    if previous is None:
        return []
    now = {p: source.hash(p) for p in source.by_class()["seeded"]}
    info = []
    for p in sorted((set(now) | set(previous)) - set(handed_over)):
        if p not in previous:
            info.append({"path": p, "change": "added upstream"})
        elif p not in now:
            info.append({"path": p, "change": "removed upstream"})
        elif now[p] != previous[p]:
            info.append({"path": p, "change": "changed upstream"})
    return info


def author_leftovers(instance: Path, source: sources.Source, index: kt.HistoryIndex):
    """Author-class files the template once shipped: pristine ones are proposed for
    deletion; any other content is the owner's and left alone."""
    actions, kept = [], []
    paths = {p for p in index.files if source.manifest.classify(p) == "author"}
    paths |= set(source.by_class()["author"])
    for p in sorted(paths):
        L = local(instance, p)
        if L is None:
            continue
        if index.known(p, L) or L == source.hash(p):
            actions.append(action(p, "author-delete", L=L, selected=True,
                                  note="template-development file the template shipped"))
        else:
            kept.append(p)
    return actions, kept


# --- the executable bit --------------------------------------------------------------

def plan_executable(plan: dict, instance: Path, manifest: kt.Manifest, shipped) -> None:
    """Fill plan["executable"] (the listed files this version ships, which get the bit
    whenever they are written) and plan["modes"] (one row per such file that lacks it).

    The current bit is the mode in HEAD when git tracks the file, because that is what
    the commit changes and on Windows it is all there is; otherwise it is the file's own
    bit on Linux and macOS. Rows sit outside plan["actions"]: a file's content action
    means what it always meant, and the bit is asked apart from it."""
    plan["executable"] = sorted(p for p in manifest.executable if p in shipped)
    head = kt.head_modes(instance, plan["executable"]) if plan["git"] else {}
    edited = {a["path"] for a in plan["actions"] if a["kind"] in ("keep", "conflict")}
    for p in plan["executable"]:
        L = local(instance, p)
        if L is None:
            continue
        mode, bits = head.get(p), kt.file_bits(instance / p)
        if mode == kt.MODE_EXECUTABLE or (mode is None and (bits is None or bits & 0o100)):
            continue
        plan["modes"].append({
            "path": p, "L": L, "selected": True,
            "note": "your text stays, only the bit changes" if p in edited else ""})


def chosen_modes(plan: dict, decision) -> set[str]:
    """The rows of plan["modes"] to apply: `decision` is the "executable" key of the
    decisions, true, false or a list of paths; left out, every selected row."""
    rows = {m["path"] for m in plan["modes"]}
    if decision is None:
        return {m["path"] for m in plan["modes"] if m["selected"]}
    if isinstance(decision, bool):
        return rows if decision else set()
    unknown = sorted(set(decision) - rows)
    if unknown:
        raise kt.TemplateError("decisions name executable paths that are not in the plan: "
                               + ", ".join(unknown))
    return set(decision)


# --- the plan ------------------------------------------------------------------------

def base_plan(instance: Path, mode: str, source: sources.Source) -> dict:
    stamp_file = instance / kt.STAMP
    return {
        "format": 1,
        "mode": mode,
        "instance": str(instance.resolve()),
        "created": kt.utc_now(),
        "source": source.describe(),
        "base": None,
        "repository": source.manifest.repository,
        "from_version": None,
        "to_version": source.version,
        "stamp_before": kt.file_hash(stamp_file),
        "onboard_before": kt.file_hash(instance / kt.ONBOARD_VALUES),
        # The render inputs `plan --values` passed, which apply saves to .kb-onboard.json.
        "values": None,
        "up_to_date": False,
        # Pending only because --rerender found a proposal "take" can write (design D3).
        "take_only": False,
        "changelog": [],
        "actions": [],
        "executable": [],
        "modes": [],
        "rendered": [],
        "questions": [],
        "info": {"uptodate": 0, "seeded": [], "ignored": [], "author_kept": [], "renamed": [],
                 "handed_over": []},
        "warnings": list(source.warnings),
        "git": kt.is_git_root(instance),
        "track_onboard": False,
        "stamp": None,
    }


def check_invariants(plan: dict) -> None:
    """Whatever the manifest, stamp or index say: no write or delete under content/ or of
    README.md (the requested re-render of content/WRITING_STYLE.md aside), and no two
    planned paths that are one file on a case-insensitive filesystem."""
    for a in plan["actions"]:
        if a["kind"] != "keep" and kt.protected(a["path"]):
            raise kt.TemplateError(
                f"refusing to plan {a['path']} ({a['kind']}): notes, README.md and "
                "brain-upgrade's own files belong to the base. Nothing was changed.")
    for e in plan["rendered"]:
        if kt.protected(e["path"]) and e["path"] != kt.WRITING_STYLE:
            raise kt.TemplateError(f"refusing to plan a re-render of {e['path']}. "
                                   "Nothing was changed.")
    executable = plan["executable"] + [m["path"] for m in plan["modes"]]
    for p in executable:
        if kt.protected(p):
            raise kt.TemplateError(f"refusing to change the mode of {p}: notes, README.md and "
                                   "brain-upgrade's own files belong to the base. Nothing was changed.")
    kt.check_paths([a["path"] for a in plan["actions"]] + [e["path"] for e in plan["rendered"]]
                   + executable, "the plan")


def render_inputs_warning(plan: dict) -> str | None:
    """Without render inputs nothing is re-rendered: which instruction files that leaves
    behind, the values they need, and the one-cycle route to refresh them (design D4)."""
    lagging = [e for e in plan["rendered"] if e["status"] == "no-values"]
    if not lagging:
        return None
    # The only staleness the plan can know without values; an unmarked file may be as old.
    changed = (f" (its template changed after release {plan['to_version']})"
               if plan["mode"] == "adopt" else " (its template changed since the stamp recorded it)")
    files = ", ".join(e["path"] + (changed if e["template_changed"] else "") for e in lagging)
    flags = {k for e in lagging for k in e["flags"]}
    keys = ", ".join(k + (" (true or false)" if k in flags else "")
                     for k in sorted({k for e in lagging for k in e["missing"]}))
    text = (f"{kt.ONBOARD_VALUES} is missing, so these instruction files cannot be "
            f"re-rendered: {files}. Without values the plan cannot compare a file with its "
            "template, so a file without that note may be just as out of date. To refresh "
            f"them, write values for {keys or 'the onboarding'} as a JSON object to a file "
            "outside the base and repeat this dry run with --values <file>; apply saves "
            f"them to {kt.ONBOARD_VALUES}. Do not write {kt.ONBOARD_VALUES} into the base "
            "first: that changes the base before any plan is approved. Each file the stamp "
            "proves untouched is then re-rendered as usual, and every other file is a "
            "proposal: review it with --diff, then list its path under \"take\" in the "
            "decisions to have apply write it whole (a file with no output hash only), or "
            "merge it by hand, after which later upgrades still only propose.")
    if plan["mode"] == "adopt":
        text += (f" Values passed with --values also let this adoption record as untouched "
                 f"each file that equals release {plan['to_version']}'s rendering; take the "
                 "other proposals in the upgrade that follows")
        text += (", planned with --rerender: this adoption brings the base to the source's "
                 "version, so without it that plan is up to date." if plan.get("onto_source")
                 else ".")
    return text


def finish(plan: dict, instance: Path, payload: dict) -> dict:
    """Common warnings: missing or untracked render inputs, uncommitted planned paths."""
    check_invariants(plan)
    check_links(plan, instance)
    lagging = render_inputs_warning(plan)
    if lagging:
        plan["warnings"].append(lagging)
    if plan["git"]:
        untracked = ((instance / kt.ONBOARD_VALUES).is_file()
                     and not tracked(instance, kt.ONBOARD_VALUES))
        if untracked:
            # Only a commit tracks it, so the plan is not up to date while it is untracked.
            plan["track_onboard"] = True
            plan["up_to_date"] = plan["take_only"] = False
            plan["warnings"].append(
                f"{kt.ONBOARD_VALUES} is not tracked by git; the commit will add it so "
                "the render inputs travel with the base")
        # A file apply creates from --values is committed the same way (design D1).
        rule = (ignore_rule(instance, kt.ONBOARD_VALUES)
                if untracked or plan.get("values") is not None else None)
        if rule:
            plan["onboard_ignored"] = rule
            plan["warnings"].append(
                f"{kt.ONBOARD_VALUES} is ignored by line {rule['line']} of "
                f"{rule['file']} ({rule['pattern']}). The commit tracks the file anyway, "
                "but while the rule stays, git hides the file again whenever it becomes "
                "untracked. brain-upgrade does not change the rule for you: if the line "
                "is still there after the upgrade commit, remove it in a commit of its "
                f"own, or add !{kt.ONBOARD_VALUES} after it when it also covers other "
                "files")
        dirty = dirty_paths(instance, write_paths(plan) + [kt.STAMP])
        if dirty:
            plan["warnings"].append(
                "uncommitted changes in planned paths (apply refuses until they are "
                "committed or stashed): " + ", ".join(dirty))
    plan["_payload"] = payload
    return plan


def write_paths(plan: dict) -> list[str]:
    """Every path apply might write or delete under this plan."""
    paths = [a["path"] for a in plan["actions"] if a["kind"] != "keep"]
    paths += [e["path"] for e in plan["rendered"] if e["writable"] or e.get("takeable")]
    paths += [m["path"] for m in plan["modes"]]
    if plan.get("values") is not None:
        paths.append(kt.ONBOARD_VALUES)
    return sorted(set(paths))


def renamed_to(old: str, candidates) -> str | None:
    """`old`'s new name among `candidates`: the same file name, with one folder that
    gained a prefix (skills/lint/ -> skills/brain-lint/) or one inserted folder
    (commands/lint.md -> commands/b/lint.md). A guess that only produces a line in the
    summary, and never changes what is written."""
    a = old.split("/")
    for new in candidates:
        b = new.split("/")
        if a[-1] != b[-1]:
            continue
        if len(b) == len(a) + 1 and any(b[:i] + b[i + 1:] == a for i in range(len(a))):
            return new
        if len(b) == len(a):
            changed = [(s, t) for s, t in zip(a, b) if s != t]
            if len(changed) == 1 and changed[0][1].endswith("-" + changed[0][0]):
                return new
    return None


def plan_upgrade(instance: Path, source: sources.Source, *, rerender: bool = False,
                 values: dict | None = None) -> dict:
    stamp = kt.read_stamp(instance)
    if stamp is None:
        raise kt.TemplateError(
            f"{instance} has no {kt.STAMP}, so brain-upgrade cannot tell template files "
            "from your edits. Adopt the base first: run the same command with --adopt. "
            "Nothing was changed.")
    if kt.parse_version(source.version) < kt.parse_version(stamp["version"]):
        raise kt.TemplateError(
            f"the source is {source.version}, older than this base's {stamp['version']}; "
            "downgrades are not supported. Nothing was changed.")
    plan = base_plan(instance, "upgrade", source)
    plan["from_version"] = stamp["version"]
    changelog = source.files.get("CHANGELOG.md", b"").decode("utf-8", "replace")
    plan["changelog"] = kt.changelog_range(changelog, stamp["version"], source.version)

    S_owned = source.owned()
    S_seeded = set(source.by_class()["seeded"])
    B = stamp["files"]
    payload: dict = {}
    new_paths = sorted(set(S_owned) - set(B))
    for p in sorted(set(S_owned) | set(B)):
        S, b, L = S_owned.get(p), B.get(p), local(instance, p)
        if S is not None:
            if L == S:
                plan["info"]["uptodate"] += 1
                continue
            if b is None:
                a = (action(p, "add", S=S, selected=True) if L is None else
                     action(p, "conflict", S=S, L=L,
                            note="new template file, but this base has its own file here"))
            elif L is None:
                a = action(p, "restore", B=b, S=S, selected=False,
                           note="deleted in this base; stays deleted unless you restore it")
            elif L == b:
                a = action(p, "update", B=b, S=S, L=L, selected=True)
            elif S == b:
                a = action(p, "keep", B=b, S=S, L=L, note="edited in this base; template unchanged")
            else:
                a = action(p, "conflict", B=b, S=S, L=L,
                           note="changed in the template and in this base")
            payload[f"src/{p}"] = source.files[p]
            plan["actions"].append(a)
        else:
            if p in S_seeded:
                # Owned when the base was stamped, seeded now: the file belongs to the
                # base from this release on. Kept as it is, pristine, edited or absent,
                # and left out of the new stamp's owned files.
                plan["info"]["handed_over"].append(p)
                continue
            if L is None:
                continue
            if L == b:
                plan["actions"].append(action(p, "delete", B=b, L=L, selected=True,
                                              note="removed from the template"))
            else:
                plan["actions"].append(action(
                    p, "delete", B=b, L=L, selected=False, note="removed from the template",
                    warning="edited in this base: kept unless you select the deletion"))
                to = renamed_to(p, new_paths)
                if to:
                    plan["info"]["renamed"].append({"path": p, "to": to})

    leftovers, kept = author_leftovers(instance, source, source.index)
    plan["actions"] += leftovers
    plan["info"]["author_kept"] = kept
    plan["info"]["seeded"] = seeded_info(source, stamp.get("seeded"),
                                         plan["info"]["handed_over"])
    plan["info"]["ignored"] = source.by_class()[None]

    # The agent reads AGENTS.md in every session, so an untouched copy follows its template
    # without being asked, whatever the version range holds. content/WRITING_STYLE.md stays
    # on request: notes are never touched unless the owner says so.
    entries, rpayload, questions = plan_rendered(
        instance, source.manifest, source.files, stamp["rendered"], rerender,
        by_default=(AGENTS,), values=values)
    payload.update(rpayload)
    plan["rendered"], plan["questions"] = entries, questions
    plan["values"] = values
    plan["render_py"] = kt.content_hash(rpayload["render.py"]) if "render.py" in rpayload else None

    plan["stamp"] = {
        "repository": source.manifest.repository,
        "version": source.version,
        "commit": source.commit,
        "files": S_owned,
        "seeded": {p: source.hash(p) for p in source.by_class()["seeded"]},
        "rendered": {e["path"]: e["entry"] for e in entries if e["entry"]},
    }
    plan_executable(plan, instance, source.manifest, S_owned)
    # A file that equals its fresh rendering is recorded by apply, also when nothing else
    # changes (design D4): a proposal taken whole becomes writable again.
    for e in entries:
        e["record"] = e["status"] == "current" and stamp["rendered"].get(e["path"]) != e["entry"]
    pending = [a for a in plan["actions"] if a["kind"] != "keep"]
    # Values from --values wait to be saved (design D1).
    same = (source.version == stamp["version"] and not pending and not plan["modes"]
            and not any(e["record"] for e in entries) and values is None)
    requested = [e for e in entries if e["requested"] and e["writable"]]
    # A refresh the owner asked for waits for the decisions while a proposal can be taken
    # whole (design D3); without --rerender it does not, or a file the owner merged by
    # hand would keep every plan pending.
    takes = rerender and any(e["takeable"] for e in entries)
    plan["up_to_date"] = same and not requested and not takes
    # Pending only for a take: apply skips a requested file that already equals its
    # rendering, so without a take there is nothing to write, and apply writes nothing.
    plan["take_only"] = (same and takes
                         and all(e["status"] == "current" for e in requested))
    if values is not None:
        # Values the agent rebuilt from the files: a file the stamp proves untouched, whose
        # template did not change, renders the same with the values it was rendered with.
        for e in entries:
            if e["status"] == "writable" and not e["template_changed"]:
                plan["warnings"].append(
                    f"the values passed with --values do not reproduce {e['path']}, which the "
                    "stamp proves untouched and whose template did not change, so they differ "
                    "from the values it was rendered with: compare them with --diff before "
                    "approving a re-render")
    known = set(source.index.files) | set(stamp["files"])
    plan["warnings"] += stale_warnings(
        instance, entries, owned_paths(known, source.manifest),
        shipped_paths(source.files, source.manifest),
        lambda e: not (e["status"] == "current" or (e["requested"] and e["writable"])))
    return finish(plan, instance, payload)


# --- stale references in instruction files -------------------------------------------

# A command as a word of its own (`/lint`, `/b:lint`), not a step of a path or a URL.
COMMAND = re.compile(r"(?<![\w/.:-])/([a-z][a-z0-9_-]*)(?::([a-z][a-z0-9_-]*))?(?![\w/:-])")
PATH_TOKEN = re.compile(r"[\w.-]+(?:/[\w.-]+)+")
COMMANDS = ".claude/commands/"


def shipped_paths(paths, manifest: kt.Manifest) -> set[str]:
    """The paths a base gets from the template: everything but template-development files."""
    return {p for p in paths if manifest.classify(p) != "author"}


def owned_paths(paths, manifest: kt.Manifest) -> set[str]:
    """The paths whose removal an upgrade carries out. A seeded file (a starter note)
    stays in the base when the template drops it, so naming it is still right."""
    return {p for p in paths if manifest.classify(p) == "owned"}


def stale_references(text: str, known: set[str], target: set[str]) -> list[str]:
    """What `text` names that the template once owned (`known`) and the tree the base
    gets (`target`) no longer has (design D5): file paths written in full, and commands
    as their files under .claude/commands/. Each with its new name when renamed_to finds
    one. Paths the template never shipped (the base's own skills, notes) are never named."""
    found = []
    for m in COMMAND.finditer(text):
        ns, name = (m.group(1), m.group(2)) if m.group(2) else (None, m.group(1))
        found.append((m.start(), m.group(0), f"{COMMANDS}{ns}/{name}.md" if ns else
                      f"{COMMANDS}{name}.md"))
    for m in PATH_TOKEN.finditer(text):
        token = m.group(0).rstrip(".")
        found.append((m.start(), token, token))
    items, seen = [], set()
    for _, shown, path in sorted(found):
        if path in seen or path not in known or path in target:
            continue
        seen.add(path)
        new = renamed_to(path, sorted(target))
        if new and path.startswith(COMMANDS) and new.startswith(COMMANDS) and new.endswith(".md"):
            new = "/" + new[len(COMMANDS):-len(".md")].replace("/", ":")
        items.append(f"{shown} (now {new})" if new else shown)
    return items


def stale_warnings(instance: Path, entries: list[dict], known: set[str], target: set[str],
                   scanned) -> list[str]:
    """One warning per instruction file the plan leaves as it is (`scanned`) that names
    removed paths or commands. Information only: nothing is written because of it."""
    warnings = []
    for e in entries:
        f = instance / e["path"]
        if not scanned(e) or not f.is_file():
            continue
        items = stale_references(f.read_bytes().decode("utf-8", "replace"), known, target)
        if items:
            # An edit by hand would end the proof that the file is untouched.
            untouched = (". The file is untouched: re-render it (\"rerender\" in the "
                         "decisions) rather than edit it, which would make it yours for good"
                         if e["status"] == "writable" else "")
            warnings.append(f"{e['path']} names what this release no longer ships: "
                            + ", ".join(items) + untouched)
    return warnings


# --- adoption ------------------------------------------------------------------------

def nearest_release(instance: Path, source: sources.Source) -> tuple[str, dict[str, str], int]:
    """(R, R's owned files {path: hash}, R's state number) — the tagged release no newer
    than the source whose owned files this instance matches best; ties go to the older."""
    index, man = source.index, source.manifest
    top = kt.parse_version(source.version)
    candidates = []
    for version, state in index.releases().items():
        if kt.parse_version(version) <= top:
            files = {p: h for p, h in index.release_files(state).items()
                     if man.classify(p) == "owned"}
            candidates.append((version, files, state))
    if source.version not in index.releases():
        candidates.append((source.version, source.indexed(), len(index.states)))
    if not candidates:
        raise kt.TemplateError("the source knows no release to adopt")
    cache: dict[str, str | None] = {}

    def score(files):
        n = 0
        for p, h in files.items():
            if p not in cache:
                cache[p] = local(instance, p)
            n += cache[p] == h
        return n

    candidates.sort(key=lambda c: kt.parse_version(c[0]))
    scored = [(score(c[1]), -i, c) for i, c in enumerate(candidates)]
    return max(scored, key=lambda s: s[:2])[2]


def base_tree(source: sources.Source, release: str, base: str | None, opener) -> sources.Source:
    """Release R's own content (design D9): the source itself only when it is R's
    release, else the tag of a git-clone source, `--base`, or a download. R's renderer
    runs in the dry run, so `--base` has to hold R's files as the source knows them; the
    version, tag or commit it carries proves nothing."""
    man, index = source.manifest, source.index
    if release == source.version and source.proven_release(release, index, man):
        return source
    if source.kind == "git":
        tagged = sources.from_git_tag(Path(source.location), f"v{release}")
        if tagged is not None:
            return tagged
    if base:
        path = Path(base).expanduser()
        b = sources.from_git_tag(path, f"v{release}") if kt.is_git_root(path) else None
        b = b or sources.resolve(base, require_manifest=False)
        if b.version not in (None, release) or not b.holds_release(release, source):
            raise kt.TemplateError(
                f"--base {base} is not the release v{release} this adoption needs: its "
                "template files are not the ones the source lists for that release. Nothing "
                "was changed.")
        return b
    try:
        return sources.download(man.repository, release, opener)
    except sources.OfflineError:
        name = man.repository.split("/")[-1]
        raise kt.TemplateError(
            f"adopting this base needs the template release v{release} (the nearest "
            f"release), and it cannot be downloaded (no network?). Nothing was changed. "
            f"Pass it with --base <path to {name}-{release}.zip or an unpacked copy>, or "
            f"use a git clone of {man.repository} as --source.") from None


def plan_adopt(instance: Path, source: sources.Source, *, base: str | None = None,
               opener=sources.default_open, values: dict | None = None) -> dict:
    if kt.read_stamp(instance) is not None:
        raise kt.TemplateError(
            f"{instance} already has {kt.STAMP}; it is adopted. Run a plain upgrade "
            "(without --adopt). Nothing was changed.")
    man, index = source.manifest, source.index
    release, _, _ = nearest_release(instance, source)
    rtree = base_tree(source, release, base, opener)
    R = rtree.owned(man)
    plan = base_plan(instance, "adopt", source)
    plan["to_version"] = release
    # R is the source's version: the upgrade that follows is up to date unless it is
    # planned with --rerender, which a take needs (design D3).
    plan["onto_source"] = release == source.version
    plan["base"] = rtree.describe()
    plan["base"]["version"] = release
    changelog = source.files.get("CHANGELOG.md", b"").decode("utf-8", "replace")
    plan["changelog"] = kt.changelog_version(changelog, release)

    owned_index = {p for p in index.files if man.classify(p) == "owned"}
    baselines, payload = {}, {}
    indexed_release = release in index.releases()

    def older(state: int) -> bool:
        return not indexed_release or index.in_release(state, release)

    def last_in_release(path: str) -> str | None:
        found = [(s, h) for h, sts in index.files.get(path, {}).items() for s in sts if older(s)]
        return max(found)[1] if found else None

    for p in sorted(set(R) | owned_index):
        Rh, L = R.get(p), local(instance, p)
        if L is not None and L == Rh:
            plan["info"]["uptodate"] += 1
            baselines[p] = Rh
            continue
        if L is None:
            if Rh is not None:
                plan["actions"].append(action(p, "add", S=Rh, selected=True,
                                              note=f"shipped by {release}; deselect to keep it out"))
                payload[f"src/{p}"] = rtree.files[p]
                baselines[p] = Rh
            continue
        if Rh is not None:
            payload[f"src/{p}"] = rtree.files[p]
        if p == kt.INDEX and Rh is not None:  # generated at release time, follows R
            plan["actions"].append(action(p, "update", S=Rh, L=L, selected=True,
                                          note=f"history index of {release}"))
            baselines[p] = Rh
            continue
        states = index.states_of(p, L)
        if states:  # pristine: some template state shipped exactly this content
            # Older means "in R's history"; a state after R or on a parallel branch is
            # newer, and the file is never rewound to R.
            if any(not older(s) for s in states):
                plan["actions"].append(action(p, "keep", S=Rh, L=L,
                                              note=f"from a template state newer than {release}; not rewound"))
                baselines[p] = L
            elif Rh is not None:
                plan["actions"].append(action(p, "update", S=Rh, L=L, selected=True,
                                              note=f"older template state, moved to {release}"))
                baselines[p] = Rh
            else:
                plan["actions"].append(action(p, "delete", L=L, selected=True,
                                              note=f"older template file that {release} no longer ships"))
        else:
            plan["actions"].append(action(p, "keep", S=Rh, L=L, note="edited in this base"))
            baselines[p] = Rh or last_in_release(p) or index.latest_hash(p)

    leftovers, kept = author_leftovers(instance, source, index)
    plan["actions"] += leftovers
    plan["info"]["author_kept"] = kept
    # The list of the source, also for an older R: the mode only ever moves forward, and
    # an adoption can bring in the test that checks it.
    plan_executable(plan, instance, man, R)

    entries, rpayload, questions = plan_rendered(instance, man, source.files, {}, False,
                                                 adopt_files=rtree.files, values=values)
    payload.update(rpayload)
    plan["rendered"], plan["questions"] = entries, []
    plan["values"] = values
    plan["render_py"] = kt.content_hash(rpayload["render.py"]) if "render.py" in rpayload else None
    # Once shipped means up to R: the index also holds later states, and a path R does not
    # ship yet was not removed.
    in_history = {p for p, hashes in index.files.items()
                  if any(older(s) for states in hashes.values() for s in states)}
    plan["warnings"] += stale_warnings(instance, entries, owned_paths(in_history, man),
                                       shipped_paths(rtree.files, man), lambda e: True)
    plan["stamp"] = {
        "repository": man.repository,
        "version": release,
        "commit": rtree.commit,
        "files": baselines,
        "seeded": {p: rtree.hash(p) for p in rtree.by_class(man)["seeded"]},
        "rendered": {e["path"]: e["entry"] for e in entries if e["entry"]},
    }
    return finish(plan, instance, payload)


# --- output --------------------------------------------------------------------------

LABEL = {"add": "add", "update": "update", "conflict": "CONFLICT", "restore": "restore?",
         "delete": "delete", "author-delete": "delete", "keep": "keep (yours)"}


def summary(plan: dict) -> str:
    src = plan["source"]
    lines = []
    where = src["location"] + (f" @ {src['ref']}" if src.get("ref") else "")
    lines.append(f"Source: {src['kind']} {where}")
    lines.append(f"  repository {src.get('repository')}, version {src['version']}, "
                 f"commit {src['commit'] or 'unknown'}"
                 + (f", archive {src['archive']}" if src.get("archive") else ""))
    if plan["mode"] == "adopt":
        b = plan["base"]
        lines.append(f"Adoption: this base matches release {plan['to_version']} best; it is "
                     f"aligned with {plan['to_version']} (read from {b['kind']} {b['location']}"
                     + (f" @ {b['ref']}" if b.get("ref") else "") + ").")
        lines.append(f"  The upgrade to {src['version']} is a separate run afterwards.")
    else:
        lines.append(f"Upgrade: {plan['from_version']} -> {plan['to_version']}")
    for w in plan["warnings"]:
        lines.append(f"WARNING: {w}")
    if plan["up_to_date"]:
        lines.append("Up to date: nothing to change.")
        # A proposal "take" could write needs a pending plan (design D3): say how to get one.
        for e in plan["rendered"]:
            if e.get("takeable"):
                lines.append(f"  {e['path']}: {render_note(e, plan['mode'], True)}")
        return "\n".join(lines) + "\n"

    lines.append("")
    lines.append("Changelog:" if plan["changelog"] else "Changelog: no entries in this range.")
    for block in plan["changelog"]:
        lines.append(f"  [{block['version']}]" + (f" - {block['date']}" if block.get("date") else ""))
        for s in block["sections"]:
            for e in s["entries"]:
                mark = "!! BREAKING " if e["breaking"] else ""
                lines.append(f"    {s['heading']}: {mark}{e['text'].splitlines()[0]}")

    lines.append("")
    lines.append(f"Files ({plan['info']['uptodate']} already current):")
    if not plan["actions"]:
        lines.append("  no owned file to change")
    for a in plan["actions"]:
        box = "" if a["selected"] is None else ("[x] " if a["selected"] else "[ ] ")
        extra = f" — {a['note']}" if a.get("note") else ""
        warn = f" (!) {a['warning']}" if a.get("warning") else ""
        lines.append(f"  {box}{LABEL[a['kind']]:<12} {a['path']}{extra}{warn}")
    if plan["modes"]:
        lines.append("")
        lines.append("Executable bit (the template ships these as executable):")
        for m in plan["modes"]:
            note = f" — {m['note']}" if m["note"] else ""
            lines.append(f"  [{'x' if m['selected'] else ' '}] {m['path']}{note}")
    if plan["info"]["renamed"]:
        lines.append("")
        lines.append("Renamed by the template (your edits stay at the old name and do not move):")
        for r in plan["info"]["renamed"]:
            lines.append(f"  {r['path']} -> {r['to']}")
    lines.append("")
    lines.append("Instruction files (rendered):")
    for e in plan["rendered"]:
        lines.append(f"  {e['path']}: {render_note(e, plan['mode'], plan['up_to_date'])}")
    for q in plan["questions"]:
        lines.append(f"QUESTION: {q['path']} needs values for {', '.join(q['missing'])} "
                     f"(saved to {kt.ONBOARD_VALUES})")
    if plan.get("values") is not None:
        # Shown in full: the owner approves what apply writes, and the values are rendered
        # into the instruction files anyway (a flag written as "false" shows as a string).
        lines.append(f"Values from --values, which apply saves to {kt.ONBOARD_VALUES}: "
                     + (", ".join(f"{k} = {json.dumps(v, ensure_ascii=False)}"
                                  for k, v in sorted(plan["values"].items())) or "none"))
    info = plan["info"]
    if info.get("handed_over"):
        lines.append("")
        lines.append("Now your base's own (kept as it is; no upgrade writes it again): "
                     + ", ".join(info["handed_over"]))
    if info["seeded"]:
        lines.append("")
        lines.append("Starter content changed upstream (information only, never written):")
        for s in info["seeded"]:
            lines.append(f"  {s['change']}: {s['path']}")
    if info["author_kept"]:
        lines.append("Left alone (template-development paths with your own content): "
                     + ", ".join(info["author_kept"]))
    if info["ignored"]:
        lines.append("Ignored source files (no class in the manifest): " + ", ".join(info["ignored"]))
    return "\n".join(lines) + "\n"


def render_note(e: dict, mode: str, up_to_date: bool = False) -> str:
    s = e["status"]
    if s == "no-template":
        return "the source has no template for it"
    if s == "no-values":
        needs = f" (needs {', '.join(e['missing'])})" if e["missing"] else ""
        return f"cannot be re-rendered: {kt.ONBOARD_VALUES} is missing{needs}"
    if s == "missing-values":
        return "the new template needs values: " + ", ".join(e["missing"])
    if s == "error":
        return f"cannot render: {e.get('error')}"
    if s == "current":
        return "matches the new template" + ("; the stamp will record it" if e.get("record") else "")
    changed = "template text changed upstream; " if e.get("template_changed") else ""
    if mode == "adopt":
        short = (f" (the values lack {', '.join(e['r_missing'])} for release R's template)"
                 if e.get("r_missing") else "")
        return ("not written during adoption; " +
                ("untouched, so later upgrades may re-render it" if e["entry"] and e["entry"].get("output_hash")
                 else "edited (or not provable), so later upgrades only propose" + short) +
                "; differs from the new template (see --diff)")
    if s == "writable":
        if e.get("by_default"):
            return changed + 'will be re-rendered by default (to keep it as it is, "rerender": [])'
        return changed + ("will be re-rendered" if e["requested"] else
                          "untouched; re-render on request (--rerender)")
    if e.get("takeable"):
        if up_to_date:
            # Up to date means nothing to apply: a take needs a plan that is pending (D3).
            return changed + ("not provably untouched (no output hash since adoption): a "
                              "proposal (see --diff); to take it whole, plan again with --rerender")
        return changed + ("not provably untouched (no output hash since adoption): a proposal "
                          "(see --diff); apply writes it whole only if the decisions list it "
                          "under \"take\"")
    if e.get("untracked"):
        return changed + ("not provably untouched (no output hash since adoption), and git does "
                          "not track it, so no commit keeps it as it is: a proposal (see --diff) "
                          "that can be taken whole once the file is committed")
    if e["entry"] and e["entry"].get("output_hash") is None:
        return changed + ("not provably untouched (no output hash since adoption): only a "
                          "proposal (see --diff), never written")
    return changed + "edited by hand: only a proposal (see --diff), never written"
