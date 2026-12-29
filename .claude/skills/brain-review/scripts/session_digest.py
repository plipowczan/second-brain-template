#!/usr/bin/env python3
"""A digest of this base's Claude Code session traces for a period (brain-review skill).

Run from the vault root (the folder that holds `content/`):

    python .claude/skills/brain-review/scripts/session_digest.py
        [--since YYYY-MM-DD] [--until YYYY-MM-DD | --days N] [--path <earlier base path>]...
        [--projects-dir <folder>] [--format json|table]

Without dates it covers the last 30 days. Dates are UTC; both ends are included.

Where the traces are. Claude Code keeps one JSON-lines trace per session in
`<config>/projects/<folder>/<session>.jsonl`, and a subagent's under
`<session>/subagents/`; <config> is CLAUDE_CONFIG_DIR when set, else ~/.claude, and
--projects-dir overrides both. The folder is named after the working directory, every
character other than a letter or a digit written as "-". That naming is not documented
and two paths can share a name, so a session counts only when the `cwd` of its records is
the base root, a path inside it, a worktree `git worktree list` gives for the base, or a
--path. A folder is read when its name is the base's or when the `cwd` of any of its three
newest traces is one of these; each trace in it is then checked on its own. A folder whose
`cwd` ends in the base's folder name but is none of these is listed under
`possible_earlier_paths` and not read. A trace file last modified before the period is
skipped unread.

What it counts. A turn starts at a prompt (the `promptId` of the user records) and belongs
to the slash command that opened it, else to the first skill it called (written with a
leading "/", as it is invoked, so `/b:review` reached through the Skill tool shares the
command's row), else to "other";
a turn without a response (/clear) is no operation. A session is headless when its
`entrypoint` starts with "sdk-", or when its entrypoint was inherited
(`entrypointInherited`) and a prompt carries `turnOrigin` "sdk": a `claude -p` started from
inside another session inherits that session's entrypoint. A desktop session whose first
message the app sent through the SDK is not inherited, and stays interactive. Tokens come from `message.usage` of the
assistant records, once per `message.id`: one response is written as one line per content
block, each repeating the usage. A subagent's records carry the `promptId` of the turn that
started it. Time runs from a turn's first record to its last. Cost is the running
`totalCostUSD` of the `cost-state` records, a whole-session total, else "not recorded":
there is no price table. A read is a `Read` call on a note under content/, as lint
defines a note.

What it never does: write a file, open a network connection, print a prompt, an answer, a
tool output or file content, or open another tool's session folder. The only paths it
prints are notes (relative to content/, without .md) and the working directories of trace
folders. A line it cannot parse, or a user, assistant or cost record of a shape it does
not know, is skipped and counted; records of other types are ignored.

Exit codes: 0, also when no trace is found (`status` and `reason` say why); 2 for bad
arguments or no content/ under the root.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True  # importing review_data must not leave a __pycache__ behind

from review_data import find_program, is_note  # noqa: E402  is_note: lint's definition of a note

DEFAULT_DAYS = 30
TOP = 20
PROBE_LINES = 200
PROBE_FILES = 3  # how many of a folder's newest trace files name its working directories
HEADLESS = "sdk-"     # entrypoints of SDK and `claude -p` runs
HEADLESS_ORIGIN = "sdk"  # turnOrigin of a prompt sent through the SDK or `claude -p`
COMMAND = re.compile(r"<command-name>\s*(/?[A-Za-z0-9][A-Za-z0-9:._/-]{0,79})\s*</command-name>")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9:._-]{0,79}")
TOKENS = (("input_tokens", "input_tokens"), ("output_tokens", "output_tokens"),
          ("cache_read_tokens", "cache_read_input_tokens"),
          ("cache_write_tokens", "cache_creation_input_tokens"))
WORDING = "not read in the sessions found"
LIMITS = [
    "Only this computer's Claude Code traces are read. Other computers, other tools, and "
    "sessions run with --no-session-persistence or CLAUDE_CODE_SKIP_PROMPT_HISTORY leave "
    "none here.",
    "A read is a Read tool call on a note. Notes printed through the shell, matched by a "
    "search or opened by a script are not counted.",
    "Cost is what Claude Code recorded for whole sessions with a turn in the period; it is "
    "not split by operation.",
]
CODEX = ("Codex sessions are not read: Codex keeps them in its own folder, in another "
         "format.")


# --- places -----------------------------------------------------------------------------

def projects_folder(override=None) -> Path:
    """The folder that holds one trace folder per working directory."""
    if override:
        return Path(override)
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(config) if config else Path.home() / ".claude") / "projects"


def codex_folder(override=None) -> Path:
    if override is not None:
        return Path(override)
    home = os.environ.get("CODEX_HOME")
    return Path(home) if home else Path.home() / ".codex"


@lru_cache(maxsize=8192)
def resolved(path: str) -> str:
    """An absolute path with its real spelling where it exists (no error where it does not)."""
    try:
        return str(Path(path).expanduser().resolve())
    except (OSError, RuntimeError, ValueError):
        return os.path.normpath(path)


def key(path: str) -> str:
    """A path in the form two paths are compared in."""
    return os.path.normcase(resolved(path))


def inside(path_key: str, base_key: str) -> bool:
    return path_key == base_key or path_key.startswith(base_key.rstrip(os.sep) + os.sep)


def last_segment(path: str) -> str:
    return re.split(r"[\\/]", path.rstrip("\\/"))[-1]


def folder_name(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def git_worktrees(root: Path) -> list[str]:
    exe = find_program("git")
    if exe is None:
        return []
    try:
        r = subprocess.run([exe, "-C", str(root), "worktree", "list", "--porcelain"],
                           capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if r.returncode != 0:
        return []
    return [ln[len("worktree "):].strip()
            for ln in r.stdout.decode("utf-8", errors="replace").splitlines()
            if ln.startswith("worktree ")]


def first_cwd(path: Path) -> str | None:
    """The working directory a trace file names first, from its first lines."""
    try:
        with path.open(encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                if i >= PROBE_LINES:
                    break
                if '"cwd"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict) and isinstance(rec.get("cwd"), str) and rec["cwd"]:
                    return rec["cwd"]
    except OSError:
        return None
    return None


def folder_cwds(folder: Path) -> list[str]:
    """The working directories of a trace folder, one per file, from its newest files.

    All of them, not the first: two paths can share a folder name, and which trace is
    newest (or wins a tie of modification times) must not decide whether the folder is read."""
    try:
        files = sorted(folder.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []
    cwds = (first_cwd(f) for f in files[:PROBE_FILES])
    return list(dict.fromkeys(c for c in cwds if c))


def modified_day(path: Path) -> dt.date:
    return dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc).date()


def parse_time(value) -> dt.datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        when = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return when.astimezone(dt.timezone.utc)


# --- one session ------------------------------------------------------------------------

class Turn:
    def __init__(self, op=None):
        self.op = op
        self.first = self.last = None
        self.response = False
        self.tokens = Counter()
        self.reads = Counter()

    def touch(self, when):
        if when is None:
            return
        self.first = when if self.first is None or when < self.first else self.first
        self.last = when if self.last is None or when > self.last else self.last


class Session:
    def __init__(self, sid: str, cwd: str):
        self.sid, self.cwd = sid, cwd
        self.entry = None
        self.inherited = False  # entrypointInherited on any record
        self.sdk_prompt = False  # a prompt with turnOrigin "sdk"
        self.cost = None
        self.turns: dict[str, Turn] = {}

    def turn(self, tid: str, op=None) -> Turn:
        if tid not in self.turns:
            self.turns[tid] = Turn(op)
        return self.turns[tid]


class Reader:
    """Reads the trace files of one base and keeps what the digest reports."""

    def __init__(self, base_keys: list[str], vault: dict[str, str]):
        # Longest first: a worktree inside the base (.claude/worktrees/x) must match before
        # the base itself, or its notes resolve to a path under .claude/ and are lost.
        self.base_keys = sorted(base_keys, key=len, reverse=True)
        self.vault = vault  # casefolded note key -> note key as the vault spells it
        self.skipped = 0
        self.seen_ids: set[str] = set()
        self.first = self.last = None
        self.sessions: list[Session] = []

    def see(self, when):
        if when is None:
            return
        self.first = when if self.first is None or when < self.first else self.first
        self.last = when if self.last is None or when > self.last else self.last

    def records(self, path: Path):
        """(line number, record) for each user, assistant and cost record of a file."""
        try:
            f = path.open(encoding="utf-8", errors="replace")
        except OSError:
            return
        with f:
            for number, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    self.skipped += 1
                    continue
                if not isinstance(rec, dict) or not isinstance(rec.get("type"), str):
                    self.skipped += 1
                    continue
                if rec["type"] in ("user", "assistant", "cost-state"):
                    yield number, rec

    def well_formed(self, rec) -> bool:
        if rec["type"] == "cost-state":
            v = rec.get("totalCostUSD")
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0
        else:
            msg = rec.get("message")
            if not isinstance(msg, dict):
                ok = False
            elif rec["type"] == "user":
                ok = isinstance(msg.get("content"), (str, list))
            else:
                ok = (msg.get("usage") is None or isinstance(msg["usage"], dict)) and \
                     (msg.get("content") is None or isinstance(msg["content"], list))
        if not ok:
            self.skipped += 1
        return ok

    def note_of(self, file_path, cwd) -> str | None:
        if not isinstance(file_path, str) or not file_path:
            return None
        path = file_path
        if not os.path.isabs(path) and isinstance(cwd, str):
            path = os.path.join(cwd, path)
        real = resolved(path)
        real_key = os.path.normcase(real)
        for base in self.base_keys:
            prefix = base.rstrip(os.sep) + os.sep
            if not real_key.startswith(prefix):
                continue
            rel = real[len(prefix):].replace("\\", "/")
            if not rel.casefold().startswith("content/"):
                return None
            rel = rel[len("content/"):]
            if not is_note(rel):
                return None
            note = rel[:-3]
            return self.vault.get(note.casefold(), note)
        return None

    def tools(self, turn: Turn, content, cwd, may_name: bool):
        for block in content or []:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            args = block.get("input") if isinstance(block.get("input"), dict) else {}
            if block.get("name") == "Read":
                note = self.note_of(args.get("file_path"), cwd)
                if note:
                    turn.reads[note] += 1
            elif block.get("name") == "Skill" and may_name and turn.op is None:
                skill = args.get("skill")
                if isinstance(skill, str) and NAME.fullmatch(skill.lstrip("/")):
                    turn.op = "/" + skill.lstrip("/")  # as it is invoked, like a command

    def usage(self, turn: Turn, msg: dict):
        mid = msg.get("id")
        if isinstance(mid, str) and mid:
            if mid in self.seen_ids:
                return
            self.seen_ids.add(mid)
        usage = msg.get("usage") or {}
        for name, field in TOKENS:
            v = usage.get(field)
            if isinstance(v, int) and not isinstance(v, bool) and v > 0:
                turn.tokens[name] += v

    def main_file(self, path: Path, cwd: str) -> Session:
        session = Session(path.stem, cwd)
        current = None
        for number, rec in self.records(path):
            if not self.well_formed(rec):
                continue
            when = parse_time(rec.get("timestamp"))
            self.see(when)
            if session.entry is None and isinstance(rec.get("entrypoint"), str):
                session.entry = rec["entrypoint"]
            if rec.get("entrypointInherited") is True:
                session.inherited = True
            if rec["type"] == "cost-state":
                session.cost = max(session.cost or 0.0, float(rec["totalCostUSD"]))
                continue
            msg = rec["message"]
            if rec["type"] == "user":
                if rec.get("turnOrigin") == HEADLESS_ORIGIN:
                    session.sdk_prompt = True
                content = msg["content"]
                pid = rec.get("promptId")
                if isinstance(pid, str) and pid:
                    current = session.turn(pid)
                elif is_prompt(rec, content):
                    current = session.turn(f"{path.name}:{number}")
                if current is None:
                    continue
                current.touch(when)
                if not rec.get("isMeta") and current.op is None:
                    m = COMMAND.search(text_of(content))
                    if m:
                        current.op = "/" + m.group(1).lstrip("/")
            else:
                if current is None:
                    continue
                current.touch(when)
                current.response = True
                self.usage(current, msg)
                self.tools(current, msg.get("content"), rec.get("cwd"), may_name=True)
        return session

    def subagent_file(self, path: Path, session: Session):
        own = None
        current = None
        for _, rec in self.records(path):
            if rec["type"] == "cost-state" or not self.well_formed(rec):
                continue
            when = parse_time(rec.get("timestamp"))
            self.see(when)
            pid = rec.get("promptId")
            if isinstance(pid, str) and pid in session.turns:
                current = session.turns[pid]
            elif current is None:
                own = own or session.turn(f"{path.name}:subagent", op="(subagent)")
                current = own
            if current is own:
                current.touch(when)
            if rec["type"] == "assistant":
                current.response = True
                self.usage(current, rec["message"])
                self.tools(current, rec["message"].get("content"), rec.get("cwd"),
                           may_name=False)


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content
                     if isinstance(b, dict) and b.get("type") == "text"
                     and isinstance(b.get("text"), str))


def is_prompt(rec: dict, content) -> bool:
    """A user record that opens a turn: typed text, not a tool result or injected text."""
    if rec.get("isMeta") or "toolUseResult" in rec:
        return False
    if isinstance(content, str):
        return True
    return any(isinstance(b, dict) and b.get("type") == "text" for b in content) and \
        not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)


# --- the digest -------------------------------------------------------------------------

def vault_notes(root: Path) -> dict[str, str]:
    content = root / "content"
    notes = {}
    for folder, dirs, files in os.walk(content):
        dirs.sort()
        for name in files:
            rel = (Path(folder) / name).relative_to(content).as_posix()
            if is_note(rel):
                notes[rel[:-3].casefold()] = rel[:-3]
    return notes


def empty(period: dict) -> dict:
    zero = {"runs": 0, **{name: 0 for name, _ in TOKENS}, "seconds": 0}
    return {
        "status": "ok", "reason": None, "period": period,
        "folders": [], "possible_earlier_paths": [],
        "coverage": {"first": None, "last": None, "older_files_skipped": 0,
                     "starts_after_period": False},
        "retention_note": None,
        "sessions": {"total": 0, "interactive": 0, "headless": 0, "by_entrypoint": {}},
        "operations": [], "totals": zero,
        "cost": {"usd": None, "sessions_with_cost": 0, "sessions": 0,
                 "note": "not recorded in the traces found"},
        "reads": {"most_read": [], "notes_in_vault": 0, "not_read_count": 0, "not_read": [],
                  "wording": WORDING},
        "limits": LIMITS, "skipped_lines": 0, "not_read_tools": [],
    }


def digest(root, since: dt.date, until: dt.date, extra_paths=(), projects_dir=None,
           codex_home=None, worktrees=None) -> dict:
    """The digest of the period as one dict. `worktrees` None asks git."""
    root = Path(root)
    out = empty({"since": since.isoformat(), "until": until.isoformat()})
    if (codex_folder(codex_home) / "sessions").is_dir():
        out["not_read_tools"].append(CODEX)
    vault = vault_notes(root)
    out["reads"]["notes_in_vault"] = len(vault)
    projects = projects_folder(projects_dir)
    if not projects.is_dir():
        out["status"] = "no_projects_dir"
        out["reason"] = ("Claude Code keeps no session traces on this computer (it has no "
                         "projects folder), so there is nothing to read.")
        return out

    bases = [resolved(str(root))]
    bases += [str(w) for w in (git_worktrees(root) if worktrees is None else worktrees)]
    bases += [str(p) for p in extra_paths]
    base_keys = list(dict.fromkeys(key(b) for b in bases))
    names = {folder_name(b).casefold() for b in bases} | \
            {folder_name(resolved(b)).casefold() for b in bases}
    root_name = last_segment(resolved(str(root))).casefold()

    candidates, earlier = [], set()
    for folder in sorted(projects.iterdir(), key=lambda p: p.name):
        if not folder.is_dir():
            continue
        cwds = folder_cwds(folder)
        belongs = any(inside(key(cwd), b) for cwd in cwds for b in base_keys)
        if belongs or folder.name.casefold() in names:
            candidates.append(folder)
        else:
            earlier.update(cwd for cwd in cwds if last_segment(cwd).casefold() == root_name)
    out["possible_earlier_paths"] = sorted(earlier)

    reader = Reader(base_keys, vault)
    older = 0
    for folder in candidates:
        for path in sorted(folder.glob("*.jsonl")):
            try:
                if modified_day(path) < since:
                    older += 1
                    continue
            except OSError:
                continue
            cwd = first_cwd(path)
            if cwd is None or not any(inside(key(cwd), b) for b in base_keys):
                continue
            session = reader.main_file(path, cwd)
            subagents = path.with_suffix("") / "subagents"
            if subagents.is_dir():
                for sub in sorted(subagents.glob("*.jsonl")):
                    reader.subagent_file(sub, session)
            reader.sessions.append(session)
    out["skipped_lines"] = reader.skipped
    cov = out["coverage"]
    cov["first"] = reader.first.isoformat() if reader.first else None
    cov["last"] = reader.last.isoformat() if reader.last else None
    cov["older_files_skipped"] = older
    cov["starts_after_period"] = bool(older == 0 and reader.first
                                      and reader.first.date() > since)
    if cov["starts_after_period"]:
        out["retention_note"] = (
            f"The traces found start on {reader.first.date().isoformat()}, after the period "
            "begins. Claude Code deletes session traces older than its cleanupPeriodDays "
            "setting (30 days by default), so earlier sessions may be gone.")

    if not reader.sessions and older == 0:
        out["status"] = "no_base_folder"
        out["reason"] = ("No Claude Code trace folder on this computer belongs to this base "
                         "(its root, a path inside it, its git worktrees or a --path).")
        if earlier:
            out["reason"] += " Possible earlier locations are listed; pass one with --path."
        return out

    def in_period(turn: Turn) -> bool:
        return turn.first is not None and since <= turn.first.date() <= until

    ops: dict[str, Counter] = {}
    reads = Counter()
    entries = Counter()
    folders = Counter()
    costs, counted, headless = [], 0, 0
    for session in reader.sessions:
        turns = [t for t in session.turns.values() if in_period(t)]
        if not turns:
            continue
        counted += 1
        entries[session.entry or "unknown"] += 1
        if ((session.entry or "").startswith(HEADLESS)
                or (session.inherited and session.sdk_prompt)):
            headless += 1
        folders[session.cwd] += 1
        if session.cost is not None:
            costs.append(session.cost)
        for turn in turns:
            if not turn.response:
                continue
            row = ops.setdefault(turn.op or "other", Counter())
            row["runs"] += 1
            row.update(turn.tokens)
            if turn.last and turn.first:
                row["seconds"] += int((turn.last - turn.first).total_seconds())
            reads.update(turn.reads)

    if counted == 0:
        out["status"] = "no_records_in_period"
        out["reason"] = (f"The traces of this base hold no session in {since.isoformat()} "
                         f"to {until.isoformat()}.")
        return out

    fields = ["runs", *(name for name, _ in TOKENS), "seconds"]
    out["operations"] = [{"operation": op, **{f: row[f] for f in fields}}
                         for op, row in sorted(ops.items(), key=lambda kv: (-kv[1]["runs"],
                                                                            kv[0]))]
    out["totals"] = {f: sum(row[f] for row in ops.values()) for f in fields}
    out["sessions"] = {"total": counted, "interactive": counted - headless,
                       "headless": headless, "by_entrypoint": dict(sorted(entries.items()))}
    out["folders"] = [{"cwd": cwd, "sessions": n} for cwd, n in sorted(folders.items())]
    out["cost"] = {
        "usd": round(sum(costs), 4) if costs else None,
        "sessions_with_cost": len(costs), "sessions": counted,
        "note": ("the total Claude Code recorded for these whole sessions" if costs
                 else "not recorded in the traces found"),
    }
    read_keys = {k.casefold() for k in reads}
    not_read = sorted((n for f, n in vault.items() if f not in read_keys), key=str.casefold)
    out["reads"].update({
        "most_read": [{"note": n, "reads": c}
                      for n, c in sorted(reads.items(), key=lambda kv: (-kv[1],
                                                                        kv[0].casefold()))][:TOP],
        "not_read_count": len(not_read), "not_read": not_read[:TOP],
    })
    return out


# --- output -----------------------------------------------------------------------------

def table(out: dict) -> str:
    p = out["period"]
    lines = [f"# Session digest {p['since']} to {p['until']}", ""]
    if out["status"] != "ok":
        lines += [out["reason"], ""]
    cov = out["coverage"]
    if cov["first"]:
        lines.append(f"Traces read: {cov['first'][:10]} to {cov['last'][:10]}; "
                     f"{cov['older_files_skipped']} older trace files skipped.")
    if out["retention_note"]:
        lines.append(out["retention_note"])
    for path in out["possible_earlier_paths"]:
        lines.append(f"Possibly an earlier location of this base, not read: {path} "
                     "(pass it with --path to include it).")
    for note in out["not_read_tools"]:
        lines.append(note)
    if out["skipped_lines"]:
        lines.append(f"Skipped {out['skipped_lines']} trace lines the digest could not read.")
    if out["status"] == "ok":
        s = out["sessions"]
        lines += ["", f"Sessions: {s['total']} ({s['interactive']} interactive, "
                      f"{s['headless']} headless).", "",
                  "| Operation | Runs | Input | Cache read | Cache write | Output | Minutes |",
                  "|---|--:|--:|--:|--:|--:|--:|"]
        for row in out["operations"] + [{"operation": "**total**", **out["totals"]}]:
            lines.append(f"| {row['operation']} | {row['runs']} | {row['input_tokens']} | "
                         f"{row['cache_read_tokens']} | {row['cache_write_tokens']} | "
                         f"{row['output_tokens']} | {round(row['seconds'] / 60, 1)} |")
        c = out["cost"]
        lines += ["", (f"Cost: {c['usd']} USD, {c['note']} ({c['sessions_with_cost']} of "
                       f"{c['sessions']} sessions)." if c["usd"] is not None
                       else f"Cost: {c['note']}.")]
        r = out["reads"]
        lines += ["", "| Note read most | Reads |", "|---|--:|"]
        lines += [f"| {m['note']} | {m['reads']} |" for m in r["most_read"]] or ["| - | - |"]
        lines += ["", f"Notes {r['wording']}: {r['not_read_count']} of {r['notes_in_vault']}."]
        lines += [f"- {n}" for n in r["not_read"]]
    lines += [""] + [f"- {limit}" for limit in out["limits"]]
    return "\n".join(lines) + "\n"


def day(value: str, flag: str) -> dt.date:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
        raise ValueError(f"{flag} must be a date YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{flag} must be a date YYYY-MM-DD") from None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="the vault root (default: here)")
    ap.add_argument("--since", help="first UTC date of the period, YYYY-MM-DD")
    ap.add_argument("--until", help="last UTC date of the period (default: today)")
    ap.add_argument("--days", type=int, help=f"the last N days (default {DEFAULT_DAYS})")
    ap.add_argument("--path", action="append", default=[],
                    help="an earlier location of this base whose traces count (repeatable)")
    ap.add_argument("--projects-dir", help="Claude Code's projects folder, if not the default")
    ap.add_argument("--format", choices=("json", "table"), default="json")
    ap.add_argument("--today", help=argparse.SUPPRESS)  # tests
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(args.root)
    if not (root / "content").is_dir():
        print(f"no content/ folder in {root.resolve()}; run from the vault root",
              file=sys.stderr)
        return 2
    try:
        today = day(args.today, "--today") if args.today else \
            dt.datetime.now(dt.timezone.utc).date()
        until = day(args.until, "--until") if args.until else today
        if args.since and args.days is not None:
            raise ValueError("--since and --days exclude each other")
        if args.days is not None and args.days < 1:
            raise ValueError("--days must be 1 or more")
        since = day(args.since, "--since") if args.since else \
            until - dt.timedelta(days=args.days if args.days is not None else DEFAULT_DAYS)
        if since > until:
            raise ValueError("--since is after --until")
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    out = digest(root, since, until, extra_paths=args.path, projects_dir=args.projects_dir)
    if args.format == "table":
        sys.stdout.write(table(out))
    else:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
