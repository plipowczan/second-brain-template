#!/usr/bin/env python3
"""Every script that starts git, gh, yt-dlp or ffmpeg takes it from an absolute folder of
PATH, never from the current folder, which is a base. Each has its own find_program(),
because a skill must work when another one is deleted; this suite holds the copies together
and skips the skills this base does not have. Run: python -m unittest -v test_find_program"""

import ast
import contextlib
import importlib.util
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILLS = Path(__file__).resolve().parents[2]
COPIES = ("brain-upgrade/scripts/kbtemplate.py", "brain-lint/scripts/metrics.py",
          "brain-review/scripts/review_data.py", "brain-watch/scripts/watch.py",
          "brain-ingest/scripts/yt_fetch.py")


def load(name):
    """The script as a module, with its own folder first on the path, or a skipped test."""
    path = SKILLS / name
    if not path.is_file():
        raise unittest.SkipTest(f"{name} is not installed")
    with mock.patch.object(sys, "path", [str(path.parent)] + sys.path):
        spec = importlib.util.spec_from_file_location(f"find_program_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module     # dataclasses look their module up
        try:
            spec.loader.exec_module(module)
        except ImportError as e:
            raise unittest.SkipTest(f"{name} needs {e.name}")
    return module


def program(folder, name):
    """An executable file `name` in `folder`, as the system finds it, and its full path."""
    path = Path(folder) / (name + (".EXE" if os.name == "nt" else ""))
    path.write_bytes(b"")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


@contextlib.contextmanager
def inside(folder, path):
    """`folder` is the current one and PATH is `path`, in a system that looks there."""
    before = os.getcwd()
    env = {k: v for k, v in os.environ.items() if k.upper() not in
           ("PATH", "PATHEXT", "NODEFAULTCURRENTDIRECTORYINEXEPATH")}
    env["PATH"] = path
    if os.name == "nt":
        env["PATHEXT"] = ".COM;.EXE;.BAT;.CMD"
    os.chdir(folder)
    try:
        with mock.patch.dict(os.environ, env, clear=True):
            yield
    finally:
        os.chdir(before)


class FindProgramTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base, self.bin = Path(tmp.name) / "base", Path(tmp.name) / "bin"
        self.base.mkdir()
        self.bin.mkdir()

    def test_only_absolute_folders_of_path_count(self):
        (self.base / "sub").mkdir()
        for name in ("git", "gh"):
            program(self.base, name)
            program(self.base / "sub", name)
        real = program(self.bin, "git")
        relative = os.pathsep.join(["", ".", "sub", ""])
        for copy in COPIES:
            with self.subTest(copy):
                find = load(copy).find_program
                with inside(self.base, relative):
                    self.assertIsNone(find("git"))
                with inside(self.base, os.pathsep.join([relative, str(self.bin)])):
                    self.assertEqual(find("git").lower(), real.lower())
                    self.assertIsNone(find("gh"))

    @unittest.skipUnless(os.name == "nt", "endings and quoted folders are a Windows matter")
    def test_windows_path(self):
        # An .exe further on beats a .bat, which cmd.exe would run and whose arguments it
        # reads its own way; a program with only a .cmd is still found.
        first = self.bin.parent / "first"
        first.mkdir()
        (first / "git.bat").write_bytes(b"")
        (first / "gh.cmd").write_bytes(b"")
        real = program(self.bin, "git")
        path = os.pathsep.join([str(self.bin.parent / "none"), str(first), f'"{self.bin}"'])
        for copy in COPIES:
            with self.subTest(copy):
                find = load(copy).find_program
                with inside(self.base, path):
                    self.assertEqual(find("git").lower(), real.lower())
                    self.assertEqual(find("gh").lower(), str(first / "gh.cmd").lower())

    def test_the_copies_are_the_same(self):
        texts = {}
        for copy in COPIES:
            path = SKILLS / copy
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                found = [ast.get_source_segment(text, n) for n in ast.parse(text).body
                         if isinstance(n, ast.FunctionDef) and n.name == "find_program"]
                texts[copy] = found
        first = texts[COPIES[0]]
        self.assertEqual(len(first), 1)
        self.assertEqual(texts, dict.fromkeys(texts, first))


class StartedByFullPathTest(unittest.TestCase):
    """What the scripts hand to subprocess is the path find_program gave them."""

    CALLS = {
        "brain-upgrade/scripts/kbtemplate.py": lambda m: m.git(Path.cwd(), "status"),
        "brain-lint/scripts/metrics.py": lambda m: m._git(["status"]),
        "brain-review/scripts/review_data.py": lambda m: m.git(Path.cwd(), "status"),
        "brain-review/scripts/session_digest.py": lambda m: m.git_worktrees(Path.cwd()),
        "brain-watch/scripts/watch.py": lambda m: m.GitHub().get("rate_limit"),
    }

    def test_full_path_or_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for copy, call in self.CALLS.items():
                name = "gh" if "watch" in copy else "git"
                with self.subTest(copy):
                    module = load(copy)
                    program(tmp, name)
                    done = mock.Mock(returncode=0, stdout=b"", stderr=b"")
                    if name == "gh":
                        done.stdout = done.stderr = ""
                    with mock.patch.object(module.subprocess, "run", return_value=done) as run:
                        with inside(tmp, tmp):
                            call(module)
                        self.assertTrue(os.path.isabs(run.call_args[0][0][0]), run.call_args)
                        run.reset_mock()
                        with inside(tmp, "."), contextlib.suppress(OSError), \
                                mock.patch("urllib.request.urlopen", side_effect=OSError):
                            call(module)
                        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
