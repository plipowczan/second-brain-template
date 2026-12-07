#!/usr/bin/env python3
"""Unit tests for planner.py: the dry run of a stamped upgrade. One test per scenario of
the template-upgrade spec. Run: python -m unittest -v"""

import atexit
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import fixtures as fx
import kbtemplate as kt
import planner
import sources

V2 = fx.template("0.2.0")


_BUILT: dict = {}
_CACHE = fx.TempDir()
atexit.register(_CACHE.cleanup)


def make_instance(root: Path, files=None, git=True, values=None) -> Path:
    """An onboarded base at `root`. Each distinct base is built once (git is slow on
    Windows) and copied, .git included, for every test that asks for it."""
    files = files or V2
    key = (json.dumps({p: kt.content_hash(b) for p, b in files.items()}, sort_keys=True),
           git, json.dumps(values, sort_keys=True))
    if key not in _BUILT:
        built = _CACHE.path / f"base{len(_BUILT)}"
        fx.write_tree(built, files)
        if git:
            fx.git_init(built)
            fx.git(built, "add", "-A")
            fx.git(built, "commit", "-q", "-m", "clone")
        fx.onboard(built, values, git_repo=git)
        _BUILT[key] = built
    shutil.copytree(_BUILT[key], root)
    return root


class PlannerCase(unittest.TestCase):
    def setUp(self):
        self.tmp = fx.TempDir()
        self.base = make_instance(self.tmp.path / "kb")
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def source(self, version="0.3.0", changes=None) -> sources.Source:
        self.n += 1
        root = fx.write_tree(self.tmp.path / f"src{self.n}", fx.template(version, changes))
        return sources.resolve(str(root))

    def plan(self, version="0.3.0", changes=None, **kw):
        return planner.plan_upgrade(self.base, self.source(version, changes), **kw)

    def edit(self, path, text):
        target = self.base / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        fx.git(self.base, "add", "-A")
        fx.git(self.base, "commit", "-q", "-m", f"edit {path}")

    @staticmethod
    def by_path(plan):
        return {a["path"]: a for a in plan["actions"]}


class ThreeWayTest(PlannerCase):
    def test_pristine_file_changed_upstream_is_updated(self):
        a = self.by_path(self.plan(changes={".claude/hooks/hook.py": "print('hook v2')\n"}))
        self.assertEqual((a[".claude/hooks/hook.py"]["kind"], a[".claude/hooks/hook.py"]["selected"]),
                         ("update", True))

    def test_local_edit_upstream_unchanged_is_kept_without_question(self):
        self.edit("schema.yml", "types: [note, mine]\n")
        p = self.plan()
        a = self.by_path(p)["schema.yml"]
        self.assertEqual((a["kind"], a["selected"], a["choice"]), ("keep", None, None))
        self.assertEqual(p["stamp"]["files"]["schema.yml"], kt.content_hash(b"types: [note]\n"))

    def test_both_changed_is_a_conflict(self):
        self.edit(".claude/skills/demo/SKILL.md", "mine\n")
        a = self.by_path(self.plan(changes={".claude/skills/demo/SKILL.md": "theirs\n"}))
        self.assertEqual(a[".claude/skills/demo/SKILL.md"]["kind"], "conflict")
        self.assertIsNone(a[".claude/skills/demo/SKILL.md"]["choice"])

    def test_new_template_file_is_added(self):
        a = self.by_path(self.plan(changes={".claude/skills/new/SKILL.md": "new\n"}))
        self.assertEqual((a[".claude/skills/new/SKILL.md"]["kind"],
                          a[".claude/skills/new/SKILL.md"]["selected"]), ("add", True))

    def test_new_template_file_colliding_with_an_instance_file_is_a_conflict(self):
        self.edit(".claude/skills/new/SKILL.md", "my own\n")
        a = self.by_path(self.plan(changes={".claude/skills/new/SKILL.md": "new\n"}))
        self.assertEqual(a[".claude/skills/new/SKILL.md"]["kind"], "conflict")

    def test_owner_deleted_file_stays_deleted_unless_restored(self):
        (self.base / ".claude/hooks/hook.py").unlink()
        a = self.by_path(self.plan(changes={".claude/hooks/hook.py": "print('hook v2')\n"}))
        self.assertEqual((a[".claude/hooks/hook.py"]["kind"], a[".claude/hooks/hook.py"]["selected"]),
                         ("restore", False))

    def test_unchanged_files_need_nothing(self):
        p = self.plan()  # only the version number and the changelog move
        self.assertEqual([(a["path"], a["kind"]) for a in p["actions"]],
                         [(".kb-manifest.json", "update"), ("CHANGELOG.md", "update")])
        self.assertGreater(p["info"]["uptodate"], 5)

    def test_crlf_checkout_counts_as_unmodified(self):
        hook = self.base / ".claude/hooks/hook.py"
        hook.write_bytes(hook.read_bytes().replace(b"\n", b"\r\n"))
        self.assertNotIn(".claude/hooks/hook.py", self.by_path(self.plan()))

    def test_history_index_is_shipped_like_any_owned_file(self):
        index = kt.INDEX
        old = kt.dump_index(kt.HistoryIndex().data)
        new = old.replace(b'"states": []', b'"states": [{"commit": null, "date": "x", "release": "0.3.0", "in": []}]')
        base = make_instance(self.tmp.path / "kb2", fx.template("0.2.0", {index: old}))
        src = fx.write_tree(self.tmp.path / "s-index", fx.template("0.3.0", {index: new}))
        p = planner.plan_upgrade(base, sources.resolve(str(src)))
        a = self.by_path(p)[index]
        self.assertEqual((a["kind"], a["selected"]), ("update", True))
        self.assertEqual(p["stamp"]["files"][index], kt.content_hash(new))

    def test_instance_only_skill_is_never_claimed(self):
        self.edit(".claude/skills/my-skill/SKILL.md", "mine\n")
        (self.base / ".claude/settings.local.json").write_text("{}\n", encoding="utf-8")
        p = self.plan(changes={".claude/skills/demo/SKILL.md": "v3\n"})
        paths = {a["path"] for a in p["actions"]}
        self.assertNotIn(".claude/skills/my-skill/SKILL.md", paths)
        self.assertNotIn(".claude/settings.local.json", paths)
        self.assertNotIn(".claude/skills/my-skill/SKILL.md", p["stamp"]["files"])


class RemovedTest(PlannerCase):
    def test_renamed_skill_directory(self):
        changes = {".claude/skills/demo/SKILL.md": None, ".claude/skills/demo/scripts/tool.py": None,
                   ".claude/skills/brain-demo/SKILL.md": "---\nname: brain-demo\n---\n",
                   ".claude/skills/brain-demo/scripts/tool.py": "print('tool v1')\n"}
        a = self.by_path(self.plan(changes=changes))
        for p in (".claude/skills/brain-demo/SKILL.md", ".claude/skills/brain-demo/scripts/tool.py"):
            self.assertEqual((a[p]["kind"], a[p]["selected"]), ("add", True))
        for p in (".claude/skills/demo/SKILL.md", ".claude/skills/demo/scripts/tool.py"):
            self.assertEqual((a[p]["kind"], a[p]["selected"]), ("delete", True))

    def test_edited_file_the_template_removed(self):
        self.edit(".claude/hooks/hook.py", "print('my hook')\n")
        a = self.by_path(self.plan(changes={".claude/hooks/hook.py": None}))[".claude/hooks/hook.py"]
        self.assertEqual((a["kind"], a["selected"]), ("delete", False))
        self.assertIn("edited", a["warning"])

    def test_edited_file_at_a_renamed_path_is_named(self):
        old, new = ".claude/skills/demo/SKILL.md", ".claude/skills/brain-demo/SKILL.md"
        self.edit(old, "my own skill\n")
        plan = self.plan(changes={old: None, new: "---\nname: brain-demo\n---\n"})
        self.assertEqual(plan["info"]["renamed"], [{"path": old, "to": new}])
        a = self.by_path(plan)
        self.assertEqual((a[old]["kind"], a[old]["selected"]), ("delete", False))
        self.assertEqual((a[new]["kind"], a[new]["selected"]), ("add", True))
        self.assertIn("Renamed by the template", planner.summary(plan))
        self.assertIn(f"{old} -> {new}", planner.summary(plan))

    def test_an_inserted_folder_is_a_rename_too(self):
        old, new = ".claude/commands/lint.md", ".claude/commands/b/lint.md"
        self.assertEqual(planner.renamed_to(old, [new]), new)

    def test_only_a_renamed_edit_is_named(self):
        old, new = ".claude/skills/demo/SKILL.md", ".claude/skills/brain-demo/SKILL.md"
        plan = self.plan(changes={old: None, new: "x\n"})  # not edited: it just moves
        self.assertEqual(plan["info"]["renamed"], [])
        self.assertNotIn("Renamed by the template", planner.summary(plan))

    def test_look_alike_paths_are_not_renames(self):
        old = ".claude/skills/lint/SKILL.md"
        for other in (".claude/skills/lint/README.md",       # another file name
                      ".claude/skills/lintish/SKILL.md",     # no "prefix-"
                      ".claude/skills/a/lint/x/SKILL.md",    # two folders inserted
                      ".claude/agents/brain-lint/SKILL.md"):  # two folders changed
            self.assertIsNone(planner.renamed_to(old, [other]), other)

    def test_a_removed_file_with_no_new_name_is_not_named(self):
        self.edit(".claude/hooks/hook.py", "print('my hook')\n")
        plan = self.plan(changes={".claude/hooks/hook.py": None})
        self.assertEqual(plan["info"]["renamed"], [])

    def test_already_gone(self):
        (self.base / ".claude/hooks/hook.py").unlink()
        p = self.plan(changes={".claude/hooks/hook.py": None})
        self.assertNotIn(".claude/hooks/hook.py", self.by_path(p))
        self.assertNotIn(".claude/hooks/hook.py", p["stamp"]["files"])


class RenderedTest(PlannerCase):
    NEW_AGENTS = "# {{KB_NAME}}\n\nOwner: {{KB_OWNER}}\n\nNew section.\n"

    def rendered(self, plan):
        return {e["path"]: e for e in plan["rendered"]}

    def test_untouched_and_requested(self):
        e = self.rendered(self.plan(changes={"AGENTS.template.md": self.NEW_AGENTS},
                                    rerender=True))["AGENTS.md"]
        self.assertEqual((e["status"], e["writable"], e["requested"], e["template_changed"]),
                         ("writable", True, True, True))

    def change_values(self, **values):
        """New answers in .kb-onboard.json: the rendering changes, the template does not."""
        self.edit(kt.ONBOARD_VALUES, json.dumps({**fx.VALUES, **values}, indent=2) + "\n")

    def test_unchanged_template_only_reports(self):
        self.change_values(KB_OWNER="New owner")
        p = self.plan("0.3.0")  # the fixture's 0.3.0 is marked BREAKING
        e = self.rendered(p)["AGENTS.md"]
        self.assertEqual((e["status"], e["template_changed"], e["requested"]),
                         ("writable", False, False))
        self.assertIn("re-render on request", planner.summary(p))

    def test_changed_template_requests_agents_only(self):
        changes = {"AGENTS.template.md": self.NEW_AGENTS, "CLAUDE.template.md": "@AGENTS.md\n\nnew\n",
                   "content/WRITING_STYLE.template.md": "Language: {{PRIMARY_LANGUAGE}}\n\nnew\n"}
        p = self.plan("0.3.0", changes=changes)
        e = self.rendered(p)
        self.assertEqual({k: v["requested"] for k, v in e.items()},
                         {"AGENTS.md": True, "CLAUDE.md": False, kt.WRITING_STYLE: False})
        self.assertEqual(e["AGENTS.md"]["status"], "writable")
        self.assertIn("AGENTS.md: template text changed upstream; will be re-rendered by default",
                      planner.summary(p))

    def test_changed_template_leaves_an_edited_file_a_proposal(self):
        self.edit("AGENTS.md", "# Test KB\n\nmy notes\n")
        p = self.plan("0.3.0", changes={"AGENTS.template.md": self.NEW_AGENTS})
        e = self.rendered(p)["AGENTS.md"]
        self.assertEqual((e["requested"], e["status"], e["writable"]), (True, "edited", False))
        self.assertIn("edited by hand", planner.summary(p))

    def test_changed_template_without_a_breaking_entry(self):
        # A base upgraded across 0.2.0 by an engine that re-rendered nothing by default still
        # lists the old command names, and 0.2.1 -> 0.3.0 holds no breaking entry.
        cl = fx.changelog("0.3.0", "0.2.0").replace("**BREAKING: change in 0.3.0**", "a change")
        p = self.plan("0.3.0", changes={"AGENTS.template.md": self.NEW_AGENTS, "CHANGELOG.md": cl})
        self.assertFalse(any(x["breaking"] for block in p["changelog"]
                             for s in block["sections"] for x in s["entries"]))
        e = self.rendered(p)["AGENTS.md"]
        self.assertEqual((e["requested"], e["by_default"], e["status"]), (True, True, "writable"))

    def test_changed_template_without_render_inputs_stays_up_to_date(self):
        # A second clone of a base that never committed .kb-onboard.json: nothing can be
        # rendered, so a default request would leave the base "not up to date" for good.
        (self.base / kt.ONBOARD_VALUES).unlink()
        fx.git(self.base, "add", "-A")
        fx.git(self.base, "commit", "-q", "-m", "no render inputs")
        p = self.plan("0.2.0", changes={"AGENTS.template.md": self.NEW_AGENTS})
        e = self.rendered(p)["AGENTS.md"]
        self.assertEqual((e["status"], e["template_changed"], e["requested"]), ("no-values", True, False))
        self.assertTrue(p["up_to_date"])
        # Up to date, and still told: the warnings print before the "Up to date" line.
        text = planner.summary(p)
        self.assertIn("Up to date", text)
        self.assertIn("WARNING: .kb-onboard.json is missing", text)
        self.assertIn("AGENTS.md (its template changed since the stamp recorded it)", text)

    def test_missing_render_inputs_lists_the_values_and_the_route(self):
        (self.base / kt.ONBOARD_VALUES).unlink()
        fx.git(self.base, "add", "-A")
        fx.git(self.base, "commit", "-q", "-m", "no render inputs")
        claude = "@AGENTS.md\n<!-- IF:HAS_TEAM -->Team: {{TEAM_NAME}}<!-- /IF:HAS_TEAM -->\n"
        p = self.plan("0.3.0", changes={"AGENTS.template.md": self.NEW_AGENTS,
                                        "CLAUDE.template.md": claude})
        e = self.rendered(p)
        self.assertEqual({k: (v["status"], v["missing"]) for k, v in e.items()},
                         {"AGENTS.md": ("no-values", ["KB_NAME", "KB_OWNER"]),
                          "CLAUDE.md": ("no-values", ["HAS_TEAM", "TEAM_NAME"]),
                          kt.WRITING_STYLE: ("no-values", ["PRIMARY_LANGUAGE"])})
        warning = next(w for w in p["warnings"] if w.startswith(".kb-onboard.json is missing"))
        self.assertIn("AGENTS.md (its template changed since the stamp recorded it)", warning)
        self.assertIn(kt.WRITING_STYLE, warning)
        self.assertNotIn(f"{kt.WRITING_STYLE} (its template", warning)  # template unchanged
        # Without values nothing shows that an unmarked file is current (design D3).
        self.assertIn("a file not marked may be just as old", warning)
        self.assertIn("re-rendered if the stamp proves it untouched, and otherwise a "
                      "proposal", warning)
        self.assertEqual(e["CLAUDE.md"]["flags"], ["HAS_TEAM"])
        self.assertIn("save values for HAS_TEAM (true or false), KB_NAME, KB_OWNER, "
                      "PRIMARY_LANGUAGE, TEAM_NAME to .kb-onboard.json", warning)
        self.assertIn("run this dry run again", warning)
        self.assertIn("payload/render/<path>", warning)
        line = next(x for x in planner.summary(p).splitlines() if x.strip().startswith("AGENTS.md:"))
        self.assertIn("cannot be re-rendered: .kb-onboard.json is missing (needs KB_NAME, KB_OWNER)",
                      line)
        self.assertEqual(p["questions"], [])  # apply's values are not the route here

    def test_values_saved_then_each_file_is_a_proposal(self):
        (self.base / kt.ONBOARD_VALUES).unlink()
        fx.git(self.base, "add", "-A")
        fx.git(self.base, "commit", "-q", "-m", "no render inputs")
        stamp = kt.read_stamp(self.base)
        for entry in stamp["rendered"].values():
            entry["output_hash"] = None  # what an adoption without values records
        self.edit(kt.STAMP, kt.dump_json(stamp).decode("utf-8"))
        # The owner's answers, written by the agent before the second dry run.
        fx.write_tree(self.base, {kt.ONBOARD_VALUES: kt.dump_json(fx.VALUES)})
        p = self.plan("0.3.0", changes={"AGENTS.template.md": self.NEW_AGENTS})
        e = self.rendered(p)["AGENTS.md"]
        self.assertEqual((e["status"], e["writable"], e["missing"]), ("edited", False, []))
        self.assertFalse(any(w.startswith(".kb-onboard.json is missing") for w in p["warnings"]))
        self.assertTrue(p["track_onboard"])

    def test_null_output_hash_is_a_proposal_that_says_why(self):
        # Adoption records null when the file is not the release's rendering: an older
        # rendering and an owner's edit look the same.
        stamp = kt.read_stamp(self.base)
        stamp["rendered"]["AGENTS.md"]["output_hash"] = None
        self.edit(kt.STAMP, kt.dump_json(stamp).decode("utf-8"))
        p = self.plan("0.3.0", changes={"AGENTS.template.md": self.NEW_AGENTS})
        e = self.rendered(p)["AGENTS.md"]
        self.assertEqual((e["requested"], e["status"], e["writable"]), (True, "edited", False))
        line = next(x for x in planner.summary(p).splitlines() if x.strip().startswith("AGENTS.md:"))
        self.assertIn("not provably untouched", line)
        self.assertNotIn("edited by hand", line)

    def test_rerender_requests_all_three(self):
        changes = {"AGENTS.template.md": self.NEW_AGENTS}
        e = self.rendered(self.plan("0.3.0", changes=changes, rerender=True))
        self.assertTrue(all(v["requested"] for v in e.values()))
        self.assertFalse(any(v["by_default"] for v in e.values()))

    def test_hand_edited_is_a_proposal(self):
        self.edit("AGENTS.md", "# Test KB\n\nmy notes\n")
        e = self.rendered(self.plan(changes={"AGENTS.template.md": self.NEW_AGENTS},
                                    rerender=True))["AGENTS.md"]
        self.assertEqual((e["status"], e["writable"]), ("edited", False))

    def test_new_placeholder_is_a_question(self):
        p = self.plan(changes={"AGENTS.template.md": "# {{KB_NAME}}\n{{NEW_KEY}}\n"})
        e = self.rendered(p)["AGENTS.md"]
        self.assertEqual((e["status"], e["missing"]), ("missing-values", ["NEW_KEY"]))
        self.assertEqual(p["questions"], [{"path": "AGENTS.md", "missing": ["NEW_KEY"]}])

    def test_missing_render_inputs(self):
        (self.base / kt.ONBOARD_VALUES).unlink()
        p = self.plan(changes={"AGENTS.template.md": self.NEW_AGENTS}, rerender=True)
        self.assertEqual({e["status"] for e in p["rendered"]}, {"no-values"})

    def test_unchanged_template_is_current(self):
        self.assertEqual({e["status"] for e in self.plan()["rendered"]}, {"current"})

    def test_current_file_the_stamp_does_not_record_is_pending(self):
        # A proposal taken whole on a base already on the source's version: only apply can
        # record its output hash, so the plan must not stop at "up to date".
        stamp = kt.read_stamp(self.base)
        stamp["rendered"]["AGENTS.md"]["output_hash"] = None
        self.edit(kt.STAMP, kt.dump_json(stamp).decode("utf-8"))
        p = self.plan("0.2.0")
        e = self.rendered(p)["AGENTS.md"]
        L = kt.content_hash((self.base / "AGENTS.md").read_bytes())
        self.assertEqual((e["status"], p["up_to_date"]), ("current", False))
        self.assertEqual(p["stamp"]["rendered"]["AGENTS.md"]["output_hash"], L)
        self.assertIn("AGENTS.md: matches the new template; the stamp will record it",
                      planner.summary(p))

    def test_recorded_current_files_stay_up_to_date(self):
        self.assertTrue(self.plan("0.2.0")["up_to_date"])


class StaleReferenceTest(PlannerCase):
    """An instruction file the plan does not write may still name what the template
    removed or renamed: the plan says so, with the new name."""
    OLD = {".claude/commands/demo.md": "demo command\n"}
    MOVED = {".claude/commands/demo.md": None, ".claude/commands/b/demo.md": "demo command\n",
             ".claude/skills/demo/SKILL.md": None, ".claude/skills/demo/scripts/tool.py": None,
             ".claude/skills/brain-demo/SKILL.md": "---\nname: brain-demo\n---\n",
             ".claude/skills/brain-demo/scripts/tool.py": "print('tool v1')\n"}
    TEXT = ("# Test KB\n\nRun `/demo` (or /b:demo later), then "
            "`python .claude/skills/demo/scripts/tool.py`.\nHooks: .claude/hooks/hook.py. "
            "Mine: .claude/skills/mine/SKILL.md and /mine. See https://example.com/demo "
            "and .claude/skills/demo/SKILL.md.\n")

    def setUp(self):
        self.tmp = fx.TempDir()
        self.base = make_instance(self.tmp.path / "kb", files=fx.template("0.2.0", self.OLD))
        self.n = 0

    def stale(self, plan):
        return [w for w in plan["warnings"] if "no longer ships" in w]

    def test_old_command_and_old_script_path_are_named_with_their_new_names(self):
        self.edit("AGENTS.md", self.TEXT)
        p = self.plan("0.3.0", changes={**self.OLD, **self.MOVED})
        self.assertEqual(self.stale(p), [
            "AGENTS.md names what this release no longer ships: /demo (now /b:demo), "
            ".claude/skills/demo/scripts/tool.py (now .claude/skills/brain-demo/scripts/tool.py), "
            ".claude/skills/demo/SKILL.md (now .claude/skills/brain-demo/SKILL.md)"])
        self.assertIn("WARNING: AGENTS.md names what this release no longer ships",
                      planner.summary(p))

    def test_nothing_stale_while_the_template_still_ships_it(self):
        self.edit("AGENTS.md", self.TEXT)
        self.assertEqual(self.stale(self.plan("0.3.0", changes=self.OLD)), [])

    def test_a_starter_note_the_template_dropped_is_not_named(self):
        # Seeded files stay in the base when the template drops them.
        self.assertIn("content/REFERENCE/Example.md", fx.git(self.base, "ls-files").splitlines())
        self.edit("AGENTS.md", "# Test KB\n\nSee content/REFERENCE/Example.md.\n")
        p = self.plan("0.3.0", changes={**self.OLD, "content/REFERENCE/Example.md": None})
        self.assertEqual(self.stale(p), [])

    def test_a_file_the_plan_rewrites_is_not_scanned(self):
        # An untouched AGENTS.md that names /demo follows its changed template by default:
        # the old text goes with the re-render.
        old_tpl = {**self.OLD, "AGENTS.template.md": "# {{KB_NAME}}\n\nRun /demo.\n"}
        self.tmp.cleanup()
        self.tmp = fx.TempDir()
        self.base = make_instance(self.tmp.path / "kb", files=fx.template("0.2.0", old_tpl))
        self.assertIn("/demo", (self.base / "AGENTS.md").read_text(encoding="utf-8"))
        p = self.plan("0.3.0", changes={**self.MOVED,
                                        "AGENTS.template.md": "# {{KB_NAME}}\n\nRun /b:demo.\n"})
        e = {x["path"]: x for x in p["rendered"]}["AGENTS.md"]
        self.assertEqual((e["requested"], e["writable"]), (True, True))
        self.assertEqual(self.stale(p), [])

    def test_an_untouched_file_the_plan_leaves_points_to_its_re_render(self):
        # Writable but not requested: an edit by hand would make the file the owner's for
        # good, while its re-render replaces the old names.
        old_tpl = {**self.OLD, "CLAUDE.template.md": "@AGENTS.md\n\nRun /demo.\n"}
        self.tmp.cleanup()
        self.tmp = fx.TempDir()
        self.base = make_instance(self.tmp.path / "kb", files=fx.template("0.2.0", old_tpl))
        p = self.plan("0.3.0", changes={**self.MOVED,
                                        "CLAUDE.template.md": "@AGENTS.md\n\nRun /b:demo.\n"})
        e = {x["path"]: x for x in p["rendered"]}["CLAUDE.md"]
        self.assertEqual((e["requested"], e["writable"]), (False, True))
        self.assertEqual(self.stale(p), [
            "CLAUDE.md names what this release no longer ships: /demo (now /b:demo). The "
            "file is untouched: re-render it (\"rerender\" in the decisions) rather than "
            "edit it, which would make it yours for good"])


class SeededAndAuthorTest(PlannerCase):
    def test_seeded_changes_are_information_only(self):
        p = self.plan(changes={"README.md": "# New product page\n",
                               "content/templates/book.md": "# {{title}} v2\n",
                               "content/REFERENCE/New.md": "# New\n"})
        paths = {a["path"] for a in p["actions"]} | {q["path"] for q in p["questions"]}
        self.assertFalse(any(x == "README.md" or x.startswith("content/") for x in paths), paths)
        self.assertEqual({(s["path"], s["change"]) for s in p["info"]["seeded"]}, {
            ("README.md", "changed upstream"),
            ("content/templates/book.md", "changed upstream"),
            ("content/REFERENCE/New.md", "added upstream")})

    def test_pristine_author_leftover_is_proposed_for_deletion(self):
        self.edit("CONTRIBUTING.md", "# Contributing to the template\n")
        a = self.by_path(self.plan())["CONTRIBUTING.md"]
        self.assertEqual((a["kind"], a["selected"]), ("author-delete", True))

    def test_own_author_path_is_left_alone(self):
        self.edit("CONTRIBUTING.md", "# How to contribute to my base\n")
        p = self.plan()
        self.assertNotIn("CONTRIBUTING.md", self.by_path(p))
        self.assertEqual(p["info"]["author_kept"], ["CONTRIBUTING.md"])

    def test_author_files_never_copied(self):
        p = self.plan()
        self.assertFalse(any(x.startswith("openspec/") or x == "CONTRIBUTING.md"
                             for x in p["stamp"]["files"]))


class HandOverTest(PlannerCase):
    """add-type-homes: schema.yml moves from the owned to the seeded class. The upgrade
    that brings that manifest keeps the base's file, pristine, edited or deleted."""

    def plan_handover(self):
        return self.plan(changes={
            ".kb-manifest.json": fx.manifest("0.3.0", classes=fx.seeded_schema_classes()),
            "schema.yml": "format: 2\ntypes: {}\n"})

    def check(self, p):
        self.assertNotIn("schema.yml", self.by_path(p))
        self.assertNotIn("schema.yml", p["stamp"]["files"])
        self.assertIn("schema.yml", p["stamp"]["seeded"])
        self.assertEqual(p["info"]["handed_over"], ["schema.yml"])
        self.assertNotIn("schema.yml", {s["path"] for s in p["info"]["seeded"]})
        self.assertIn("Now your base's own (kept as it is; no upgrade writes it again): "
                      "schema.yml", planner.summary(p))

    def test_pristine_file_is_neither_updated_nor_deleted(self):
        self.check(self.plan_handover())

    def test_edited_file_is_kept_without_a_question(self):
        self.edit("schema.yml", "types: [note, mine]\n")
        p = self.plan_handover()
        self.check(p)
        self.assertEqual(p["questions"], [])

    def test_deleted_file_is_not_restored(self):
        (self.base / "schema.yml").unlink()
        fx.git(self.base, "add", "-A")
        fx.git(self.base, "commit", "-q", "-m", "drop schema")
        self.check(self.plan_handover())

    def test_full_cycle_leaves_the_file_alone(self):
        before = (self.base / "schema.yml").read_bytes()
        src = fx.write_tree(self.tmp.path / "srcfull", fx.template("0.3.0", {
            ".kb-manifest.json": fx.manifest("0.3.0", classes=fx.seeded_schema_classes()),
            "schema.yml": "format: 2\ntypes: {}\n",
            ".claude/hooks/hook.py": "print('hook v3')\n"}))
        planfile = self.tmp.path / "plan.json"
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(src),
                                "--out", str(planfile), *fx.CONSENT)
        self.assertEqual(code, 0, err)
        decisions = self.tmp.path / "decisions.json"
        decisions.write_text("{}", encoding="utf-8")
        for args in (("apply", "--plan", str(planfile), "--decisions", str(decisions)),
                     ("commit", "--plan", str(planfile))):
            code, out, err = fx.run(*args)
            self.assertEqual(code, 0, err)
        self.assertEqual((self.base / "schema.yml").read_bytes(), before)
        stamp = json.loads((self.base / kt.STAMP).read_text(encoding="utf-8"))
        self.assertNotIn("schema.yml", stamp["files"])
        self.assertEqual(fx.git(self.base, "status", "--porcelain"), "")


class PlanCommandTest(PlannerCase):
    def run_plan(self, *extra, source=None):
        src = source or fx.write_tree(self.tmp.path / "srcdir", fx.template("0.3.0", {
            ".claude/hooks/hook.py": "print('hook v2')\n"}))
        return fx.run("plan", "--instance", str(self.base), "--source", str(src),
                      "--out", str(self.tmp.path / "plan.json"), *fx.CONSENT, *extra)

    def test_plan_changes_nothing(self):
        before = fx.tree_hashes(self.base)
        code, out, err = self.run_plan("--diff", "all")
        self.assertEqual(code, 0, err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_plan_file_and_summary(self):
        code, out, err = self.run_plan("--diff", ".claude/hooks/hook.py")
        plan = json.loads((self.tmp.path / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual((plan["mode"], plan["from_version"], plan["to_version"]),
                         ("upgrade", "0.2.0", "0.3.0"))
        self.assertTrue((Path(plan["payload"]) / "src/.claude/hooks/hook.py").is_file())
        self.assertIn("Upgrade: 0.2.0 -> 0.3.0", out)
        self.assertIn("!! BREAKING", out)
        self.assertIn("+print('hook v2')", out)
        self.assertIn("Plan: ", out)

    def test_default_plan_location_is_the_temp_dir(self):
        src = fx.write_tree(self.tmp.path / "s", fx.template("0.3.0"))
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(src),
                                *fx.CONSENT)
        path = Path(out.strip().splitlines()[-2].split("Plan: ", 1)[1])
        try:
            self.assertEqual(path.parent.parent, Path(tempfile.gettempdir()).resolve())
            self.assertTrue(path.parent.name.startswith("kb-upgrade-"))
        finally:
            shutil.rmtree(path.parent, ignore_errors=True)

    def test_up_to_date(self):
        src = fx.write_tree(self.tmp.path / "same", V2)
        code, out, err = self.run_plan(source=src)
        self.assertEqual(code, 0, err)
        self.assertIn("Up to date", out)

    def test_older_source_refused(self):
        before = fx.tree_hashes(self.base)
        src = fx.write_tree(self.tmp.path / "old", fx.template("0.1.0"))
        code, out, err = self.run_plan(source=src)
        self.assertEqual(code, 1)
        self.assertIn("downgrades are not supported", err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_without_stamp_suggests_adopt(self):
        (self.base / kt.STAMP).unlink()
        code, out, err = self.run_plan()
        self.assertEqual(code, 1)
        self.assertIn("--adopt", err)

    def test_warnings(self):
        fx.git(self.base, "rm", "-q", "--cached", kt.ONBOARD_VALUES)
        fx.git(self.base, "commit", "-q", "-m", "untrack values")
        (self.base / ".claude/hooks/hook.py").write_text("print('hook v1')\n# wip\n", encoding="utf-8")
        tpl = self.tmp.path / "tplrepo"
        fx.git_init(tpl)
        fx.commit_tree(tpl, fx.template("0.3.0", {".claude/hooks/hook.py": "print('hook v2')\n"}), "x")
        code, out, err = self.run_plan(source=tpl)
        self.assertEqual(code, 0, err)
        self.assertIn("not a release", out)
        self.assertIn(f"{kt.ONBOARD_VALUES} is not tracked", out)
        self.assertIn("uncommitted changes in planned paths", out)


# No test may leave a kb-upgrade-* folder in the temp directory (fixtures.py).
tearDownModule = fx.tear_down_module


if __name__ == "__main__":
    unittest.main()
