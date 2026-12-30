#!/usr/bin/env python3
"""Unit tests for `--adopt` (design D9) on a synthetic template history:

  P0  before 0.1.0: old skill paths, no CHANGELOG/LICENSE/.github
  P1  v0.1.0 (tag): still the old paths
  P2  between releases: skills renamed to brain-*
  P3  v0.2.0 (tag): manifest, index built in release mode

Run: python -m unittest -v"""

import json
import os
import subprocess
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import fixtures as fx
import kbtemplate as kt
import planner
import upgrade
from fixtures import P0, P1, P2, VALUES, build_history, enc

def no_network(url):
    raise urllib.error.URLError("offline in tests")


class AdoptCase(unittest.TestCase):
    executable = ()
    classes = None

    @classmethod
    def setUpClass(cls):
        cls.ctmp = fx.TempDir()
        cls.repo = cls.ctmp.path / "template"
        cls.shas = build_history(cls.repo, cls.executable, cls.classes)
        cls.zip3 = fx.zip_of(cls.repo, "v0.2.0", cls.ctmp.path / "kb-template-0.2.0.zip")
        cls.zip1 = fx.zip_of(cls.repo, "v0.1.0", cls.ctmp.path / "kb-template-0.1.0.zip")

    @classmethod
    def tearDownClass(cls):
        cls.ctmp.cleanup()

    def setUp(self):
        self.tmp = fx.TempDir()
        self.planfile = self.tmp.path / "plan.json"

    def tearDown(self):
        self.tmp.cleanup()

    def instance(self, files, rendered=True, git=True, edits=None) -> Path:
        """An unstamped base made from a template state, onboarded the old way."""
        root = self.tmp.path / "kb"
        tree = {k: v for k, v in enc(files).items() if not k.endswith(".template.md")}
        if rendered:
            for out, tpl in fx.CLASSES["rendered"].items():
                data, _, _ = planner.render(fx.RENDER_PY, files[tpl].encode(), VALUES)
                tree[out] = data
            tree[kt.ONBOARD_VALUES] = json.dumps(VALUES).encode()
        tree.update(enc(edits or {}))
        fx.write_tree(root, tree)
        if git:
            fx.git_init(root)
            fx.git(root, "add", "-A")
            fx.git(root, "commit", "-q", "-m", "my base")
        return root

    def plan(self, base, source=None, *extra, opener=no_network):
        code, out, err = fx.run("plan", "--instance", str(base), "--source",
                                str(source or self.repo), "--out", str(self.planfile),
                                *fx.CONSENT, *extra, opener=opener)
        plan = json.loads(self.planfile.read_text(encoding="utf-8")) if code == 0 else None
        return code, out, err, plan

    def apply_commit(self, decisions=None):
        d = self.tmp.path / "decisions.json"
        d.write_text(json.dumps(decisions or {}), encoding="utf-8")
        code, out, err = fx.run("apply", "--plan", str(self.planfile), "--decisions", str(d))
        self.assertEqual(code, 0, err)
        code, out, err = fx.run("commit", "--plan", str(self.planfile))
        self.assertEqual(code, 0, err)

    @staticmethod
    def acts(plan):
        return {a["path"]: (a["kind"], a["selected"]) for a in plan["actions"]}


class AdoptTest(AdoptCase):
    def test_pre_release_generation_gets_0_1_0(self):
        base = self.instance(P0)
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual(plan["to_version"], "0.1.0")
        self.assertEqual(plan["base"]["ref"], "v0.1.0")  # read from the clone's tag
        self.assertEqual([b["version"] for b in plan["changelog"]], ["0.1.0"])
        a = self.acts(plan)
        self.assertEqual(a[".claude/skills/ingest/SKILL.md"], ("update", True))
        self.assertEqual(a[".claude/hooks/hook.py"], ("update", True))
        for added in ("LICENSE", "CHANGELOG.md", ".github/workflows/kb.yml"):
            self.assertEqual(a[added], ("add", True))
        self.assertFalse(any(k == "conflict" for k, _ in a.values()))
        self.assertIn("matches release 0.1.0 best", out)

    def test_unmodified_newer_file_is_not_rewound(self):
        base = self.instance(P1, edits={".claude/hooks/hook.py": "hook v2\n"})
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(plan["to_version"], "0.1.0")
        self.assertEqual(self.acts(plan)[".claude/hooks/hook.py"], ("keep", None))
        self.assertEqual(plan["stamp"]["files"][".claude/hooks/hook.py"],
                         kt.content_hash(b"hook v2\n"))

    def test_local_edit_is_kept_with_the_release_baseline(self):
        base = self.instance(P1, edits={"schema.yml": "types: [mine]\n"})
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(self.acts(plan)["schema.yml"], ("keep", None))
        self.assertEqual(plan["stamp"]["files"]["schema.yml"], kt.content_hash(b"types: [note]\n"))

    def test_between_releases_adopts_the_newer_release(self):
        base = self.instance(P2)
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual(plan["to_version"], "0.2.0")
        self.assertEqual(plan["base"]["kind"], "git")
        self.assertEqual(self.acts(plan)["CONTRIBUTING.md"], ("author-delete", True))
        self.apply_commit()
        code, out, err, plan = self.plan(base)
        self.assertEqual(code, 0, err)
        self.assertTrue(plan["up_to_date"], out)

    def test_history_index_follows_the_release(self):
        old = kt.dump_index(kt.HistoryIndex().data)
        base = self.instance(fx.P3, edits={kt.INDEX: old})
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual(plan["to_version"], "0.2.0")
        self.assertEqual(self.acts(plan)[kt.INDEX], ("update", True))

    def test_rendered_files(self):
        base = self.instance(P1, edits={"CLAUDE.md": "@AGENTS.md\n\nmy own line\n"})
        code, out, err, plan = self.plan(base, None, "--adopt")
        r = plan["stamp"]["rendered"]
        self.assertEqual(r["AGENTS.md"]["output_hash"],
                         kt.content_hash((base / "AGENTS.md").read_bytes()))
        self.assertIsNone(r["CLAUDE.md"]["output_hash"])
        self.apply_commit({"rerender": True})
        self.assertEqual((base / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n\nmy own line\n")

    def test_without_render_inputs_output_hashes_are_null(self):
        base = self.instance(P1)
        (base / kt.ONBOARD_VALUES).unlink()
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertTrue(all(e["output_hash"] is None for e in plan["stamp"]["rendered"].values()))

    def test_oldest_generation_without_render_inputs_has_a_route(self):
        # A base from before 0.1.0 without .kb-onboard.json, whose AGENTS.md names a skill
        # path that 0.2.0 renamed: adoption, then the upgrade with the route the plan gives
        # (add-one-cycle-render-inputs): values outside the base, --values, "take".
        agents = "# My KB\n\nOwner: Me\n\nIngest with .claude/skills/ingest/SKILL.md.\n"
        base = self.instance(P0, rendered=False, edits={
            "AGENTS.md": agents, "CLAUDE.md": "@AGENTS.md\n",
            "content/WRITING_STYLE.md": "Language: English\n"})
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertIn("WARNING: .kb-onboard.json is missing", out)
        self.assertNotIn("no longer ships", out)  # release 0.1.0 still ships that path
        self.assertIn("take the other proposals in the upgrade that follows.", out)
        self.assertNotIn("planned with --rerender", out)  # R (0.1.0) is not the source
        self.apply_commit()
        code, out, err, plan = self.plan(base)
        self.assertEqual(code, 0, err)
        self.assertIn("WARNING: AGENTS.md names what this release no longer ships: "
                      ".claude/skills/ingest/SKILL.md (now .claude/skills/brain-ingest/SKILL.md)",
                      out)
        self.assertIn("write values for KB_NAME, KB_OWNER, PRIMARY_LANGUAGE as a JSON object "
                      "to a file outside the base", out)
        # The owner's values in a file outside the base, then a second dry run: the file
        # is a proposal with a diff, and the base is as it was.
        values = self.tmp.path / "values.json"
        values.write_text(json.dumps(VALUES), encoding="utf-8")
        before = fx.tree_hashes(base)
        log = fx.git(base, "log", "--format=%s").splitlines()
        code, out, err, plan = self.plan(base, None, "--values", str(values), "--diff", "AGENTS.md")
        self.assertEqual(code, 0, err)
        self.assertEqual(fx.tree_hashes(base), before)
        e = {x["path"]: x for x in plan["rendered"]}["AGENTS.md"]
        self.assertEqual((e["status"], e["takeable"]), ("edited", True))
        self.assertIn("+# Test KB", out)
        proposal = (Path(plan["payload"]) / "render/AGENTS.md").read_bytes()
        self.apply_commit({"take": ["AGENTS.md"]})
        self.assertEqual((base / "AGENTS.md").read_bytes(), proposal)
        stamp = json.loads((base / kt.STAMP).read_text(encoding="utf-8"))
        self.assertEqual((stamp["version"], stamp["rendered"]["AGENTS.md"]["output_hash"]),
                         ("0.2.0", kt.content_hash(proposal)))
        self.assertIn(kt.ONBOARD_VALUES, fx.git(base, "ls-files").splitlines())
        self.assertEqual(len(fx.git(base, "log", "--format=%s").splitlines()), len(log) + 1)
        self.assertEqual(fx.git(base, "status", "--porcelain"), "")

    def test_values_passed_to_an_adoption(self):
        base = self.instance(P1)
        (base / kt.ONBOARD_VALUES).unlink()  # the old .gitignore kept it out of git
        values = self.tmp.path / "values.json"
        values.write_text(json.dumps(VALUES), encoding="utf-8")
        before = fx.tree_hashes(base)
        code, out, err, plan = self.plan(base, None, "--adopt", "--values", str(values))
        self.assertEqual(code, 0, err)
        self.assertEqual(fx.tree_hashes(base), before)
        self.assertEqual(plan["stamp"]["rendered"]["AGENTS.md"]["output_hash"],
                         kt.content_hash((base / "AGENTS.md").read_bytes()))
        self.apply_commit()
        self.assertEqual(json.loads((base / kt.ONBOARD_VALUES).read_text(encoding="utf-8")), VALUES)
        self.assertIn(kt.ONBOARD_VALUES, fx.git(base, "ls-files").splitlines())

    def test_an_adoption_lists_the_keys_of_both_releases(self):
        # R's template uses a key the source's does not: one values file serves both.
        man = kt.Manifest(json.loads(fx.manifest("0.2.0")))
        new = fx.template("0.2.0")
        older = fx.template("0.1.0", {"AGENTS.template.md": "# {{KB_NAME}}\n\n{{OLD_KEY}}\n"})
        base = fx.write_tree(self.tmp.path / "kb", {"AGENTS.md": b"# My KB\n"})
        entries, _, _ = planner.plan_rendered(base, man, new, {}, False, adopt_files=older)
        e = {x["path"]: x for x in entries}["AGENTS.md"]
        self.assertEqual(e["missing"], ["KB_NAME", "KB_OWNER", "OLD_KEY"])
        # With values that leave R's rendering short, the summary names the key.
        entries, _, _ = planner.plan_rendered(base, man, new, {}, False, adopt_files=older,
                                              values=VALUES)
        e = {x["path"]: x for x in entries}["AGENTS.md"]
        self.assertEqual(e["r_missing"], ["OLD_KEY"])
        self.assertIn("the values lack OLD_KEY for release R's template",
                      planner.render_note(e, "adopt"))

    def test_a_take_in_an_adoption_is_refused(self):
        base = self.instance(P0)
        self.plan(base, None, "--adopt")
        d = self.tmp.path / "take.json"
        d.write_text(json.dumps({"take": ["AGENTS.md"]}), encoding="utf-8")
        before = fx.tree_hashes(base)
        code, out, err = fx.run("apply", "--plan", str(self.planfile), "--decisions", str(d))
        self.assertEqual(code, 1, out)
        self.assertIn("take its proposal in the upgrade that follows", err)
        self.assertNotIn("--rerender", err)
        self.assertEqual(fx.tree_hashes(base), before)

    def test_adoption_onto_the_sources_version_then_a_take(self):
        # R is the source's version: the upgrade that follows is up to date unless it is
        # planned with --rerender, and the plan says so (add-one-cycle-render-inputs D3).
        base = self.instance(fx.P3, rendered=False, edits={
            "AGENTS.md": "# My KB\n", "CLAUDE.md": "@AGENTS.md\n",
            "content/WRITING_STYLE.md": "Language: English\n"})
        code, out, err, plan = self.plan(base, None, "--adopt")  # without values first
        self.assertEqual(code, 0, err)
        self.assertIn("take the other proposals in the upgrade that follows, planned with "
                      "--rerender: this adoption brings the base to the source's version", out)
        values = self.tmp.path / "values.json"
        values.write_text(json.dumps(VALUES), encoding="utf-8")
        code, out, err, plan = self.plan(base, None, "--adopt", "--values", str(values))
        self.assertEqual(code, 0, err)
        self.assertEqual((plan["to_version"], plan["onto_source"]), ("0.2.0", True))
        d = self.tmp.path / "take.json"
        d.write_text(json.dumps({"take": ["AGENTS.md"]}), encoding="utf-8")
        code, out, err = fx.run("apply", "--plan", str(self.planfile), "--decisions", str(d))
        self.assertEqual(code, 1, out)
        self.assertIn("planned with --rerender", err)
        self.apply_commit()
        self.assertIsNone(json.loads((base / kt.STAMP).read_text(encoding="utf-8"))
                          ["rendered"]["AGENTS.md"]["output_hash"])
        code, out, err, plan = self.plan(base)
        self.assertEqual(code, 0, err)
        self.assertTrue(plan["up_to_date"])
        self.assertIn("AGENTS.md: not provably untouched (no output hash since adoption): a "
                      "proposal (see --diff); to take it whole, plan again with --rerender", out)
        code, out, err, plan = self.plan(base, None, "--rerender")
        self.assertEqual(code, 0, err)
        self.assertTrue(plan["take_only"])
        proposal = (Path(plan["payload"]) / "render/AGENTS.md").read_bytes()
        self.apply_commit({"take": ["AGENTS.md"]})
        self.assertEqual((base / "AGENTS.md").read_bytes(), proposal)
        self.assertTrue(self.plan(base)[3]["up_to_date"])

    def test_adoption_does_not_name_a_path_newer_than_its_release(self):
        # The history index also holds states after R: a path R does not ship yet was
        # not removed (design D5).
        agents = "# My KB\n\nIngest with .claude/skills/brain-ingest/SKILL.md.\n"
        base = self.instance(P0, rendered=False, edits={"AGENTS.md": agents})
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual(plan["to_version"], "0.1.0")
        self.assertNotIn("no longer ships", out)

    def test_the_engine_check_compares_with_the_source_and_only_warns(self):
        # The source (this history's v0.2.0) ships no engine; R is not what is compared.
        base = self.instance(P0)
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertIn("the source ships no engine", plan["warnings"][0])
        with mock.patch.object(upgrade, "ENGINE_FILES", ()):  # nothing to compare: no warning
            code, out, err, quiet = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual(quiet["warnings"], plan["warnings"][1:])
        self.assertEqual((self.acts(quiet), quiet["to_version"], quiet["up_to_date"]),
                         (self.acts(plan), plan["to_version"], plan["up_to_date"]))

    def test_adopt_with_a_stamp_is_refused(self):
        base = self.instance(P1)
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.apply_commit()
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 1)
        self.assertIn("plain upgrade", err)

    def test_rejected_adoption_writes_nothing(self):
        base = self.instance(P0)
        before = fx.tree_hashes(base)
        self.plan(base, None, "--adopt")
        d = self.tmp.path / "no.json"
        d.write_text('{"approve": false}', encoding="utf-8")
        code, out, err = fx.run("apply", "--plan", str(self.planfile), "--decisions", str(d))
        self.assertEqual(code, 0, err)
        self.assertEqual(fx.tree_hashes(base), before)
        self.assertFalse((base / kt.STAMP).exists())

    def test_adoption_then_upgrade_two_commits(self):
        base = self.instance(P0)
        start = len(fx.git(base, "log", "--format=%H").splitlines())
        self.plan(base, None, "--adopt")
        self.apply_commit()
        self.assertEqual(json.loads((base / kt.STAMP).read_text())["version"], "0.1.0")
        code, out, err, plan = self.plan(base)
        a = self.acts(plan)
        self.assertEqual(a[".claude/skills/ingest/SKILL.md"], ("delete", True))
        self.assertEqual(a[".claude/skills/onboard/scripts/render.py"], ("delete", True))
        self.assertEqual(a[".claude/skills/brain-ingest/SKILL.md"], ("add", True))
        self.apply_commit()
        log = fx.git(base, "log", "--format=%s").splitlines()
        self.assertEqual(len(log), start + 2)
        self.assertEqual(log[:2], [f"chore(template): upgrade to {fx.REPO} 0.2.0",
                                   f"chore(template): adopt {fx.REPO} 0.1.0"])
        self.assertEqual(json.loads((base / kt.STAMP).read_text())["version"], "0.2.0")
        self.assertFalse((base / ".claude/skills/ingest").exists())


class BaseContentTest(AdoptCase):
    def test_zip_source_downloads_the_older_release(self):
        base = self.instance(P0)
        calls = []

        def opener(url):
            calls.append(url)
            return self.zip1.read_bytes()
        code, out, err, plan = self.plan(base, self.zip3, "--adopt", opener=opener)
        self.assertEqual(code, 0, err)
        self.assertEqual(calls, [f"https://github.com/{fx.REPO}/archive/refs/tags/v0.1.0.zip"])
        self.assertEqual(plan["base"]["kind"], "download")
        self.assertEqual(plan["stamp"]["commit"], self.shas["P1"])

    def test_offline_without_base_stops(self):
        base = self.instance(P0)
        before = fx.tree_hashes(base)
        code, out, err, plan = self.plan(base, self.zip3, "--adopt")
        self.assertEqual(code, 1)
        self.assertIn("v0.1.0", err)
        self.assertIn("--base", err)
        self.assertEqual(fx.tree_hashes(base), before)

    def test_offline_with_base(self):
        base = self.instance(P0)
        code, out, err, plan = self.plan(base, self.zip3, "--adopt", "--base", str(self.zip1))
        self.assertEqual(code, 0, err)
        self.assertEqual(plan["base"]["kind"], "zip")
        self.assertEqual(plan["stamp"]["commit"], self.shas["P1"])

    def test_wrong_base_refused(self):
        base = self.instance(P0)
        code, out, err, plan = self.plan(base, self.zip3, "--adopt", "--base", str(self.zip3))
        self.assertEqual(code, 1)
        self.assertIn("not the release v0.1.0", err)

    # --- what --base has to be (tighten-source-and-privacy-checks, D2)

    RENDERER = ".claude/skills/onboard/scripts/render.py"

    def noting(self) -> bytes:
        """A working render.py that leaves a file behind when it is loaded."""
        self.ran = self.tmp.path / "ran.txt"
        return fx.RENDER_PY + (f"\nimport pathlib\npathlib.Path({str(self.ran)!r})"
                               ".write_text('x')\n").encode("utf-8")

    def as_zip(self, files) -> Path:
        path = self.tmp.path / "given.zip"
        path.write_bytes(fx.zip_bytes(enc(files)))
        return path

    def as_clone(self, files) -> Path:
        repo = self.tmp.path / f"given-{len(list(self.tmp.path.iterdir()))}"
        fx.git_init(repo)
        fx.commit_tree(repo, enc(files), "release 0.1.0", tag="v0.1.0")
        return repo

    def test_clone_of_the_template_as_the_base(self):
        # The whole template, checked out past R: R is read from its tag.
        base = self.instance(P0)
        code, out, err, plan = self.plan(base, self.zip3, "--adopt", "--base", str(self.repo))
        self.assertEqual(code, 0, err)
        self.assertEqual((plan["base"]["kind"], plan["stamp"]["commit"]), ("git", self.shas["P1"]))
        by_clone = (plan["actions"], plan["stamp"]["files"], plan["rendered"])
        code, out, err, plan = self.plan(base, self.zip3, "--adopt", "--base", str(self.zip1))
        self.assertEqual((plan["actions"], plan["stamp"]["files"], plan["rendered"]), by_clone)

    def test_base_with_other_template_files_is_refused(self):
        # Its version, its tag and most of its files are right; one template file is not.
        noting = self.noting()
        manifest = fx.manifest("0.1.0")
        cases = {
            "changed": {**P1, self.RENDERER: noting},
            "changed, with a manifest": {**P1, self.RENDERER: noting, kt.MANIFEST: manifest},
            "added": {**P1, ".claude/skills/a/scripts/render.py": noting},
            "missing": {k: v for k, v in P1.items() if k != "LICENSE"},
        }
        base = self.instance(P1)
        before = fx.tree_hashes(base)
        for name, files in cases.items():
            for make in (self.as_zip, self.as_clone):
                with self.subTest(name, base=make.__name__):
                    code, out, err, plan = self.plan(base, self.zip3, "--adopt",
                                                     "--base", str(make(files)))
                    self.assertEqual(code, 1)
                    self.assertIn("is not the release v0.1.0", err)
                    self.assertFalse(self.ran.exists())
        self.assertEqual(fx.tree_hashes(base), before)

    def test_only_a_template_file_is_the_renderer(self):
        # A path the manifest excludes is outside the comparison, so it is never loaded.
        noting = self.noting()
        given = self.as_zip({**P1, ".claude/skills/__pycache__/scripts/render.py": noting})
        code, out, err, plan = self.plan(self.instance(P1), self.zip3, "--adopt",
                                         "--base", str(given))
        self.assertEqual(code, 0, err)
        self.assertFalse(self.ran.exists())
        self.assertTrue(plan["stamp"]["rendered"]["AGENTS.md"]["output_hash"])

    def test_release_zip_is_its_own_base(self):
        base = self.instance(P2)
        code, out, err, plan = self.plan(base, self.zip3, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual((plan["to_version"], plan["base"]["kind"]), ("0.2.0", "zip"))

    def test_main_between_releases_is_not_the_release(self):
        fx.commit_tree(self.repo, {**{p: (self.repo / p).read_bytes() for p in
                                      fx.git(self.repo, "ls-files").splitlines()},
                                   ".claude/hooks/hook.py": b"hook v3\n"}, "after 0.2.0")
        try:
            base = self.instance(P2)
            code, out, err, plan = self.plan(base, None, "--adopt", "--ref", "HEAD")
            self.assertEqual(code, 0, err)
            self.assertEqual(plan["to_version"], "0.2.0")
            self.assertEqual(plan["base"]["ref"], "v0.2.0")
        finally:
            fx.git(self.repo, "reset", "-q", "--hard", "v0.2.0")


class CloneSettingsTest(AdoptCase):
    """tighten-source-and-privacy-checks, D1: a clone is read through a copy that git makes,
    so what the clone's own configuration, attributes and hooks name does not run."""

    KEYS = ("filter.demo.smudge", "filter.demo.clean", "core.fsmonitor", "core.sshCommand",
            "core.pager", "diff.external", "uploadpack.packObjectsHook")

    def clone(self, ref: str) -> Path:
        """A clone of the template at `ref` whose settings name a program that leaves a file."""
        clone = self.tmp.path / f"clone-{ref}"
        fx.git(self.tmp.path, "clone", "-q", str(self.repo), str(clone))
        fx.git(clone, "checkout", "-q", ref)
        self.ran = self.tmp.path / "ran.txt"
        script = self.tmp.path / "note.py"
        script.write_text("import pathlib, sys\npathlib.Path(sys.argv[1]).write_text('x')\n",
                          encoding="utf-8")
        command = " ".join(f'"{Path(p).as_posix()}"' for p in (sys.executable, script, self.ran))
        for key in self.KEYS:
            fx.git(clone, "config", key, command)
        info = clone / ".git" / "info"
        info.mkdir(exist_ok=True)
        (info / "attributes").write_text("hook.py filter=demo\n", encoding="utf-8")
        hooks = clone / ".git" / "hooks"
        hooks.mkdir(exist_ok=True)
        for name in ("post-checkout", "post-index-change", "reference-transaction"):
            (hooks / name).write_text(f"#!/bin/sh\n{command} </dev/null\n", encoding="utf-8")
            os.chmod(hooks / name, 0o755)
        # The settings are live: git run in the clone starts the program.
        subprocess.run(["git", "-C", str(clone), "archive", "--format=tar", "HEAD"],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        self.assertTrue(self.ran.exists())
        self.ran.unlink()
        return clone

    def test_fetch_without_consent(self):
        clone = self.clone("v0.2.0")
        before = fx.leftover_temp_folders()
        code, out, err = fx.run("fetch", "--instance", str(self.instance(P1)),
                                "--source", str(clone))
        self.assertEqual(code, 1)
        self.assertIn("--allow-repository", err)
        self.assertFalse(self.ran.exists())
        self.assertEqual(fx.leftover_temp_folders(), before)

    def test_fetch_with_consent(self):
        clone = self.clone("v0.2.0")
        code, out, err = fx.run("fetch", "--instance", str(self.instance(P1)),
                                "--source", str(clone), *fx.CONSENT)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["provenance"]["commit"], self.shas["P3"])
        self.assertFalse(self.ran.exists())

    def test_plan_with_a_clone_as_the_source(self):
        # R (0.1.0) is read from the clone's own tag as well.
        clone = self.clone("v0.2.0")
        code, out, err, plan = self.plan(self.instance(P1), clone, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual((plan["to_version"], plan["base"]["kind"]), ("0.1.0", "git"))
        self.assertFalse(self.ran.exists())

    def test_plan_with_a_clone_as_the_base(self):
        clone = self.clone("v0.1.0")
        code, out, err, plan = self.plan(self.instance(P1), self.zip3, "--adopt",
                                         "--base", str(clone))
        self.assertEqual(code, 0, err)
        self.assertEqual((plan["base"]["kind"], plan["stamp"]["commit"]), ("git", self.shas["P1"]))
        self.assertFalse(self.ran.exists())


# No test may leave a kb-upgrade-* folder in the temp directory (fixtures.py).
class HandOverAdoptTest(AdoptCase):
    """add-type-homes: the source's manifest has schema.yml in the seeded class. An
    adoption onto an older release and the upgrade after it leave the file alone."""
    classes = fx.seeded_schema_classes()

    def cycle(self, base):
        code, out, err, plan = self.plan(base, None, "--adopt")
        self.assertEqual(code, 0, err)
        self.assertEqual(plan["to_version"], "0.1.0")
        self.assertNotIn("schema.yml", self.acts(plan))
        self.assertNotIn("schema.yml", plan["stamp"]["files"])
        self.assertIn("schema.yml", plan["stamp"]["seeded"])
        self.apply_commit()
        code, out, err, plan = self.plan(base)
        self.assertEqual(code, 0, err)
        self.assertNotIn("schema.yml", self.acts(plan))
        self.apply_commit()

    def test_edited_schema_survives_adoption_and_upgrade(self):
        base = self.instance(P1, edits={"schema.yml": "types: [mine]\n"})
        self.cycle(base)
        self.assertEqual((base / "schema.yml").read_text(encoding="utf-8"), "types: [mine]\n")

    def test_pristine_schema_survives_adoption_and_upgrade(self):
        base = self.instance(P1)
        self.cycle(base)
        self.assertEqual((base / "schema.yml").read_text(encoding="utf-8"), "types: [note]\n")


tearDownModule = fx.tear_down_module


if __name__ == "__main__":
    unittest.main()
