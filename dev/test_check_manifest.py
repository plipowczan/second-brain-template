#!/usr/bin/env python3
"""Tests for dev/check_manifest.py. Run: python -m unittest -v (from dev/)."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPT = HERE / "check_manifest.py"
sys.path.insert(0, str(ROOT / ".claude" / "skills" / "brain-upgrade" / "scripts"))

import planner  # noqa: E402


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


class CheckManifestTest(unittest.TestCase):
    HOOK = ".githooks/pre-commit"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "copy"
        # A temp copy of the tracked (and staged) tree, as working-tree content.
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached"],
                               capture_output=True, text=True, check=True).stdout.split("\0")
        for f in filter(None, files):
            src = ROOT / f
            if src.is_file():
                dst = self.repo / f
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        # A copy lost the modes, and on Windows `git add` never had them.
        git(self.repo, "update-index", "--chmod=+x", "--", self.HOOK)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self):
        return subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.repo)],
                              capture_output=True, text=True)

    def test_copy_passes(self):
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_unclassified_root_file_named(self):
        (self.repo / "NOTES.txt").write_text("stray\n", encoding="utf-8")
        git(self.repo, "add", "NOTES.txt")
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("NOTES.txt", r.stdout)

    def test_duplicated_fixed_named(self):
        cl = self.repo / "CHANGELOG.md"
        text = cl.read_text(encoding="utf-8")
        # The newest block: [Unreleased] between releases, [X.Y.Z] on a release commit.
        head = re.search(r"^## \[([^\]]+)\].*\n", text, re.MULTILINE)
        dup = "\n### Fixed\n- one\n\n### Fixed\n- two\n"
        cl.write_text(text[:head.end()] + dup + text[head.end():], encoding="utf-8")
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn(f"[{head.group(1)}] has ### Fixed more than once", r.stdout)

    def test_version_mismatch_and_package_version(self):
        man = self.repo / ".kb-manifest.json"
        man.write_text(man.read_text(encoding="utf-8").replace('"version": "', '"version": "9', 1),
                       encoding="utf-8")
        pkg = self.repo / "package.json"
        pkg.write_text(pkg.read_text(encoding="utf-8").replace('"private"', '"version": "1.0.0",\n  "private"'),
                       encoding="utf-8")
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("version:", r.stdout)
        self.assertIn('package.json: remove the "version" field', r.stdout)

    def test_listed_but_not_tracked_as_executable(self):
        git(self.repo, "update-index", "--chmod=-x", "--", self.HOOK)
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn(f"executable: {self.HOOK} is listed", r.stdout)
        self.assertIn("--chmod=+x", r.stdout)

    def test_tracked_as_executable_but_not_listed(self):
        git(self.repo, "update-index", "--chmod=+x", "--", "schema.yml")
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("executable: schema.yml is tracked as executable but not listed", r.stdout)

    def test_listed_path_that_is_not_tracked(self):
        man = self.repo / ".kb-manifest.json"
        data = json.loads(man.read_text(encoding="utf-8"))
        data["executable"].append(".githooks/gone")
        man.write_text(json.dumps(data), encoding="utf-8")
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("executable: .githooks/gone is listed", r.stdout)

    # graft (a code-index MCP server) appends exactly these lines to a .gitignore that
    # has no rule for its folder, and leaves one that has it alone.
    GRAFT_LINES = ("\n# graft's local graph cache — regenerable, not committed "
                   "(run `graft build`).\n/graft/\n")

    def ignored_by(self, path):
        """The file whose rule makes git ignore `path` in the copy, or None: the reading
        the check itself uses."""
        rule = planner.ignore_rule(self.repo, path)
        return rule["file"] if rule else None

    def test_graft_folder_is_ignored_by_the_template_gitignore(self):
        self.assertEqual(self.ignored_by("graft/INDEX.md"), ".gitignore")

    def test_gitignore_ends_with_graft_own_lines(self):
        # A base whose .gitignore graft already extended then equals the template's file.
        # A release that changes .gitignore elsewhere: keep these lines last, and say in
        # its CHANGELOG entry that `overwrite` is safe for a base whose only local
        # difference is graft's lines (they are in the new file).
        text = (self.repo / ".gitignore").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertTrue(text.endswith(self.GRAFT_LINES), text[-200:])

    def test_excluded_folder_without_a_rule_is_named(self):
        gi = self.repo / ".gitignore"
        text = gi.read_bytes().decode("utf-8").replace("\r\n", "\n")
        gi.write_bytes(text.replace(self.GRAFT_LINES, "\n").encode("utf-8"))
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("gitignore: graft/ is excluded by .kb-manifest.json", r.stdout)

    def test_a_rule_outside_the_template_gitignore_does_not_count(self):
        gi = self.repo / ".gitignore"
        text = gi.read_bytes().decode("utf-8").replace("\r\n", "\n")
        gi.write_bytes(text.replace(self.GRAFT_LINES, "\n").encode("utf-8"))
        exclude = self.repo / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        exclude.write_text("/graft/\n", encoding="utf-8")
        self.assertEqual(self.ignored_by("graft/INDEX.md"), ".git/info/exclude")
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("gitignore: graft/", r.stdout)

    def test_backup_folder_of_a_base_without_git_is_exempt(self):
        # brain-upgrade makes .kb-upgrade-backup/ only where there is no git.
        self.assertIsNone(self.ignored_by(".kb-upgrade-backup/0.6.0-x/backup.json"))
        r = self.check()
        self.assertNotIn(".kb-upgrade-backup", r.stdout)


if __name__ == "__main__":
    unittest.main()
