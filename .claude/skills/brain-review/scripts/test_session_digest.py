"""Tests for session_digest.py. Run: python -m unittest test_session_digest (from this folder).

Every trace here is made up and written to a temporary folder in the shape Claude Code
uses: one JSON-lines file per session under projects/<folder>/, subagents under
<session>/subagents/. Invented names only; no real trace is read."""

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import session_digest as sd  # noqa: E402

TODAY = dt.date(2026, 12, 7)
SECRET_PROMPT = "how do I pay Zorblax Holdings"
SECRET_OUTPUT = "zorblax tool output text"
SECRET_ANSWER = "zorblax answer text"


def folder_name(path: Path) -> str:
    """The folder name Claude Code gives a working directory (observed, undocumented)."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def ts(day: str, hms: str = "10:00:00") -> str:
    return f"{day}T{hms}.000Z"


class Trace:
    """Builds the records of one session."""

    def __init__(self, sid: str, cwd: Path, entry: str = "cli"):
        self.sid, self.cwd, self.entry = sid, str(cwd), entry
        self.records = []

    def _base(self, kind, when, **extra):
        rec = {"type": kind, "timestamp": when, "sessionId": self.sid, "cwd": self.cwd,
               "entrypoint": self.entry}
        rec.update(extra)
        self.records.append(rec)
        return self

    def prompt(self, when, pid, text=SECRET_PROMPT, **extra):
        return self._base("user", when, promptId=pid,
                          message={"role": "user", "content": text}, **extra)

    def command(self, when, pid, name, args=SECRET_PROMPT):
        text = (f"<command-message>{name.lstrip('/')}</command-message>\n"
                f"<command-name>{name}</command-name>\n<command-args>{args}</command-args>")
        return self._base("user", when, promptId=pid, message={"role": "user", "content": text})

    def answer(self, when, mid, inp=10, out=5, cread=100, cwrite=20, tools=(), lines=1):
        usage = {"input_tokens": inp, "output_tokens": out,
                 "cache_read_input_tokens": cread, "cache_creation_input_tokens": cwrite}
        blocks = [{"type": "text", "text": SECRET_ANSWER}]
        for i, (name, args) in enumerate(tools):
            blocks.append({"type": "tool_use", "id": f"{mid}-t{i}", "name": name, "input": args})
        # Claude Code writes one line per content block, each repeating the usage; `lines`
        # adds copies of the text block to reach that many lines.
        for block in blocks + [blocks[0]] * max(0, lines - len(blocks)):
            self._base("assistant", when, message={"id": mid, "model": "model-x", "role": "assistant",
                                                   "content": [block], "usage": usage})
        return self

    def result(self, when, pid):
        return self._base("user", when, promptId=pid, toolUseResult={"stdout": SECRET_OUTPUT},
                          message={"role": "user", "content": [
                              {"type": "tool_result", "tool_use_id": "x", "content": SECRET_OUTPUT}]})

    def cost(self, total):
        self.records.append({"type": "cost-state", "sessionId": self.sid, "totalCostUSD": total})
        return self

    def raw(self, line: str):
        self.records.append(line)
        return self

    def write(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as f:
            for rec in self.records:
                f.write((rec if isinstance(rec, str) else json.dumps(rec)) + "\n")
        return path


def read(base: Path, *parts) -> tuple:
    p = base.joinpath("content", *parts)
    return ("Read", {"file_path": str(p)})


class DigestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "kb-base"
        for note in ("FOOD/Bread.md", "FOOD/Soup.md", "FOOD/Cake.md", "REF/Guide.md"):
            p = self.root / "content" / note
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("---\ntitle: x\n---\n", encoding="utf-8")
        for skipped in ("_outputs/answers/2026-12-07_x.md", "_raw/inbox/src.md",
                        "_indexes/catalog.md", "WRITING_STYLE.md"):
            p = self.root / "content" / skipped
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("x", encoding="utf-8")
        self.projects = self.tmp / "claude" / "projects"
        self.projects.mkdir(parents=True)
        self.codex = self.tmp / "codex-home"  # absent unless a test creates it

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def session(self, trace: Trace, cwd: Path = None) -> Path:
        folder = self.projects / folder_name(cwd or Path(trace.cwd))
        return trace.write(folder / f"{trace.sid}.jsonl")

    def digest(self, since="2026-12-01", until="2026-12-07", paths=(), worktrees=None):
        return sd.digest(self.root, dt.date.fromisoformat(since), dt.date.fromisoformat(until),
                         extra_paths=list(paths), projects_dir=self.projects,
                         codex_home=self.codex, worktrees=worktrees)


class TestFinding(DigestCase):
    def test_root_inside_and_worktree_are_counted(self):
        self.session(Trace("s-root", self.root).command(ts("2026-12-02"), "p1", "/b:qa")
                     .answer(ts("2026-12-02", "10:00:05"), "m1"))
        inside = self.root / ".claude" / "worktrees" / "feature"
        self.session(Trace("s-inside", inside).prompt(ts("2026-12-03"), "p2")
                     .answer(ts("2026-12-03", "10:00:05"), "m2"))
        wt = self.tmp / "kb-base-wt"
        self.session(Trace("s-wt", wt).prompt(ts("2026-12-04"), "p3")
                     .answer(ts("2026-12-04", "10:00:05"), "m3"))
        out = self.digest(worktrees=[wt])
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["sessions"]["total"], 3)

    def test_colliding_folder_name_with_other_cwd_is_not_counted(self):
        other = self.tmp / "kb_base"  # same folder name as kb-base
        self.session(Trace("s-other", other).prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:05"), "m1"), cwd=self.root)
        self.session(Trace("s-root", self.root).prompt(ts("2026-12-02"), "p2")
                     .answer(ts("2026-12-02", "10:00:05"), "m2"))
        out = self.digest(worktrees=[])
        self.assertEqual(out["sessions"]["total"], 1)

    def test_folder_shared_with_a_newer_outside_trace_is_still_read(self):
        # <base>/content and a sibling <base>-content get one folder name, which is not the
        # base's. The sibling's trace is the newest there; the base's session still counts.
        inside = self.root / "content"
        sibling = self.tmp / "kb-base-content"
        mine = self.session(Trace("s-mine", inside).prompt(ts("2026-12-02"), "p1")
                            .answer(ts("2026-12-02", "10:00:05"), "m1"))
        theirs = self.session(Trace("s-theirs", sibling).prompt(ts("2026-12-02"), "p2")
                              .answer(ts("2026-12-02", "10:00:05"), "m2"), cwd=inside)
        self.assertEqual(mine.parent, theirs.parent)
        now = time.time()
        os.utime(mine, (now - 60, now - 60))
        os.utime(theirs, (now, now))
        out = self.digest(worktrees=[])
        self.assertEqual(out["sessions"]["total"], 1)
        self.assertEqual(out["folders"], [{"cwd": str(inside), "sessions": 1}])

    def test_earlier_location_is_named_not_counted_until_passed(self):
        old = self.tmp / "old-place" / "kb-base"
        self.session(Trace("s-old", old).prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:05"), "m1"))
        out = self.digest(worktrees=[])
        self.assertEqual(out["status"], "no_base_folder")
        self.assertEqual(out["possible_earlier_paths"], [str(old)])
        out = self.digest(paths=[old], worktrees=[])
        self.assertEqual(out["sessions"]["total"], 1)
        self.assertEqual(out["possible_earlier_paths"], [])

    def test_git_worktree_list_is_read(self):
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        def git(*args, cwd=self.root):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            *args], cwd=cwd, check=True, capture_output=True)
        git("init", "-q")
        git("add", "-A")
        git("commit", "-q", "-m", "init")
        wt = self.tmp / "elsewhere-wt"
        git("worktree", "add", "-q", str(wt), "-b", "side")
        self.session(Trace("s-wt", wt).prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:05"), "m1"))
        out = self.digest()  # worktrees from git
        self.assertEqual(out["sessions"]["total"], 1)

    def test_config_dir_env_moves_the_projects_folder(self):
        moved = self.tmp / "moved-config"
        (moved / "projects").mkdir(parents=True)
        old = os.environ.get("CLAUDE_CONFIG_DIR")
        os.environ["CLAUDE_CONFIG_DIR"] = str(moved)
        try:
            self.assertEqual(sd.projects_folder(None), moved / "projects")
        finally:
            if old is None:
                del os.environ["CLAUDE_CONFIG_DIR"]
            else:
                os.environ["CLAUDE_CONFIG_DIR"] = old
        self.assertEqual(sd.projects_folder(self.projects), self.projects)


class TestCounting(DigestCase):
    def test_operations_tokens_time_and_repeated_usage(self):
        t = Trace("s1", self.root)
        t.command(ts("2026-12-02", "10:00:00"), "p1", "/b:qa")
        t.answer(ts("2026-12-02", "10:00:10"), "m1", inp=10, out=5, cread=100, cwrite=20,
                 tools=[read(self.root, "FOOD", "Bread.md")], lines=3)
        t.result(ts("2026-12-02", "10:00:11"), "p1")
        t.answer(ts("2026-12-02", "10:00:30"), "m2", inp=1, out=2, cread=3, cwrite=4)
        t.prompt(ts("2026-12-02", "11:00:00"), "p2")
        t.answer(ts("2026-12-02", "11:00:05"), "m3", tools=[("Skill", {"skill": "brain-ingest"})])
        t.prompt(ts("2026-12-02", "12:00:00"), "p3")
        t.answer(ts("2026-12-02", "12:00:02"), "m4")
        t.command(ts("2026-12-02", "13:00:00"), "p4", "/clear")  # no response: not an operation
        self.session(t)
        out = self.digest(worktrees=[])
        ops = {o["operation"]: o for o in out["operations"]}
        self.assertEqual(set(ops), {"/b:qa", "/brain-ingest", "other"})
        qa = ops["/b:qa"]
        self.assertEqual(qa["runs"], 1)
        self.assertEqual((qa["input_tokens"], qa["output_tokens"], qa["cache_read_tokens"],
                          qa["cache_write_tokens"]), (11, 7, 103, 24))  # m1 counted once
        self.assertEqual(qa["seconds"], 30)
        self.assertEqual(out["totals"]["runs"], 3)

    def test_subagent_counts_toward_its_session_and_turn(self):
        t = Trace("s1", self.root)
        t.command(ts("2026-12-02"), "p1", "/b:qa")
        t.answer(ts("2026-12-02", "10:00:05"), "m1", inp=1, out=1, cread=0, cwrite=0)
        main = self.session(t)
        sub = Trace("s1", self.root)
        sub.prompt(ts("2026-12-02", "10:00:06"), "p1", text="task for the agent")
        sub.answer(ts("2026-12-02", "10:00:08"), "m-sub", inp=50, out=5, cread=0, cwrite=0,
                   tools=[read(self.root, "FOOD", "Soup.md"), read(self.root, "FOOD", "Cake.md")])
        sub.write(main.parent / "s1" / "subagents" / "agent-a1.jsonl")
        out = self.digest(worktrees=[])
        qa = {o["operation"]: o for o in out["operations"]}["/b:qa"]
        self.assertEqual(qa["input_tokens"], 51)
        read_notes = {r["note"] for r in out["reads"]["most_read"]}
        self.assertEqual(read_notes, {"FOOD/Soup", "FOOD/Cake"})

    def test_command_and_skill_call_of_one_name_share_a_row(self):
        # `claude -p "/b:review"` can reach the command through the Skill tool, with no
        # <command-name> in the prompt (seen in the trial, task 6.3).
        self.session(Trace("s1", self.root).command(ts("2026-12-02"), "p1", "/b:review")
                     .answer(ts("2026-12-02", "10:00:01"), "m1"))
        self.session(Trace("s2", self.root, "sdk-cli").prompt(ts("2026-12-02"), "p2")
                     .answer(ts("2026-12-02", "10:00:01"), "m2",
                             tools=[("Skill", {"skill": "b:review"})]))
        ops = {o["operation"]: o["runs"] for o in self.digest(worktrees=[])["operations"]}
        self.assertEqual(ops, {"/b:review": 2})

    def test_interactive_and_headless(self):
        self.session(Trace("s1", self.root, "cli").prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:01"), "m1"))
        self.session(Trace("s2", self.root, "sdk-cli").prompt(ts("2026-12-02"), "p2")
                     .answer(ts("2026-12-02", "10:00:01"), "m2"))
        self.session(Trace("s3", self.root, "claude-desktop").prompt(ts("2026-12-03"), "p3")
                     .answer(ts("2026-12-03", "10:00:01"), "m3"))
        # `claude -p` started from inside a desktop session inherits its entrypoint; its
        # prompts carry turnOrigin "sdk" (seen in the trial, task 6.1).
        self.session(Trace("s4", self.root, "claude-desktop")
                     .prompt(ts("2026-12-03"), "p4", turnOrigin="sdk", entrypointInherited=True)
                     .answer(ts("2026-12-03", "10:00:01"), "m4"))
        # A desktop session whose first message the app sent through the SDK (a session
        # started from another session), then typed turns: interactive.
        self.session(Trace("s5", self.root, "claude-desktop")
                     .prompt(ts("2026-12-03"), "p5", turnOrigin="sdk")
                     .answer(ts("2026-12-03", "10:00:01"), "m5")
                     .prompt(ts("2026-12-03", "10:05:00"), "p6", turnOrigin="human")
                     .answer(ts("2026-12-03", "10:05:01"), "m6"))
        s = self.digest(worktrees=[])["sessions"]
        self.assertEqual((s["total"], s["interactive"], s["headless"]), (5, 3, 2))
        self.assertEqual(s["by_entrypoint"], {"claude-desktop": 3, "cli": 1, "sdk-cli": 1})

    def test_cost_only_where_recorded(self):
        self.session(Trace("s1", self.root).prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:01"), "m1").cost(0.25).cost(0.5))
        self.session(Trace("s2", self.root).prompt(ts("2026-12-02"), "p2")
                     .answer(ts("2026-12-02", "10:00:01"), "m2"))
        cost = self.digest(worktrees=[])["cost"]
        self.assertEqual(cost["usd"], 0.5)
        self.assertEqual((cost["sessions_with_cost"], cost["sessions"]), (1, 2))

    def test_no_cost_recorded(self):
        self.session(Trace("s1", self.root).prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:01"), "m1"))
        cost = self.digest(worktrees=[])["cost"]
        self.assertIsNone(cost["usd"])
        self.assertIn("not recorded", cost["note"])

    def test_reads_most_and_not_read(self):
        t = Trace("s1", self.root)
        t.prompt(ts("2026-12-02"), "p1")
        t.answer(ts("2026-12-02", "10:00:01"), "m1", tools=[
            read(self.root, "FOOD", "Bread.md"), read(self.root, "FOOD", "Bread.md"),
            read(self.root, "REF", "Guide.md"), read(self.root, "_indexes", "catalog.md"),
            read(self.root, "_outputs", "answers", "2026-12-07_x.md"),
            ("Bash", {"command": "cat content/FOOD/Cake.md"})])
        self.session(t)
        reads = self.digest(worktrees=[])["reads"]
        self.assertEqual(reads["most_read"], [{"note": "FOOD/Bread", "reads": 2},
                                              {"note": "REF/Guide", "reads": 1}])
        self.assertEqual(reads["notes_in_vault"], 4)
        self.assertEqual(reads["not_read"], ["FOOD/Cake", "FOOD/Soup"])
        self.assertEqual(reads["not_read_count"], 2)
        self.assertIn("not read in the sessions found", reads["wording"])
        self.assertNotIn("never read", json.dumps(reads))

    def test_reads_in_a_worktree_inside_the_base_are_counted(self):
        inside = self.root / ".claude" / "worktrees" / "feature"
        note = inside / "content" / "FOOD" / "Bread.md"
        note.parent.mkdir(parents=True)
        note.write_text("---\ntitle: x\n---\n", encoding="utf-8")
        t = Trace("s1", inside)
        t.prompt(ts("2026-12-02"), "p1")
        t.answer(ts("2026-12-02", "10:00:01"), "m1", tools=[read(inside, "FOOD", "Bread.md")])
        self.session(t)
        reads = self.digest(worktrees=[inside])["reads"]
        self.assertEqual(reads["most_read"], [{"note": "FOOD/Bread", "reads": 1}])
        self.assertNotIn("FOOD/Bread", reads["not_read"])

    def test_period_filters_turns(self):
        t = Trace("s1", self.root)
        t.prompt(ts("2026-11-20"), "p0").answer(ts("2026-11-20", "10:00:01"), "m0")
        t.prompt(ts("2026-12-02"), "p1").answer(ts("2026-12-02", "10:00:01"), "m1")
        self.session(t)
        out = self.digest(worktrees=[])
        self.assertEqual(out["totals"]["runs"], 1)


class TestWhatItSays(DigestCase):
    def test_no_projects_folder(self):
        shutil.rmtree(self.projects)
        out = self.digest(worktrees=[])
        self.assertEqual(out["status"], "no_projects_dir")
        self.assertTrue(out["reason"])

    def test_no_folder_for_the_base(self):
        self.session(Trace("s1", self.tmp / "unrelated").prompt(ts("2026-12-02"), "p1"))
        out = self.digest(worktrees=[])
        self.assertEqual(out["status"], "no_base_folder")

    def test_no_records_in_the_period(self):
        self.session(Trace("s1", self.root).prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:01"), "m1"))
        out = self.digest(since="2026-12-05", worktrees=[])
        self.assertEqual(out["status"], "no_records_in_period")

    def test_traces_starting_after_the_period_name_the_retention(self):
        self.session(Trace("s1", self.root).prompt(ts("2026-12-05"), "p1")
                     .answer(ts("2026-12-05", "10:00:01"), "m1"))
        out = self.digest(since="2026-10-08", worktrees=[])
        self.assertTrue(out["coverage"]["starts_after_period"])
        self.assertIn("cleanupPeriodDays", out["retention_note"])

    def test_old_files_are_skipped_unread_and_lift_the_retention_note(self):
        old = self.session(Trace("s0", self.root).raw("{not json"))
        stamp = dt.datetime(2026, 10, 1, tzinfo=dt.timezone.utc).timestamp()
        os.utime(old, (stamp, stamp))
        self.session(Trace("s1", self.root).prompt(ts("2026-12-05"), "p1")
                     .answer(ts("2026-12-05", "10:00:01"), "m1"))
        out = self.digest(since="2026-11-01", worktrees=[])
        self.assertEqual(out["skipped_lines"], 0)  # the old file was never opened
        self.assertEqual(out["coverage"]["older_files_skipped"], 1)
        self.assertFalse(out["coverage"]["starts_after_period"])
        self.assertIsNone(out["retention_note"])

    def test_codex_named_not_opened(self):
        (self.codex / "sessions").mkdir(parents=True)
        (self.codex / "sessions" / "rollout.jsonl").write_text("{broken", encoding="utf-8")
        self.session(Trace("s1", self.root).prompt(ts("2026-12-02"), "p1")
                     .answer(ts("2026-12-02", "10:00:01"), "m1"))
        out = self.digest(worktrees=[])
        self.assertTrue(any("Codex" in n for n in out["not_read_tools"]))
        self.assertEqual(out["skipped_lines"], 0)
        out_none = sd.digest(self.root, dt.date(2026, 12, 1), TODAY, projects_dir=self.projects,
                             codex_home=self.tmp / "no-codex", worktrees=[])
        self.assertEqual(out_none["not_read_tools"], [])

    def test_unreadable_lines_are_skipped_and_counted(self):
        t = Trace("s1", self.root)
        t.prompt(ts("2026-12-02"), "p1")
        t.answer(ts("2026-12-02", "10:00:01"), "m1")
        t.raw('{"type": "assistant", "timestamp": "2026-12-02T10:00:02.000Z", '
              '"message": {"id": "m9", "usage": "lots"}}')
        t.raw('{"type": "brand-new-kind", "timestamp": "2026-12-02T10:00:03.000Z"}')
        t.raw('{"type": "user", "message": {"content": "trunc')
        self.session(t)
        out = self.digest(worktrees=[])
        self.assertEqual(out["skipped_lines"], 2)
        self.assertEqual(out["totals"]["runs"], 1)


class TestCommandLine(DigestCase):
    def run_cli(self, *args):
        env = dict(os.environ, CODEX_HOME=str(self.codex))
        return subprocess.run([sys.executable, str(HERE / "session_digest.py"), "--root",
                               str(self.root), "--projects-dir", str(self.projects), *args],
                              capture_output=True, text=True, encoding="utf-8", env=env)

    def snapshot(self):
        return sorted((str(p), p.stat().st_mtime_ns) for p in self.tmp.rglob("*"))

    def test_prints_no_content_and_writes_nothing(self):
        t = Trace("s1", self.root)
        t.command(ts("2026-12-02"), "p1", "/b:qa")
        t.answer(ts("2026-12-02", "10:00:01"), "m1", tools=[read(self.root, "FOOD", "Bread.md")])
        t.result(ts("2026-12-02", "10:00:02"), "p1")
        t.prompt(ts("2026-12-02", "11:00:00"), "p2")
        t.answer(ts("2026-12-02", "11:00:01"), "m2")
        self.session(t)
        before = self.snapshot()
        for fmt in ("json", "table"):
            r = self.run_cli("--since", "2026-12-01", "--until", "2026-12-07", "--format", fmt)
            self.assertEqual(r.returncode, 0, r.stderr)
            for secret in ("Zorblax", "zorblax", SECRET_OUTPUT, SECRET_ANSWER):
                self.assertNotIn(secret, r.stdout)
            self.assertIn("/b:qa", r.stdout)
            self.assertIn("FOOD/Bread", r.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_bad_date_is_refused(self):
        r = self.run_cli("--since", "yesterday")
        self.assertEqual(r.returncode, 2)

    def test_no_content_folder(self):
        shutil.rmtree(self.root / "content")
        r = self.run_cli("--days", "7")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
