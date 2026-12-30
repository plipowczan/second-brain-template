#!/usr/bin/env python3
"""Unit tests for sources.py: directory, git, zip and download sources. No test touches
the network: downloads go through a stub opener. Run: python -m unittest -v"""

import json
import os
import shutil
import unittest
import urllib.error
from pathlib import Path

import fixtures as fx
import kbtemplate as kt
import sources


class DirSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fx.TempDir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_plain_directory(self):
        root = fx.write_tree(self.tmp.path / "rel", fx.template("0.2.0", {
            "graft/cache.bin": b"\0x", ".claude/settings.local.json": "{}",
            ".claude/skills/demo/scripts/__pycache__/tool.cpython-313.pyc": b"\0pyc",
            "STRAY.txt": "x"}))
        src = sources.resolve(str(root))
        self.assertEqual((src.kind, src.version, src.commit), ("dir", "0.2.0", None))
        owned = src.owned()
        for stray in ("graft/cache.bin", ".claude/settings.local.json",
                      ".claude/skills/demo/scripts/__pycache__/tool.cpython-313.pyc"):
            self.assertNotIn(stray, owned)
        ignored = src.by_class()[None]
        self.assertIn("STRAY.txt", ignored)
        self.assertIn("graft/cache.bin", ignored)

    def test_missing_manifest(self):
        root = fx.write_tree(self.tmp.path / "old", {"README.md": b"x"})
        with self.assertRaises(kt.TemplateError):
            sources.resolve(str(root))

    def test_no_such_source(self):
        with self.assertRaises(kt.TemplateError):
            sources.resolve(str(self.tmp.path / "nope"))

    # --- links (tighten-source-and-privacy-checks): what they lead to is not the source's

    def linked(self, *links):
        """A template folder with links at these paths, each to a file or folder outside it."""
        root = fx.write_tree(self.tmp.path / f"rel{len(list(self.tmp.path.iterdir()))}",
                             fx.template("0.2.0"))
        outside = fx.write_tree(self.tmp.path / f"{root.name}-outside", {"x.md": b"outside"})
        for path in links:
            link, folder = root / path.rstrip("/"), path.endswith("/")
            if folder and link.exists():
                shutil.rmtree(link)
            elif link.exists():
                link.unlink()
            link.parent.mkdir(parents=True, exist_ok=True)
            fx.link(self, link, outside if folder else outside / "x.md")
        return root

    def test_link_in_place_of_a_template_path(self):
        # A file, a folder of template files, a folder above them, and a new name among them.
        for path in (".claude/hooks/hook.py", ".claude/hooks/", ".github/", ".claude/", "content/",
                     ".claude/skills/demo/more.md", ".claude/skills/demo/more/"):
            with self.subTest(path):
                root = self.linked(path)
                with self.assertRaises(kt.TemplateError) as cm:
                    sources.resolve(str(root))
                self.assertIn(f"{path.rstrip('/')} is a link or junction", str(cm.exception))

    def test_link_the_manifest_leaves_out(self):
        root = self.linked("graft/", "mine.txt", ".claude/skills/demo/__pycache__/")
        src = sources.resolve(str(root))
        self.assertEqual(set(src.files), set(fx.template("0.2.0")))


class GitSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fx.TempDir()
        self.repo = self.tmp.path / "tpl"
        fx.git_init(self.repo)
        self.tagged = fx.commit_tree(self.repo, fx.template("0.2.0"), "release", tag="v0.2.0")

    def tearDown(self):
        self.tmp.cleanup()

    def test_defaults_to_the_version_tag(self):
        fx.commit_tree(self.repo, fx.template("0.2.0", {".claude/hooks/hook.py": "print('next')\n"}),
                       "after the release")
        src = sources.resolve(str(self.repo))
        self.assertEqual((src.kind, src.ref, src.commit), ("git", "v0.2.0", self.tagged))
        self.assertTrue(src.release)
        self.assertEqual(src.files[".claude/hooks/hook.py"], b"print('hook v1')\n")
        self.assertEqual(src.warnings, [])

    def test_head_without_tag_warns(self):
        fx.commit_tree(self.repo, fx.template("0.3.0"), "bump without tag")
        src = sources.resolve(str(self.repo))
        self.assertEqual(src.ref, "HEAD")
        self.assertFalse(src.release)
        self.assertTrue(any("not a release" in w for w in src.warnings))

    def test_untracked_and_ignored_files_never_used(self):
        (self.repo / "untracked.txt").write_text("x", encoding="utf-8")
        (self.repo / ".claude/skills/demo/scripts/__pycache__").mkdir(parents=True)
        (self.repo / ".claude/skills/demo/scripts/__pycache__/t.pyc").write_bytes(b"\0")
        (self.repo / ".claude/hooks/hook.py").write_text("dirty\n", encoding="utf-8")
        src = sources.resolve(str(self.repo))
        self.assertNotIn("untracked.txt", src.files)
        self.assertNotIn(".claude/skills/demo/scripts/__pycache__/t.pyc", src.files)
        self.assertEqual(src.files[".claude/hooks/hook.py"], b"print('hook v1')\n")

    def test_export_ignore_applies(self):
        fx.commit_tree(self.repo, fx.template("0.2.0", {
            ".gitattributes": "/openspec export-ignore\n/CONTRIBUTING.md export-ignore\n"}),
            "export-ignore")
        src = sources.resolve(str(self.repo), ref="HEAD")
        self.assertNotIn("CONTRIBUTING.md", src.files)
        self.assertNotIn("openspec/config.yaml", src.files)

    def test_explicit_ref_and_to(self):
        fx.commit_tree(self.repo, fx.template("0.3.0"), "next", tag="v0.3.0")
        self.assertEqual(sources.resolve(str(self.repo), to="0.2.0").commit, self.tagged)
        self.assertEqual(sources.resolve(str(self.repo), ref="v0.2.0").version, "0.2.0")


    # --- read through a copy (tighten-source-and-privacy-checks, D1)

    def test_linked_working_tree(self):
        later = fx.commit_tree(self.repo, fx.template("0.3.0"), "later")
        tree = self.tmp.path / "linked"
        fx.git(self.repo, "worktree", "add", "-q", "--detach", str(tree), later)
        fx.git(self.repo, "checkout", "-q", "v0.2.0")
        fx.git(self.repo, "remote", "add", "origin", "https://example.com/kb-template.git")
        src = sources.resolve(str(tree))
        self.assertEqual((src.kind, src.ref, src.commit), ("git", "HEAD", later))
        self.assertEqual(src.origin_url, "https://example.com/kb-template.git")
        self.assertEqual(sources.resolve(str(tree), to="0.2.0").commit, self.tagged)

    def test_branch_the_clone_only_tracks(self):
        clone = self.tmp.path / "clone"
        fx.git(self.tmp.path, "clone", "-q", str(self.repo), str(clone))
        later = fx.commit_tree(self.repo, fx.template("0.3.0"), "later")
        fx.git(clone, "fetch", "-q")
        self.assertEqual(sources.resolve(str(clone), ref="origin/main").commit, later)
        self.assertEqual(sources.resolve(str(clone), ref="HEAD").commit, self.tagged)

    def test_commit_the_clone_replaces(self):
        """`git replace` puts another object in the place of one, under its old name. The
        files are those of the commit named, as in GitHub's archive."""
        clone = self.tmp.path / "clone"
        fx.git(self.tmp.path, "clone", "-q", str(self.repo), str(clone))
        fx.git(clone, "config", "user.email", "test@example.com")
        fx.git(clone, "config", "user.name", "Test")
        other = fx.commit_tree(clone, fx.template("0.2.0", {"LICENSE": "other\n"}), "other")
        fx.git(clone, "replace", self.tagged, other)
        self.assertEqual(fx.git(clone, "show", "v0.2.0:LICENSE"), "other")
        src = sources.resolve(str(clone))
        self.assertEqual((src.commit, src.files["LICENSE"]), (self.tagged, b"MIT\n"))

    def test_clone_that_cannot_be_copied(self):
        tree = fx.git(self.repo, "rev-parse", "HEAD^{tree}")
        lost = self.repo / ".git" / "objects" / tree[:2] / tree[2:]
        os.chmod(lost, 0o666)
        lost.unlink()
        before = fx.leftover_temp_folders()
        with self.assertRaises(kt.TemplateError) as cm:
            sources.resolve(str(self.repo))
        self.assertIn("could not be copied", str(cm.exception))
        self.assertIn("release .zip", str(cm.exception))
        self.assertEqual(fx.leftover_temp_folders(), before)


class ZipSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fx.TempDir()
        self.repo = self.tmp.path / "tpl"
        fx.git_init(self.repo)
        self.sha = fx.commit_tree(self.repo, fx.template("0.2.0"), "release", tag="v0.2.0")

    def tearDown(self):
        self.tmp.cleanup()

    def test_git_archive_zip(self):
        z = fx.zip_of(self.repo, "v0.2.0", self.tmp.path / "rel.zip")
        src = sources.resolve(str(z))
        self.assertEqual((src.kind, src.version, src.commit), ("zip", "0.2.0", self.sha))
        self.assertIn(".kb-manifest.json", src.files)  # top-level folder stripped

    def test_zip_without_comment(self):
        z = self.tmp.path / "plain.zip"
        z.write_bytes(fx.zip_bytes(fx.template("0.2.0")))
        self.assertIsNone(sources.resolve(str(z)).commit)

    def test_zip_slip_rejected(self):
        z = self.tmp.path / "bad.zip"
        z.write_bytes(fx.zip_bytes({"../evil.txt": b"x"}, prefix=""))
        with self.assertRaises(kt.TemplateError):
            sources.resolve(str(z))

    def test_materialize(self):
        z = fx.zip_of(self.repo, "v0.2.0", self.tmp.path / "rel.zip")
        out = sources.resolve(str(z)).materialize(self.tmp.path / "unpacked")
        self.assertTrue((out / ".claude/skills/demo/SKILL.md").is_file())


class DownloadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fx.TempDir()
        self.calls = []
        self.archive = fx.zip_bytes(fx.template("0.2.0"), comment="a" * 40)

    def tearDown(self):
        self.tmp.cleanup()

    def opener(self, url):
        self.calls.append(url)
        if url.endswith("/releases/latest"):
            return json.dumps({"tag_name": "v0.2.0"}).encode()
        if url.endswith("/v0.2.0.zip"):
            return self.archive
        raise urllib.error.HTTPError(url, 404, "not found", None, None)

    def test_latest_release(self):
        src = sources.resolve(None, repository=fx.REPO, opener=self.opener, dest=self.tmp.path)
        self.assertEqual(self.calls, [
            f"https://api.github.com/repos/{fx.REPO}/releases/latest",
            f"https://github.com/{fx.REPO}/archive/refs/tags/v0.2.0.zip"])
        self.assertEqual((src.kind, src.version, src.commit), ("download", "0.2.0", "a" * 40))
        self.assertEqual(Path(src.archive).read_bytes(), self.archive)
        self.assertEqual(Path(src.archive).parent, self.tmp.path)

    def test_explicit_version_skips_the_api(self):
        sources.resolve(None, to="0.2.0", repository=fx.REPO, opener=self.opener, dest=self.tmp.path)
        self.assertEqual(len(self.calls), 1)

    def test_offline(self):
        def offline(url):
            raise urllib.error.URLError("no network")
        with self.assertRaises(sources.OfflineError) as cm:
            sources.resolve(None, repository=fx.REPO, opener=offline, dest=self.tmp.path)
        self.assertIn("--source", str(cm.exception))
        self.assertEqual(list(self.tmp.path.iterdir()), [])

    def test_missing_release_is_not_offline(self):
        with self.assertRaises(kt.TemplateError) as cm:
            sources.resolve(None, to="9.9.9", repository=fx.REPO, opener=self.opener,
                            dest=self.tmp.path)
        self.assertNotIsInstance(cm.exception, sources.OfflineError)
        self.assertIn("HTTP 404", str(cm.exception))


# No test may leave a kb-upgrade-* folder in the temp directory (fixtures.py).
tearDownModule = fx.tear_down_module


if __name__ == "__main__":
    unittest.main()
