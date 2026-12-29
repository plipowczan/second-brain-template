#!/usr/bin/env python3
"""brain-upgrade engine (standard library only). Run it from the template version you
are installing, against your base:

  python <source>/.claude/skills/brain-upgrade/scripts/upgrade.py plan --instance <base> ...

Subcommands:
  plan    [--source DIR|ZIP] [--ref REF] [--to VERSION] [--adopt] [--base DIR|ZIP]
          [--rerender] [--values FILE] [--diff PATH|all] [--out FILE]
          [--allow-repository OWNER/NAME]
          Dry run. Writes a JSON plan to the temp directory and prints a summary; changes
          nothing in the base. Without --source it downloads the release archive. It
          refuses a source from another repository than the stamp names, unless the
          owner agreed and that repository is passed with --allow-repository. It warns
          when its own engine files differ from the source's. --values renders a base
          without .kb-onboard.json with the values in FILE (a JSON object, outside the
          base); apply saves them.
  apply   --plan FILE --decisions FILE
          Checks every planned path, then writes the approved actions and the stamp.
          The decisions' "take" lists instruction files with no output hash whose
          proposal apply writes whole, as the dry run showed it.
  commit  --plan FILE
          One git commit with exactly the applied paths, the stamp and .kb-onboard.json,
          then deletes the plan's temporary folder.
  stamp   Records the current files as the baseline (used by /b:onboard).
  prune-author
          Deletes author-class files from a fresh clone (used by /b:onboard).
  fetch   [--source DIR|ZIP] [--to VERSION]
          Run with the base's own copy of this script. Resolves a source (downloading if
          needed), unpacks an archive or a clone's tag to the temp directory, and prints its provenance
          (repository, version, tag, commit, where it came from, whether it matches the
          stamp's repository) and where that version's engine is, so the owner can agree
          before any code from it runs.
  cleanup --path FOLDER...
          Deletes temporary folders that plan and fetch reported (downloads, unpacked
          sources, superseded plans). Only kb-upgrade-... folders directly in the temp
          directory that are not links; anything else is refused and nothing is deleted.
  undo    --backup FOLDER [--instance DIR]
          Without git: puts back what one update changed, from its backup folder, while
          each file still holds what apply wrote; newest update first.

Every subcommand takes --instance (default: the current directory), except cleanup;
undo defaults to the base its backup folder is in.
plan and fetch print the temporary folders they create; commit deletes the plan's own
folder (the plan and its payload) as its last step and keeps the download.
Exit codes: 0 ok, 1 refused or failed (nothing written unless the message says so).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kbtemplate as kt  # noqa: E402
import planner  # noqa: E402
import sources  # noqa: E402

CHOICES = ("keep", "overwrite", "merge")
# Where a template tree keeps this engine, and the modules it runs: everything in that
# folder except the tests and their fixtures (test_safety.py pins the list).
ENGINE_DIR = ".claude/skills/brain-upgrade/scripts"
ENGINE_FILES = ("kbtemplate.py", "planner.py", "sources.py", "upgrade.py")


def say(msg: str = "") -> None:
    print(msg)


def say_temp_folders(folders, stream=None) -> None:
    """One line per temporary folder a run created: what the skill hands to `cleanup`."""
    for path, purpose in folders:
        print(f"Temporary folder ({purpose or 'work'}): {path}", file=stream or sys.stdout)


def refuse_in_source(instance: Path) -> None:
    if (instance / "CLAUDE.local.md").exists():
        raise kt.TemplateError(
            f"{instance} has CLAUDE.local.md: this looks like the template source, not a "
            "knowledge base. Nothing was changed. Try it in a scratch clone instead.")


# --- plan ----------------------------------------------------------------------------

def write_plan(plan: dict, out: Path | None, instance: Path) -> Path:
    """Write the plan file and its payload (`<plan>.files/`) side by side. Without
    `--out` both go into one new temporary folder, recorded as the plan's `temp_folder`:
    `commit` deletes that folder as its last step. A plan written with `--out` is the
    owner's file, and nothing deletes it."""
    payload = plan.pop("_payload", {})
    plan["temp_folder"] = None
    if out is None:
        stamp = kt.utc_now().replace(":", "").replace("-", "")
        folder = sources.private_dir("plan")
        plan["temp_folder"] = str(folder)
        out = folder / f"plan-{instance.name}-{plan['mode']}-{stamp}.json"
    out = out.resolve()
    pdir = out.with_suffix(".files")
    if pdir.exists():
        shutil.rmtree(pdir)
    for key, data in payload.items():
        target = pdir / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    plan["payload"] = str(pdir)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(kt.dump_json(plan))
    return out


def payload_bytes(plan: dict, key: str) -> bytes | None:
    p = Path(plan["payload"]) / key
    return p.read_bytes() if p.is_file() else None


def verified(plan: dict, key: str, want: str | None) -> bytes:
    """Payload bytes whose hash equals the one the plan recorded; anything else (a
    missing or replaced file in the temp directory) stops apply before any write."""
    data = payload_bytes(plan, key)
    if data is None or want is None or kt.content_hash(data) != want:
        raise kt.TemplateError(
            f"the plan's copy of {key} is missing or does not match the plan. Nothing was "
            "written. Run plan again.")
    return data


def print_diffs(plan: dict, instance: Path, which: str) -> None:
    items = [(a["path"], f"src/{a['path']}") for a in plan["actions"]]
    items += [(e["path"], f"render/{e['path']}") for e in plan["rendered"]
              if e["status"] in ("writable", "edited")]
    shown = False
    for path, key in items:
        if which not in ("all", path):
            continue
        local = instance / path
        old = local.read_bytes() if local.is_file() else None
        text = planner.diff_text(path, old, payload_bytes(plan, key))
        say(text if text else f"(no difference for {path})")
        shown = True
    if not shown:
        say(f"(nothing to diff for {which})")


def cmd_plan(args, opener) -> int:
    check_repository_args(args)
    instance = Path(args.instance).resolve()
    if not instance.is_dir():
        raise kt.TemplateError(f"--instance {instance}: no such directory")
    stamp = kt.read_stamp(instance)
    if args.adopt and stamp is not None:
        raise kt.TemplateError(
            f"{instance} already has {kt.STAMP}; it is adopted. Run a plain upgrade "
            "(without --adopt). Nothing was changed.")
    if not args.adopt and stamp is None:
        raise kt.TemplateError(
            f"{instance} has no {kt.STAMP}, so brain-upgrade cannot tell template files "
            "from your edits. Adopt the base first: run the same command with --adopt. "
            "Nothing was changed.")
    values = planner.values_file(args.values, instance) if args.values else None
    repo = (stamp or {}).get("repository") or kt.DEFAULT_REPOSITORY
    src = sources.resolve(args.source, ref=args.ref, to=args.to, repository=repo, opener=opener)
    # A second line of defence: the real gate is the base's own `fetch`, run before this
    # engine (code from the source) ever ran. Here too, an unverified source needs the
    # owner's consent, and is held to what it claims against the stamp.
    prov = provenance(src, stamp)
    check_verified(prov, args.allow_repository, NOT_CHANGED)
    if prov["repository"] is None and prov["base_repository"] and prov["claimed_repository"]:
        prov = {**prov, "repository": prov["claimed_repository"],
                "same_repository": same_repo(prov["claimed_repository"], prov["base_repository"])}
    check_repository(prov, args.allow_repository, NOT_CHANGED)
    if src.kind == "download":
        say(f"Downloaded {src.location}\n  to {src.archive}\n  (reuse it offline with "
            f"--source {src.archive})")
    if args.adopt:
        plan = planner.plan_adopt(instance, src, base=args.base, opener=opener, values=values)
    else:
        plan = planner.plan_upgrade(instance, src, rerender=args.rerender, values=values)
    mismatch = engine_warning(src)
    if mismatch:
        plan["warnings"].insert(0, mismatch)
    path = write_plan(plan, Path(args.out) if args.out else None, instance)
    say(planner.summary(plan))
    if args.diff:
        print_diffs(plan, instance, args.diff)
    say_temp_folders(sources.created_since(getattr(args, "temp_mark", 0)))
    say(f"Plan: {path}")
    if not plan["up_to_date"]:
        say("Nothing has been written. Review the plan, then run apply with --plan and "
            "--decisions.")
    return 0


def engine_warning(src: sources.Source) -> str | None:
    """The engine that plans is meant to be the source's own (template-upgrade, "The
    upgrade logic runs from the source version"). A hand run, an old copy of the skill or
    a tag moved after `fetch` breaks that without a sign, so compare this engine's files
    with the same paths in the source, CRLF folded as in every other hash. A warning only:
    the plan stays what this engine decided."""
    here = Path(__file__).resolve().parent
    differ, absent = [], []
    for name in ENGINE_FILES:
        theirs = src.hash(f"{ENGINE_DIR}/{name}")
        if theirs is None:
            absent.append(name)
        elif theirs != kt.file_hash(here / name):
            differ.append(name)
    if not differ and not absent:
        return None
    lead = f"the engine making this plan ({here}) is not the source's own: "
    if len(absent) == len(ENGINE_FILES):
        return (lead + f"the source ships no engine in {ENGINE_DIR}/, so nothing shows that "
                "this engine is the one of the release it installs.")
    found = []
    if differ:
        found.append(f"{', '.join(differ)} differ{'s' if len(differ) == 1 else ''} from "
                     "the source's")
    if absent:
        found.append(f"{', '.join(absent)} {'is' if len(absent) == 1 else 'are'} not in "
                     "the source")
    return (lead + "; ".join(found) + ". This plan is what this engine decided, and the "
            "release's own engine may decide otherwise. This happens with an engine run "
            "by hand, an old copy of the skill, or a tag moved after fetch. To plan with the "
            "source's own engine, run the upgrade.py that fetch names for this source "
            "(fetch again if the tag moved).")


# --- apply ---------------------------------------------------------------------------

def load_plan(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        raise kt.TemplateError(f"--plan {path}: no such file")
    plan = json.loads(p.read_text(encoding="utf-8"))
    plan["_path"] = str(p.resolve())
    return plan


def save_plan(plan: dict) -> None:
    """Rewrite the plan file in one step (temp file, then rename)."""
    path = Path(plan["_path"])
    _write(path, kt.dump_json({k: v for k, v in plan.items() if k != "_path"}))


def plan_instance(plan: dict, given: str | None) -> Path:
    instance = Path(given or plan["instance"]).resolve()
    if str(instance) != plan["instance"]:
        raise kt.TemplateError(f"the plan is for {plan['instance']}, not {instance}")
    return instance


def stale_paths(plan: dict, instance: Path) -> list[str]:
    stale = []
    if kt.file_hash(instance / kt.STAMP) != plan["stamp_before"]:
        stale.append(kt.STAMP)
    if kt.file_hash(instance / kt.ONBOARD_VALUES) != plan["onboard_before"]:
        stale.append(kt.ONBOARD_VALUES)
    for item in plan["actions"] + plan["rendered"] + plan["modes"]:
        if planner.local(instance, item["path"]) != item["L"]:
            stale.append(item["path"])
    return sorted(set(stale))


def may_touch(rel: str, role: str) -> bool:
    """`role` is "action" (a planned add/update/delete), "render" (a requested re-render)
    or "own" (apply's own bookkeeping: the stamp and .kb-onboard.json)."""
    if role == "own":
        return rel in (kt.STAMP, kt.ONBOARD_VALUES)
    if not kt.protected(rel):
        return True
    return role == "render" and rel == kt.WRITING_STYLE


def target_of(instance: Path, rel: str, role: str, step: str = "apply") -> Path:
    """The file a planned path names, checked before anything is written: a safe relative
    path that this role may touch, which resolves to that same path inside the base. A
    link, a junction or a Windows short name (CONTEN~1) that leads elsewhere, even
    elsewhere inside the base, is refused. `step` names the command in the messages."""
    kt.check_paths([rel], step)
    if not may_touch(rel, role):
        raise kt.TemplateError(f"{step}: refusing to touch {rel}, which belongs to the base. "
                               "Nothing was written.")
    root = instance.resolve()
    link = kt.link_in_path(root, rel)
    if link:
        raise kt.TemplateError(f"{step}: {rel} is reached through a link or junction ({link}). "
                               "Nothing was written.")
    target = (root / rel).resolve()
    if root not in target.parents:
        raise kt.TemplateError(f"{step}: {rel} resolves outside the base ({target}). "
                               "Nothing was written.")
    real = target.relative_to(root).as_posix()
    if real.casefold() != rel.casefold() or kt.path_problem(real) or not may_touch(real, role):
        raise kt.TemplateError(f"{step}: {rel} resolves to {real} through a link or an alias. "
                               "Nothing was written.")
    return target


def _write(path: Path, data: bytes) -> None:
    """Replace a file in one step: write a sibling temp file, then rename it over. The
    new file keeps the permission bits of the one it replaces, its executable bit first
    of all."""
    tmp = path.with_name(path.name + ".kb-upgrade-tmp")
    bits = kt.file_bits(path)
    try:
        tmp.write_bytes(data)
        kt.set_bits(tmp, bits)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _make_executable(path: Path) -> None:
    kt.set_bits(path, kt.with_executable(kt.file_bits(path)))


def _unlink(path: Path) -> None:
    path.unlink()


UNCHANGED = object()  # a mutation that sets the executable bit and leaves the content


def resolve_mutations(instance: Path, mutations: list) -> list:
    """(path, bytes | None | UNCHANGED, role, expected hash, executable) -> (path, target,
    bytes | None | UNCHANGED, expected hash, executable), every target checked. The
    expected hash is what the dry run read (None: the file did not exist)."""
    kt.check_paths([m[0] for m in mutations], "apply")
    return [(rel, target_of(instance, rel, role), data, expected, executable)
            for rel, data, role, expected, executable in mutations]


class ChangedDuringApply(Exception):
    """A target no longer matches the dry run, or a link appeared, while apply ran."""


def recheck(root: Path, rel: str, target: Path) -> None:
    """Right before a step touches `target`: no link or junction anywhere on its path,
    and it still resolves to the checked target."""
    link = kt.link_in_path(root, rel)
    if link:
        raise ChangedDuringApply(f"{link} became a link or junction")
    if (root / rel).resolve() != target:
        raise ChangedDuringApply(f"{rel} now resolves elsewhere")


def make_parents(root: Path, target: Path, created: list) -> None:
    """Create the missing folders above `target` one by one, checking each for links
    before and after it is made."""
    missing = []
    d = target.parent
    while not os.path.lexists(d):
        missing.append(d)
        d = d.parent
    for d in reversed(missing):
        rel = d.relative_to(root).as_posix()
        if kt.link_in_path(root, rel):
            raise ChangedDuringApply(f"a folder above {rel} became a link or junction")
        d.mkdir()
        created.append(d)
        if kt.is_link(d):
            raise ChangedDuringApply(f"{rel} became a link or junction")


def _current(target: Path) -> bytes | None:
    return target.read_bytes() if target.is_file() else None


def transaction(instance: Path, items: list, finish=None, backup: Path | None = None,
                step: str = "apply") -> None:
    """Apply (path, target, bytes | None for delete | UNCHANGED, expected hash, executable)
    in order, all or nothing, then run `finish()` (recording the plan as applied) as the
    last step.

    Right before each step it checks the target again: no link or junction on its path
    (folders made on the way included), and its current content still has the hash the
    dry run read. That same read is the step's preimage in the rollback journal, next to
    its postimage: the exact bytes apply writes, or None for a deletion. The journal also
    holds the file's permission bits, because a step can change those alone.

    On any failure, `finish()` included, each journaled target is put back only while it
    still holds what apply left there: a file something else changed in the meantime is
    left alone and reported. Created folders are removed when empty. Then it raises.
    `step` names the command in those messages (apply, undo).
    """
    root = instance.resolve()
    journal: list[tuple[str, Path, bytes | None, bytes | None, int | None]] = []
    created: list[Path] = []
    failed_rel = "?"
    try:
        for rel, target, data, expected, executable in items:
            failed_rel = rel
            recheck(root, rel, target)
            before = _current(target)
            if (kt.content_hash(before) if before is not None else None) != expected:
                raise ChangedDuringApply(f"{rel} changed while the update was running")
            journal.append((rel, target, before, before if data is UNCHANGED else data,
                            kt.file_bits(target)))
            if data is None:
                if before is not None:
                    _unlink(target)
                continue
            if data is not UNCHANGED:
                make_parents(root, target, created)
                recheck(root, rel, target)
                _write(target, data)
            if executable:
                _make_executable(target)
        failed_rel = "recording the plan as applied"
        if finish is not None:
            finish()
    except BaseException as e:
        problems, left = [], []
        for rel, target, before, after, bits in reversed(journal):
            try:
                if kt.link_in_path(root, rel):  # never restore through a link
                    raise OSError("its path is now a link or junction")
                now = _current(target)
                if now == before:
                    kt.set_bits(target, bits)  # a step may have changed nothing else
                    continue  # this step never happened, or is already undone
                if now != after:
                    left.append(rel)  # changed by something else after apply wrote it
                    continue
                if before is None:
                    _unlink(target)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    _write(target, before)
                    kt.set_bits(target, bits)
            except BaseException as err:  # keep going: restore as much as possible
                problems.append(f"{rel} ({err})")
        for d in reversed(created):
            try:
                if not kt.is_link(d):
                    d.rmdir()
            except OSError:
                pass
        where = (f"git (git status, git diff) or the backup folder {backup}" if backup
                 else "git (git status, git diff)")
        if problems or left:
            raise kt.TemplateError(
                f"{step} failed at {failed_rel} ({e}). The rollback is incomplete: "
                + (f"could not be put back: {'; '.join(problems)}. " if problems else "")
                + (f"changed by something else after apply wrote them, so left as they are: "
                   f"{', '.join(sorted(left))}. " if left else "")
                + f"Check these against {where} before anything else.") from e
        again = "Run plan again." if step == "apply" else f"Run {step} again."
        if isinstance(e, ChangedDuringApply):
            raise kt.TemplateError(
                f"{step} stopped: {e}. Nothing was changed: every file was put back as it "
                f"was. {again}") from e
        raise kt.TemplateError(
            f"{step} failed at {failed_rel} ({e}). Every change was rolled back: the base "
            f"is as it was before {step}. Fix the cause (a locked file, a full disk) and run "
            f"{step} again.") from e


def remove_empty_dirs(instance: Path, start: Path) -> None:
    instance = instance.resolve()
    d = start
    while d != instance and instance in d.parents:
        try:
            d.rmdir()
        except OSError:
            return
        d = d.parent


def cmd_apply(args) -> int:
    plan = load_plan(args.plan)
    instance = plan_instance(plan, args.instance)
    if plan.get("applied"):
        raise kt.TemplateError("this plan was already applied; run plan again for a new one")
    decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
    if decisions.get("approve") is False:
        say("Plan rejected: nothing was written.")
        return 0
    if plan["up_to_date"]:
        if decisions.get("take"):
            # Up to date means nothing to apply: a take is refused, never ignored (design D3).
            raise kt.TemplateError(
                "this plan is up to date, so it writes nothing, and \"take\" needs a plan that "
                "is pending: plan again with --rerender, then take the proposal in that plan's "
                "decisions. Nothing was written.")
        say("Up to date: nothing to apply.")
        return 0
    # The plan sat in a temp folder: check its paths like any untrusted input before
    # reading anything through them.
    planner.check_invariants(plan)
    kt.check_paths([e["template"] for e in plan["rendered"]], "the plan's templates")

    stale = stale_paths(plan, instance)
    if stale:
        raise kt.TemplateError(
            "changed since the dry run: " + ", ".join(stale) +
            ". Nothing was written. Run plan again and review the new plan.")

    chosen = decisions.get("actions", {})
    known = {a["path"] for a in plan["actions"]}
    unknown = sorted(set(chosen) - known)
    if unknown:
        raise kt.TemplateError("decisions name paths that are not in the plan: " + ", ".join(unknown))
    writes, deletes, merges, unresolved = [], [], [], []
    for a in plan["actions"]:
        d = chosen.get(a["path"])
        if a["kind"] == "conflict":
            choice = d if d in CHOICES else None
            if choice is None:
                unresolved.append(a["path"])
            elif choice == "overwrite":
                writes.append(a)
            elif choice == "merge":
                merges.append(a)
            continue
        if a["kind"] == "keep":
            continue
        selected = d if isinstance(d, bool) else a["selected"]
        if selected:
            (deletes if a["kind"] in ("delete", "author-delete") else writes).append(a)
    if unresolved:
        raise kt.TemplateError(
            "choose keep, overwrite or merge for: " + ", ".join(unresolved) +
            ". Nothing was written.")
    take = taken_proposals(plan, decisions.get("take"), instance)
    if plan.get("take_only") and not take:
        # Pending only so that "take" could act (design D3): nothing taken, nothing to do.
        say("Nothing taken, and nothing else to apply: nothing was written, and there is "
            "nothing to commit.")
        return 0

    rr = decisions.get("rerender")
    if rr is True:
        requested = {e["path"] for e in plan["rendered"]}
    elif isinstance(rr, list):
        requested = set(rr)
    else:
        requested = {e["path"] for e in plan["rendered"] if e["requested"]}
    if plan["mode"] == "adopt":
        requested = set()
    new_values = decisions.get("values") or {}
    if take or plan.get("values") is not None:
        # A taken file is the payload, rendered with the plan's values: the decisions may
        # add a key, never change one, so .kb-onboard.json still renders it (review DE-3).
        rendered_with = (plan["values"] if plan.get("values") is not None
                         else planner.read_values(instance)) or {}
        changed = sorted(k for k in new_values
                         if k in rendered_with and new_values[k] != rendered_with[k])
        if changed:
            raise kt.TemplateError(
                "the decisions' \"values\" change " + ", ".join(changed) + ", which this plan "
                "rendered with" + (" (from --values)" if plan.get("values") is not None else "")
                + ": correct the values file and plan again. Nothing was written.")
    renders, proposals = [], []
    for e in plan["rendered"]:
        if e["path"] not in requested or e["status"] == "current" or e["path"] in take:
            continue
        if not e["writable"]:
            proposals.append(e["path"])
            continue
        values = render_values(plan, instance, new_values)
        if values is None:
            proposals.append(e["path"])
            continue
        tpl = verified(plan, f"template/{e['template']}", e["S_template"])
        code = verified(plan, "render.py", plan.get("render_py"))
        out, missing, err = planner.render(code, tpl, values)
        if missing or err:
            raise kt.TemplateError(
                f"cannot re-render {e['path']}: " + (err or "missing values for " + ", ".join(missing)) +
                ". Add them under \"values\" in the decisions. Nothing was written.")
        renders.append((e, out))
    # A proposal taken whole: the bytes the owner saw in the diff, as the plan hashed them.
    renders += [(e, verified(plan, f"render/{e['path']}", e["rendered"]))
                for e in plan["rendered"] if e["path"] in take]

    blobs = {a["path"]: verified(plan, f"src/{a['path']}", a["S"]) for a in writes}
    # The executable bit: a file a row covers follows the owner's answer to that row, and
    # any other listed file that gets written has the bit by definition.
    chosen_bits = planner.chosen_modes(plan, decisions.get("executable"))
    declined = {m["path"] for m in plan["modes"]} - chosen_bits
    wants_bit = set(plan["executable"]) - declined
    s = plan["stamp"]
    rendered = dict(s["rendered"])
    for e, out in renders:
        rendered[e["path"]] = {"template": e["template"], "template_hash": e["S_template"],
                               "output_hash": kt.content_hash(out)}
    stamp = kt.make_stamp(s["repository"], s["version"], s["commit"], s["files"], rendered,
                          s.get("seeded"))
    # Each mutation carries the hash its target had at the dry run (None: absent).
    mutations = [(a["path"], blobs[a["path"]], "action", a["L"], a["path"] in wants_bit)
                 for a in writes]
    mutations += [(a["path"], None, "action", a["L"], False) for a in deletes]
    touched = {a["path"] for a in writes + deletes}
    mutations += [(m["path"], UNCHANGED, "action", m["L"], True) for m in plan["modes"]
                  if m["path"] in chosen_bits and m["path"] not in touched]
    mutations += [(e["path"], out, "render", e["L"], False) for e, out in renders]
    if new_values or plan.get("values") is not None:
        # The values --values passed reach the base here, inside the transaction (design D1).
        values = render_values(plan, instance, new_values) or dict(new_values)
        mutations.append((kt.ONBOARD_VALUES, kt.dump_json(values), "own", plan["onboard_before"], False))
    # Last: it names the new version.
    mutations.append((kt.STAMP, kt.dump_json(stamp), "own", plan["stamp_before"], False))
    # Every target is checked here, before the dirty check, the backup or any write.
    items = resolve_mutations(instance, mutations)
    for a in merges:
        target_of(instance, a["path"], "action")

    # Every path apply writes or deletes, the stamp and .kb-onboard.json included, plus
    # the files left for a merge: uncommitted work in any of them would be lost.
    targets = [item[0] for item in items] + [a["path"] for a in merges]
    if plan["git"]:
        dirty = planner.dirty_paths(instance, targets)
        if dirty:
            raise kt.TemplateError(
                "uncommitted changes in planned paths: " + ", ".join(dirty) +
                ". Commit or stash them, then run apply again. Nothing was written.")

    # Without git the backup folder is the way back, so it always exists, also when the
    # update replaces nothing (an adoption that only adds files): a copy of every file
    # apply replaces or deletes, and backup.json, the record `undo` works from.
    backup = None
    if not plan["git"]:
        if any(kt.fold(item[0]) == BACKUP_RECORD for item in items):
            raise kt.TemplateError(f"apply: a planned {BACKUP_RECORD} at the top of the base "
                                   "would collide with the backup's own record. Nothing was "
                                   "written.")
        backup = new_backup_folder(instance, s["version"])
        for rel, target, *_ in items:
            if target.is_file():
                dst = backup / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, dst)

    applied = {
        "time": kt.utc_now(),
        "written": sorted(a["path"] for a in writes) + sorted(e["path"] for e, _ in renders),
        "deleted": sorted(a["path"] for a in deletes),
        "merge": sorted(a["path"] for a in merges),
        # Paths whose bit apply set, written or not: the commit records them as executable.
        "executable": sorted(rel for rel, *_, executable in items if executable),
        "onboard_values": bool(new_values) or plan.get("values") is not None,
        "backup": str(backup) if backup else None,
        # What apply left at each path it wrote or deleted (None: absent), the stamp and
        # .kb-onboard.json included. commit checks these before it commits anything. A
        # file waiting for a merge is the owner's to change, so it is not held to a hash.
        "postimage": {rel: expected if data is UNCHANGED
                      else kt.content_hash(data) if data is not None else None
                      for rel, _, data, expected, _ in items
                      if rel not in {a["path"] for a in merges}},
    }

    def record_applied():
        # The last step of the transaction: a plan that cannot say it was applied must
        # not leave an applied base behind (commit would refuse, apply would see stale).
        # The same holds for backup.json: it exists only for an update that happened.
        if backup is not None:
            _write(backup / BACKUP_RECORD, kt.dump_json(backup_record(plan, s, items)))
        save_plan({**plan, "applied": applied})

    transaction(instance, items, finish=record_applied, backup=backup)
    plan["applied"] = applied
    for rel, target, data, *_ in items:
        if data is None:
            remove_empty_dirs(instance, target.parent)
    ap = plan["applied"]
    say(f"Applied: {len(ap['written'])} written, {len(ap['deleted'])} deleted; "
        f"{kt.STAMP} now names {s['version']}.")
    for p in ap["written"]:
        say(f"  wrote   {p}")
    for p in ap["deleted"]:
        say(f"  deleted {p}")
    for p in ap["executable"]:
        say(f"  executable {p}")
    if ap["merge"]:
        say("Waiting for a merge with the owner (the file is unchanged so far): "
            + ", ".join(ap["merge"]))
    if proposals:
        say("Not re-rendered (edited by hand or no render inputs; proposal only): "
            + ", ".join(proposals))
    if backup:
        say(f"Backup of every replaced or deleted file: {backup}")
        say(f"To undo this update: python {ENGINE_IN_BASE} undo --backup {backup}"
            + (" (files you merge by hand are not part of it)" if ap["merge"] else ""))
    return 0


def render_values(plan: dict, instance: Path, new_values: dict) -> dict | None:
    """The values apply renders with and saves: the ones `plan --values` passed, else
    .kb-onboard.json, with the decisions' "values" on top; None when there are none."""
    values = dict(plan["values"]) if plan.get("values") is not None else planner.read_values(instance)
    if values is None:
        return None
    values.update(new_values)
    return values


def taken_proposals(plan: dict, take, instance: Path) -> set[str]:
    """The decisions' "take": instruction files whose proposal apply writes whole (design
    D2). Only a file the plan marked takeable, named as the plan names it, once; anything
    else stops apply before a write."""
    if take is None:
        return set()
    if not isinstance(take, list) or not all(isinstance(p, str) for p in take):
        raise kt.TemplateError('"take" in the decisions is a list of instruction file paths, '
                               'for example ["AGENTS.md"]. Nothing was written.')
    twice = sorted({p for p in take if take.count(p) > 1})
    if twice:
        raise kt.TemplateError('"take" names ' + ", ".join(twice) + " more than once. Nothing "
                               "was written.")
    entries = {e["path"]: e for e in plan["rendered"]}
    for path in take:
        e = entries.get(path)
        if e is None:
            raise kt.TemplateError(f'"take" names {path}, which is not an instruction file of '
                                   "this plan (paths as the plan names them, for example "
                                   "content/WRITING_STYLE.md). Nothing was written.")
        if plan["mode"] == "adopt":
            later = (", planned with --rerender (this adoption brings the base to the source's "
                     "version)" if plan.get("onto_source") else "")
            raise kt.TemplateError(f'"take" names {path}, but an adoption writes no instruction '
                                   f"file: take its proposal in the upgrade that follows{later}. "
                                   "Nothing was written.")
        if not e.get("takeable"):
            raise kt.TemplateError(
                f'"take" names {path}, but only a file the plan calls not provably untouched '
                f"can be taken whole, and {path} is {why_not_takeable(e)}. Nothing was written.")
        if plan["git"] and not planner.tracked(instance, path):
            # No backup in a git base: only a commit keeps the file as it was (review DE-2).
            raise kt.TemplateError(
                f'"take" names {path}, which git does not track, so nothing would keep it as '
                "it is. Commit it, plan again, then take it. Nothing was written.")
    return set(take)


def why_not_takeable(e: dict) -> str:
    if e["status"] == "current":
        return "already its fresh rendering"
    if e["status"] == "writable":
        return 'proven untouched: re-render it instead ("rerender" in the decisions)'
    if e["status"] != "edited":
        return "not rendered in full by this plan"
    if e["entry"] and e["entry"].get("output_hash"):
        return "edited by hand: the stamp records its output hash, and the file differs"
    if not e["entry"]:
        return "not recorded in the stamp"
    if e.get("untracked"):
        return "not tracked by git, so no commit keeps it as it is"
    return "reached through a link or junction"


BACKUP_RECORD = "backup.json"
BACKUP_FORMAT = 1
ENGINE_IN_BASE = ".claude/skills/brain-upgrade/scripts/upgrade.py"


def new_backup_folder(instance: Path, version: str) -> Path:
    """`.kb-upgrade-backup/<version>-<UTC time>/`, new: a second apply within the same
    second gets a suffix and never writes into an earlier backup."""
    kt.parse_version(version)
    root = instance.resolve()
    link = kt.link_in_path(root, kt.BACKUP_DIR)
    if link:
        raise kt.TemplateError(f"apply: {kt.BACKUP_DIR} is a link or junction ({link}). "
                               "Nothing was written.")
    parent = root / kt.BACKUP_DIR
    parent.mkdir(exist_ok=True)
    when = kt.utc_now().replace(":", "").replace("-", "")
    for n in range(1, 100):
        name = f"{version}-{when}" + (f"-{n}" if n > 1 else "")
        if kt.path_problem(name):
            break
        try:
            (parent / name).mkdir()
        except FileExistsError:
            continue
        return parent / name
    raise kt.TemplateError(f"apply: cannot create a backup folder in {parent}. "
                           "Nothing was written.")


def backup_record(plan: dict, stamp: dict, items: list) -> dict:
    """backup.json: the versions, and for every path apply writes or deletes its hash
    before and after (None: absent), the added files, the stamp, .kb-onboard.json and a
    re-rendered content/WRITING_STYLE.md included. A change of the executable bit alone
    leaves the content as it is, so it is not listed. The hash is the stamp's."""
    paths = {}
    for rel, _, data, expected, _ in items:
        if data is UNCHANGED:
            continue
        paths[rel] = {"before": expected,
                      "after": kt.content_hash(data) if data is not None else None}
    return {"format": BACKUP_FORMAT, "mode": plan["mode"], "repository": stamp["repository"],
            "from_version": plan["from_version"], "to_version": stamp["version"],
            "created": kt.utc_now(), "paths": paths}


# --- commit --------------------------------------------------------------------------

def cmd_commit(args) -> int:
    plan = load_plan(args.plan)
    instance = plan_instance(plan, args.instance)
    applied = plan.get("applied")
    if not applied:
        raise kt.TemplateError("this plan has not been applied yet; run apply first")
    if not kt.is_git_root(instance):
        say("Not a git repository: nothing to commit."
            + (f" Backup: {applied['backup']}" if applied.get("backup") else ""))
        delete_plan_folder(plan, args.plan)
        return 0
    if plan.get("committed"):
        raise kt.TemplateError(f"already committed as {plan['committed']}")
    expected = dict(applied.get("postimage") or {})
    if plan["track_onboard"] and kt.ONBOARD_VALUES not in expected:
        expected[kt.ONBOARD_VALUES] = plan["onboard_before"]
    merges = list(applied["merge"])
    paths = sorted(set(expected) | set(merges))

    # One read per path: it is checked against what apply left (merges are the owner's
    # edits, so they are taken as they are) and it is exactly what gets committed.
    contents = read_for_commit(instance, paths)
    refuse_if_changed(expected, contents)
    repo, version = plan["repository"], plan["stamp"]["version"]
    # A plan on the stamp's own version only refreshes it (design D4): not an upgrade.
    subject = (f"chore(template): adopt {repo} {version}" if plan["mode"] == "adopt"
               else f"chore(template): refresh {repo} {version}"
               if plan.get("from_version") == version
               else f"chore(template): upgrade to {repo} {version}")
    src = plan["source"]
    body = (f"Source: {src['kind']} {source_label(src)}"
            + (f" ({src['commit']})" if src.get("commit") else "")
            + f"\n{len(applied['written'])} written, {len(applied['deleted'])} deleted"
            + (f", made executable: {', '.join(applied['executable'])}" if applied["executable"] else "")
            + (f", merged by hand: {', '.join(merges)}" if merges else ""))

    # The commit is built in a temporary index (HEAD plus exactly these contents), so the
    # owner's own index is not touched unless the commit is made, and other staged work
    # stays out of it.
    index = sources.private_dir("commit index") / "index"
    try:
        made = build_commit_index(instance, index, contents, applied["executable"])
        if made:
            refuse_if_changed(expected, read_for_commit(instance, list(expected)))
            kt.git(instance, "commit", "-q", "-m", subject, "-m", body, index=index)
    finally:
        # The scratch index of this one call, in a folder this call just made: through
        # the same checks as every other deletion, and never an error of its own.
        if not sources.temp_folder_problem(index.parent):
            shutil.rmtree(index.parent, ignore_errors=True)
    if not made:
        say("Nothing to commit.")
        delete_plan_folder(plan, args.plan)
        return 0
    head = kt.git(instance, "ls-tree", "-r", "--name-only", "-z", "HEAD").stdout.split("\0")
    staged = set(kt.git(instance, "ls-files", "-z").stdout.split("\0"))
    sync = [p for p in paths if p in set(head) or p in staged]
    if sync:  # the owner's index now agrees with the new commit for these paths
        kt.git(instance, "reset", "-q", "HEAD", "--", *sync)
    sha = kt.head_commit(instance)
    plan["committed"] = sha
    save_plan(plan)
    say(f"Committed {sha[:12]}: {subject}")
    delete_plan_folder(plan, args.plan)
    return 0


def delete_plan_folder(plan: dict, given: str) -> None:
    """The last step of `commit`: delete the temporary folder that holds this plan and its
    payload. By now the merges are done and nothing reads the plan again. The download
    folder stays (the owner may reuse that archive offline, and the upgrade after an
    adoption may need it). A plan written with --out is the owner's file and stays.

    The folder is the one the plan file was given in (`--plan` as passed, not resolved),
    it must be the folder the plan says `plan` created for it, and it goes through the
    checks every deletion has. A refusal or a failed deletion is reported: the commit is
    made, so it is not an error."""
    recorded = plan.get("temp_folder")
    if not recorded:
        return
    here = Path(os.path.abspath(given)).parent
    if os.path.normcase(str(Path(recorded).resolve())) != os.path.normcase(str(here.resolve())):
        say(f"Kept {here}: the plan names {recorded} as its folder, not this one.")
        return
    try:
        sources.remove_temp_folder(here)
    except kt.TemplateError as e:
        say(f"Kept the plan's folder: {e}.")
        return
    except OSError as e:
        say(f"Could not delete the plan's folder {here} ({e}). Delete it later with "
            f"cleanup --path {here}.")
        return
    say(f"Deleted the plan's temporary folder (the plan and its payload): {here}")


def source_label(src: dict) -> str:
    """How the commit message names the source. A download keeps its URL. A zip, a folder
    or a clone is named by its last path component: the rest of a local path (a user
    name, a Downloads folder) has no place in the base's history. The plan file in the
    temp directory keeps the full path."""
    location = src.get("location") or ""
    if src.get("kind") == "download":
        return location
    return Path(location).name or location


def read_for_commit(instance: Path, paths: list[str]) -> dict:
    root = instance.resolve()
    out = {}
    for rel in paths:
        if kt.link_in_path(root, rel):
            raise kt.TemplateError(f"commit: {rel} is now reached through a link or junction. "
                                   "Nothing was staged or committed.")
        target = root / rel
        out[rel] = target.read_bytes() if target.is_file() else None
    return out


def refuse_if_changed(expected: dict, contents: dict) -> None:
    changed = sorted(rel for rel, want in expected.items() if rel in contents and
                     (kt.content_hash(contents[rel]) if contents[rel] is not None else None) != want)
    if changed:
        raise kt.TemplateError(
            "changed after apply: " + ", ".join(changed) + ". Nothing was staged or "
            "committed. Look at them (git diff); put back what apply wrote or keep the change "
            "and commit it yourself, then run commit again.")


def build_commit_index(instance: Path, index: Path, contents: dict, executable=()) -> bool:
    """Fill a temporary index with HEAD plus `contents` (bytes, or None to remove). A path
    in `executable` gets that mode, and every other path keeps the mode HEAD has. Returns
    False when that equals HEAD."""
    has_head = kt.head_commit(instance) is not None
    kt.git(instance, "read-tree", *(["HEAD"] if has_head else ["--empty"]), index=index)
    modes = kt.head_modes(instance, contents)
    modes.update((rel, kt.MODE_EXECUTABLE) for rel in executable)
    for rel, data in contents.items():
        if data is None:
            kt.git(instance, "update-index", "--force-remove", "--", rel, index=index)
            continue
        blob = kt.git(instance, "hash-object", "-w", "--stdin", "--path", rel, text=False,
                      input=data).stdout.decode().strip()
        kt.git(instance, "update-index", "--add", "--cacheinfo",
               f"{modes.get(rel, '100644')},{blob},{rel}", index=index)
    diff = kt.git(instance, "diff-index", "--cached", "--quiet",
                  *(["HEAD"] if has_head else [kt.git(instance, "hash-object", "-t", "tree",
                                                       "--stdin", input="").stdout.strip()]),
                  check=False, index=index)
    return diff.returncode != 0


# --- cleanup -------------------------------------------------------------------------

def cmd_cleanup(args) -> int:
    """Delete the temporary folders the skill names: the downloads, the `fetch` folders
    and the superseded plans of one upgrade. Every folder is checked first; if one is
    not brain-upgrade's own, nothing is deleted. Nothing is ever deleted by pattern."""
    folders = list(dict.fromkeys(args.path))
    refused = [(f, why) for f in folders for why in [sources.temp_folder_problem(f)] if why]
    if refused:
        raise kt.TemplateError(
            "cleanup deletes only brain-upgrade's own temporary folders (kb-upgrade-..., "
            f"directly in {Path(tempfile.gettempdir()).resolve()}). Refused: "
            + "; ".join(f"{f} ({why})" for f, why in refused) + ". Nothing was deleted.")
    failed = []
    for f in folders:
        try:
            gone = sources.remove_temp_folder(f)
        except OSError as e:
            failed.append(f"{f} ({e})")
            continue
        say(f"Deleted {f}" if gone else f"Already gone: {f}")
    if failed:
        raise kt.TemplateError("could not delete: " + "; ".join(failed) + ". Close what "
                               "holds a file there and run cleanup again for them.")
    return 0


# --- undo ----------------------------------------------------------------------------

_HASH = re.compile(r"sha256:[0-9a-f]{64}\Z")


def read_backup(folder: Path) -> dict:
    """backup.json of one backup folder, checked: anything else is refused whole."""
    record = folder / BACKUP_RECORD

    def invalid(why: str) -> kt.TemplateError:
        return kt.TemplateError(f"{folder} has no valid {BACKUP_RECORD} ({why}), so undo "
                                "cannot use it. Nothing was changed. Its copies can still be "
                                "put back by hand.")
    if not folder.is_dir():
        raise kt.TemplateError(f"--backup {folder}: no such folder. Nothing was changed.")
    if kt.is_link(folder) or kt.is_link(record):
        raise invalid("it is reached through a link or junction")
    if not record.is_file():
        raise invalid("missing: a backup made before brain-upgrade 0.5.0 has none")
    try:
        data = json.loads(record.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise invalid(f"not JSON: {e}") from None
    if not isinstance(data, dict) or data.get("format") != BACKUP_FORMAT:
        raise invalid("unknown format")
    paths = data.get("paths")
    if not isinstance(paths, dict) or not paths:
        raise invalid("no paths")
    for rel, entry in paths.items():
        if (not isinstance(entry, dict) or set(entry) != {"before", "after"}
                or any(h is not None and not (isinstance(h, str) and _HASH.match(h))
                       for h in entry.values())):
            raise invalid(f"a bad entry for {rel!r}")
    if not isinstance((paths.get(kt.STAMP) or {}).get("after"), str):
        raise invalid(f"it does not record {kt.STAMP} after the update")
    if not isinstance(data.get("to_version"), str):
        raise invalid("no version")
    try:
        kt.check_paths(list(paths), BACKUP_RECORD)
    except kt.TemplateError as e:
        raise invalid(str(e)) from None
    return data


def undo_role(rel: str) -> str:
    """The role each path apply may have written: the stamp and .kb-onboard.json are its
    own bookkeeping, content/WRITING_STYLE.md is a re-render, anything else a planned
    action. `target_of` refuses anything a role may not touch (notes, README.md)."""
    if rel in (kt.STAMP, kt.ONBOARD_VALUES):
        return "own"
    return "render" if rel == kt.WRITING_STYLE else "action"


def newer_backups(instance: Path, folder: Path, stamp_now: str | None) -> list[str]:
    """Other backups of this base whose update left the stamp as it is now."""
    parent = instance.resolve() / kt.BACKUP_DIR
    if stamp_now is None or kt.is_link(parent) or not parent.is_dir():
        return []
    out = []
    for d in sorted(parent.iterdir()):
        if d.resolve() == folder.resolve() or not d.is_dir():
            continue
        try:
            if read_backup(d)["paths"][kt.STAMP]["after"] == stamp_now:
                out.append(str(d))
        except kt.TemplateError:
            continue
    return out


def cmd_undo(args) -> int:
    """Put a base without git back as it was before one update, from that update's
    backup folder: only the paths backup.json lists, each only while it still holds
    what apply left there, in one transaction like apply's."""
    folder = Path(os.path.abspath(args.backup))
    if args.instance:
        instance = Path(args.instance).resolve()
    elif folder.parent.name == kt.BACKUP_DIR:
        instance = folder.parent.parent.resolve()
    else:
        raise kt.TemplateError(f"--backup {folder} is not in a {kt.BACKUP_DIR} folder; name "
                               "the base with --instance. Nothing was changed.")
    if not instance.is_dir():
        raise kt.TemplateError(f"--instance {instance}: no such directory")
    refuse_in_source(instance)
    record = read_backup(folder)
    paths = record["paths"]
    # Every path is checked before anything is read through it: inside the base, allowed
    # for its role (nothing under content/ but WRITING_STYLE.md), no link on the way.
    order = sorted(paths, key=lambda rel: (rel == kt.STAMP, rel))  # the stamp last
    targets = {rel: target_of(instance, rel, undo_role(rel), "undo") for rel in order}

    stamp = paths[kt.STAMP]
    stamp_now = kt.file_hash(targets[kt.STAMP])
    if stamp_now != stamp["after"]:
        if stamp_now == stamp["before"]:
            raise kt.TemplateError(f"this update is already undone: {kt.STAMP} is the one "
                                   "from before it. Nothing was changed.")
        newer = newer_backups(instance, folder, stamp_now)
        if newer:
            raise kt.TemplateError(
                f"a later update ran after this one, so it has to be undone first: undo "
                f"--backup {newer[0]}, then this one. Nothing was changed.")
        raise kt.TemplateError(
            f"{kt.STAMP} is no longer the one this update left (another update, or an "
            "edit), and no other backup here explains it. Nothing was changed.")

    items, kept, already = [], [], []
    for rel in order:
        before, after = paths[rel]["before"], paths[rel]["after"]
        target = targets[rel]
        now = kt.file_hash(target)
        if now == before:
            already.append(rel)
            continue
        if now != after:
            kept.append(rel)  # changed since the update: the owner's now
            continue
        data, executable = None, False
        if before is not None:
            copy = folder / rel
            data = (copy.read_bytes() if not kt.link_in_path(folder, rel) and copy.is_file()
                    else None)
            if data is None or kt.content_hash(data) != before:
                raise kt.TemplateError(
                    f"undo: the backup's copy of {rel} is missing or does not match "
                    f"{BACKUP_RECORD}. Nothing was changed.")
            # The copy keeps the file's permission bits (copy2). A file the update deleted
            # is written anew, with no bits of its own to keep: an executable hook or
            # script gets its bit back from the copy (Linux and macOS; Windows has none).
            bits = kt.file_bits(copy)
            executable = bits is not None and bool(bits & 0o111)
        items.append((rel, target, data, now, executable))

    transaction(instance, items, backup=folder, step="undo")
    for rel, target, data, *_ in items:
        if data is None:
            remove_empty_dirs(instance, target.parent)
    restored = [rel for rel, _, data, *_ in items if data is not None]
    deleted = [rel for rel, _, data, *_ in items if data is None]
    back = record.get("from_version")
    say(f"Undone: {len(restored)} put back, {len(deleted)} deleted; "
        + (f"{kt.STAMP} names {back} again." if stamp["before"] is not None
           else f"the base has no {kt.STAMP} again (the adoption is undone)."))
    for rel in restored:
        say(f"  put back {rel}")
    for rel in deleted:
        say(f"  deleted  {rel} (the update added it)")
    if kept:
        say("Kept, because they changed after the update (yours now; compare them with "
            f"the backup by hand): {', '.join(kept)}")
    if already:
        say("Already as before the update: " + ", ".join(already))
    say(f"The backup folder stays: {folder}")
    return 0


# --- stamp and onboarding helpers ----------------------------------------------------

def walk(instance: Path) -> list[str]:
    return sources.read_dir_paths(instance)


def cmd_stamp(args) -> int:
    instance = Path(args.instance).resolve()
    refuse_in_source(instance)
    if (instance / kt.STAMP).exists() and not args.force:
        raise kt.TemplateError(f"{kt.STAMP} already exists; pass --force to replace it")
    man = kt.Manifest.load(instance)
    git = kt.is_git_root(instance)
    paths = kt.tracked_files(instance) if git else walk(instance)
    owned, seeded = {}, {}
    for p in paths:
        c = man.classify(p)
        h = kt.file_hash(instance / p)
        if h is None:
            continue
        if c == "owned":
            owned[p] = h
        elif c == "seeded":
            seeded[p] = h
    rendered = {}
    for out, template in man.rendered.items():
        t, o = kt.file_hash(instance / template), kt.file_hash(instance / out)
        if t and o:
            rendered[out] = {"template": template, "template_hash": t, "output_hash": o}
    commit = None
    if git:
        head, tag = kt.head_commit(instance), kt.tag_commit(instance, f"v{man.version}")
        commit = head if head and head == tag else None
    stamp = kt.make_stamp(man.repository, man.version, commit, owned, rendered, seeded)
    kt.write_stamp(instance, stamp)
    say(f"Wrote {kt.STAMP}: version {man.version}, commit {commit or 'null'}, "
        f"{len(owned)} owned files, {len(rendered)} rendered files.")
    return 0


def cmd_prune_author(args) -> int:
    instance = Path(args.instance).resolve()
    refuse_in_source(instance)
    man = kt.Manifest.load(instance)
    gone = []
    for p in walk(instance):
        if man.classify(p) == "author":
            target = instance / p
            target.unlink()
            remove_empty_dirs(instance, target.parent)
            gone.append(p)
    say(f"Deleted {len(gone)} template-development files"
        + (": " + ", ".join(gone) if gone else "."))
    return 0


def provenance(src: sources.Source, stamp: dict | None) -> dict:
    """Where a source comes from, as the owner sees it before its engine runs.

    Only what this (trusted) engine established itself counts as verified: a download is
    the GitHub archive of the requested tag of the repository in the URL it fetched over
    HTTPS. A git clone, a folder or a zip only claims its repository, so `verified` is
    None; its own history index is no proof either, because it ships with it. A clone
    names its tag v<version> when git, in that clone, shows the tag on the commit read
    (the same place the commit comes from); a folder or a zip gives no tag.
    """
    claimed = src.manifest.repository if src.manifest else None
    if src.kind == "download":
        repo, tag = src.origin_repository, f"v{src.version}"
        verified = f"downloaded over HTTPS from github.com/{repo}, tag v{src.version}"
    else:
        # A folder, a zip or a local clone holds only its own claims. A clone's origin
        # remote is a setting of that clone, not proof of where its commits came from.
        repo, tag, verified = None, None, None
        if src.kind == "git" and src.release:
            tag = f"v{src.version}"
    base_repo = (stamp or {}).get("repository")
    follows = base_repo or kt.DEFAULT_REPOSITORY  # what an unstamped base comes from
    return {
        "repository": repo,
        "claimed_repository": claimed,
        "version": src.version,
        "tag": tag,
        "commit": src.commit or "unknown",
        "from": src.location,
        "origin_remote": src.origin_url,
        "verified": verified,
        "base_repository": base_repo,
        "same_repository": None if repo is None else same_repo(follows, repo),
    }


def same_repo(a: str, b: str) -> bool:
    """GitHub owner and repository names are not case-sensitive."""
    return a.casefold() == b.casefold()


def provenance_warnings(prov: dict) -> list[str]:
    out = []
    if prov["same_repository"] is False:
        follows = (f"this base follows {prov['base_repository']}" if prov["base_repository"]
                   else f"this base has no stamp ({kt.STAMP}), and the template's own "
                        f"repository is {kt.DEFAULT_REPOSITORY}")
        out.append(f"this source is {prov['repository']}, but {follows}: an upgrade from it "
                   "replaces the template files with that repository's. Go on only if you mean "
                   "to switch.")
    if (prov["verified"] and prov["claimed_repository"]
            and not same_repo(prov["claimed_repository"], prov["repository"])):
        out.append(f"the source from {prov['repository']} says it is "
                   f"{prov['claimed_repository']}; it came from {prov['repository']}.")
    if prov["verified"] is None:
        tag = f", tag {prov['tag']}" if prov.get("tag") else ""
        out.append(f"this source cannot show where it comes from: it says it is "
                   f"{prov['claimed_repository']}{tag}, at commit {prov['commit']}, and nothing "
                   f"here proves {'any of it' if tag else 'either'}."
                   + (f" (Its origin remote, {prov['origin_remote']}, is a setting of that "
                      "clone, not proof.)" if prov.get("origin_remote") else ""))
    return out


def allows(allowed: str | None, repo: str | None) -> bool:
    return bool(allowed and repo and same_repo(allowed, repo))


NOT_RUN = "Nothing was run or changed."
NOT_CHANGED = "Nothing was changed."


def check_repository(prov: dict, allowed: str | None, nothing: str = NOT_RUN) -> None:
    """Refuse a source from another repository than the stamp names (without a stamp: than
    the template's own), unless the owner agreed to exactly that repository."""
    if prov["same_repository"] is False and not allows(allowed, prov["repository"]):
        raise kt.TemplateError(
            f"{provenance_warnings(prov)[0]} {nothing} If the owner agrees, run again with "
            f"--allow-repository {prov['repository']}.")


def verified_route(prov: dict) -> str:
    """How to get the release a source claims to be as a download this engine verifies
    itself, when it claims the repository this base follows. A base on 0.2.x needs this
    line: its older SKILL.md passes the archive `fetch` saved as --source, and the file
    on disk proves nothing, whoever saved it."""
    repo = prov["base_repository"] or kt.DEFAULT_REPOSITORY
    claimed = prov["claimed_repository"]
    if not claimed or not same_repo(claimed, repo):
        return ""
    return (f" To have this release verified instead, drop --source and add --to "
            f"{prov['version']}: the engine then downloads it from {repo} over HTTPS itself.")


def check_verified(prov: dict, allowed: str | None, nothing: str = NOT_RUN) -> None:
    """The gate for anything but a verified download (a folder, a zip, a local clone):
    its claims are all there is, so the owner has to accept the repository it claims."""
    if prov["verified"] is None and not allows(allowed, prov["claimed_repository"]):
        raise kt.TemplateError(
            f"{provenance_warnings(prov)[-1]} {nothing}{verified_route(prov)} If the owner "
            f"trusts it, run again with --allow-repository {prov['claimed_repository']}.")


def check_repository_args(args) -> None:
    for flag, value in (("--repo", getattr(args, "repo", None)),
                        ("--allow-repository", getattr(args, "allow_repository", None))):
        if value is not None:
            kt.check_repository_name(value, flag)


def cmd_fetch(args, opener) -> int:
    """Resolve a source with the base's own engine and say where it comes from, so the
    owner can agree before any code from it runs (the trust step of SKILL.md)."""
    check_repository_args(args)
    instance = Path(args.instance).resolve()
    stamp = kt.read_stamp(instance) if instance.is_dir() else None
    repo = args.repo or (stamp or {}).get("repository") or kt.DEFAULT_REPOSITORY
    src = sources.resolve(args.source, ref=args.ref, to=args.to, repository=repo, opener=opener)
    prov = provenance(src, stamp)
    # The gate is here, in the base's own engine: the source's engine is not trusted yet,
    # so it is not even unpacked for a repository switch the owner has not agreed to.
    check_repository(prov, args.allow_repository)
    check_verified(prov, args.allow_repository)
    # The engine named is the one in the tree `plan` reads: a clone's tree as git read it
    # (the tag, not the working tree, which may be past it or hold uncommitted edits),
    # unpacked like a zip. Only now, after the gate, is anything of the source written.
    if src.kind in ("zip", "download", "git"):
        name = (src.manifest.repository if src.manifest else repo)
        tag = (src.commit or "unknown")[:12]
        root = sources.private_dir("unpacked source") / f"{name.split('/')[-1]}-{src.version}-{tag}"
        src.materialize(root)
    else:
        root = Path(src.location).resolve()
    engine = root / ENGINE_DIR / "upgrade.py"
    warnings = list(src.warnings) + provenance_warnings(prov)
    # The folders this run made (the download, the unpacked tree): the skill passes them
    # to `cleanup` when the upgrade is over.
    folders = [str(p) for p, _ in sources.created_since(getattr(args, "temp_mark", 0))]
    say(json.dumps({"provenance": prov, "source": src.describe(), "root": str(root),
                    "engine": str(engine), "engine_exists": engine.is_file(),
                    "warnings": warnings, "temp_folders": folders}, indent=2))
    return 0


# --- CLI -----------------------------------------------------------------------------

def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Update a knowledge base from its template.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="dry run: write a plan, change nothing")
    p.add_argument("--instance", default=".")
    p.add_argument("--source", help="template clone, unpacked release, or release .zip")
    p.add_argument("--ref", help="git ref of a clone source (default: tag v<version>)")
    p.add_argument("--to", help="version to download (default: latest release)")
    p.add_argument("--adopt", action="store_true", help="adopt a base that has no stamp")
    p.add_argument("--base", help="adoption: release archive or folder of the nearest release")
    p.add_argument("--rerender", action="store_true", help="re-render untouched instruction files")
    p.add_argument("--values", metavar="FILE",
                   help="render inputs for a base without .kb-onboard.json: a JSON object in "
                        "a file outside the base, which apply saves")
    p.add_argument("--diff", metavar="PATH|all", help="also print diffs")
    p.add_argument("--out", help="where to write the plan (default: temp directory)")
    p.add_argument("--allow-repository", metavar="OWNER/NAME",
                   help="the owner agreed to upgrade from this repository, not the one in the stamp")

    p = sub.add_parser("apply", help="apply a reviewed plan")
    p.add_argument("--instance")
    p.add_argument("--plan", required=True)
    p.add_argument("--decisions", required=True)

    p = sub.add_parser("commit", help="commit an applied plan (git only)")
    p.add_argument("--instance")
    p.add_argument("--plan", required=True)

    p = sub.add_parser("stamp", help="record the current files as the template baseline")
    p.add_argument("--instance", default=".")
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("prune-author", help="delete author-class files (onboarding)")
    p.add_argument("--instance", default=".")

    p = sub.add_parser("cleanup", help="delete brain-upgrade's own temporary folders")
    p.add_argument("--path", action="extend", nargs="+", required=True, metavar="FOLDER",
                   help="a kb-upgrade-... folder in the temp directory (repeatable)")

    p = sub.add_parser("undo", help="undo an update without git, from its backup folder")
    p.add_argument("--backup", required=True,
                   help=f"the update's {kt.BACKUP_DIR}/<version>-<time> folder")
    p.add_argument("--instance", help="the base (default: the base the backup folder is in)")

    p = sub.add_parser("fetch", help="resolve a source; print where it comes from and its engine")
    p.add_argument("--instance", default=".")
    p.add_argument("--source")
    p.add_argument("--ref")
    p.add_argument("--to")
    p.add_argument("--repo")
    p.add_argument("--allow-repository", metavar="OWNER/NAME",
                   help="the owner agreed to use this repository instead of the stamp's")
    return ap


def main(argv=None, opener=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    args = parser().parse_args(argv)
    opener = opener or sources.default_open
    # Where this call's temporary folders start in the record: plan and fetch report the
    # ones they made, also when they stop, so that the skill can clean them up.
    args.temp_mark = sources.created_count()
    try:
        if args.cmd == "plan":
            return cmd_plan(args, opener)
        if args.cmd == "apply":
            return cmd_apply(args)
        if args.cmd == "commit":
            return cmd_commit(args)
        if args.cmd == "stamp":
            return cmd_stamp(args)
        if args.cmd == "prune-author":
            return cmd_prune_author(args)
        if args.cmd == "cleanup":
            return cmd_cleanup(args)
        if args.cmd == "undo":
            return cmd_undo(args)
        return cmd_fetch(args, opener)
    except kt.TemplateError as e:
        print(f"error: {e}", file=sys.stderr)
        if args.cmd in ("plan", "fetch"):
            say_temp_folders(sources.created_since(getattr(args, "temp_mark", 0)), sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
