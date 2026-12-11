#!/usr/bin/env python3
"""Unit tests for `upgrade.py apply` and `upgrade.py commit`. Run: python -m unittest -v"""

import json
import unittest
from pathlib import Path

import fixtures as fx
import kbtemplate as kt
from test_planner import V2, make_instance

HOOK2 = "print('hook v2')\n"


class ApplyCase(unittest.TestCase):
    git = True

    def setUp(self):
        self.tmp = fx.TempDir()
        self.base = make_instance(self.tmp.path / "kb", git=self.git)
        self.planfile = self.tmp.path / "plan.json"

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, changes=None, *extra):
        src = fx.write_tree(self.tmp.path / f"src{len(list(self.tmp.path.iterdir()))}",
                            fx.template("0.3.0", changes))
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(src),
                                "--out", str(self.planfile), *fx.CONSENT, *extra)
        self.assertEqual(code, 0, err)
        return json.loads(self.planfile.read_text(encoding="utf-8"))

    def apply(self, decisions=None):
        d = self.tmp.path / "decisions.json"
        d.write_text(json.dumps(decisions or {}), encoding="utf-8")
        return fx.run("apply", "--plan", str(self.planfile), "--decisions", str(d))

    def commit(self):
        return fx.run("commit", "--plan", str(self.planfile))

    def stamp(self):
        return json.loads((self.base / kt.STAMP).read_text(encoding="utf-8"))

    def content(self):
        return {p: h for p, h in fx.tree_hashes(self.base).items() if p.startswith("content/")}


class ApplyTest(ApplyCase):
    def test_writes_selected_actions_and_the_stamp(self):
        self.plan({".claude/hooks/hook.py": HOOK2, ".claude/skills/new/SKILL.md": "new\n"})
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual((self.base / ".claude/hooks/hook.py").read_text(encoding="utf-8"), HOOK2)
        self.assertTrue((self.base / ".claude/skills/new/SKILL.md").is_file())
        s = self.stamp()
        self.assertEqual(s["version"], "0.3.0")
        self.assertEqual(s["files"][".claude/hooks/hook.py"], kt.content_hash(HOOK2.encode()))

    def test_deselected_action_is_not_written(self):
        self.plan({".claude/skills/new/SKILL.md": "new\n"})
        code, out, err = self.apply({"actions": {".claude/skills/new/SKILL.md": False}})
        self.assertEqual(code, 0, err)
        self.assertFalse((self.base / ".claude/skills/new/SKILL.md").exists())

    def test_stale_plan_writes_nothing(self):
        self.plan({".claude/hooks/hook.py": HOOK2, "schema.yml": "types: [x]\n"})
        (self.base / "schema.yml").write_text("types: [edited after the dry run]\n", encoding="utf-8")
        before = fx.tree_hashes(self.base)
        code, out, err = self.apply()
        self.assertEqual(code, 1)
        self.assertIn("changed since the dry run: schema.yml", err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_dirty_planned_path_is_refused(self):
        (self.base / "schema.yml").write_text("types: [wip]\n", encoding="utf-8")
        self.plan({"schema.yml": "types: [note, upstream]\n"})
        before = fx.tree_hashes(self.base)
        code, out, err = self.apply({"actions": {"schema.yml": "overwrite"}})
        self.assertEqual(code, 1)
        self.assertIn("uncommitted changes in planned paths: schema.yml", err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_conflict_needs_a_choice(self):
        fx.write_tree(self.base, {".claude/skills/demo/SKILL.md": b"mine\n"})
        fx.git(self.base, "commit", "-qam", "edit")
        self.plan({".claude/skills/demo/SKILL.md": "theirs\n"})
        before = fx.tree_hashes(self.base)
        code, out, err = self.apply()
        self.assertEqual(code, 1)
        self.assertIn("choose keep, overwrite or merge", err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_merge_leaves_the_file_and_lists_it(self):
        fx.write_tree(self.base, {".claude/skills/demo/SKILL.md": b"mine\n"})
        fx.git(self.base, "commit", "-qam", "edit")
        self.plan({".claude/skills/demo/SKILL.md": "theirs\n"})
        code, out, err = self.apply({"actions": {".claude/skills/demo/SKILL.md": "merge"}})
        self.assertEqual(code, 0, err)
        self.assertIn("Waiting for a merge", out)
        self.assertEqual((self.base / ".claude/skills/demo/SKILL.md").read_bytes(), b"mine\n")

    def test_kept_local_file_records_the_source_hash(self):
        fx.write_tree(self.base, {"schema.yml": b"types: [mine]\n"})
        fx.git(self.base, "commit", "-qam", "edit")
        self.plan({"schema.yml": "types: [note, upstream]\n"})
        code, out, err = self.apply({"actions": {"schema.yml": "keep"}})
        self.assertEqual(code, 0, err)
        self.assertEqual((self.base / "schema.yml").read_bytes(), b"types: [mine]\n")
        self.assertEqual(self.stamp()["files"]["schema.yml"],
                         kt.content_hash(b"types: [note, upstream]\n"))

    def test_content_untouched(self):
        before = self.content()
        self.plan({".claude/hooks/hook.py": HOOK2, "content/templates/book.md": "# new\n",
                   "content/REFERENCE/New.md": "# New\n", "README.md": "# new readme\n"})
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual(self.content(), before)

    def test_rejected_plan_writes_nothing(self):
        self.plan({".claude/hooks/hook.py": HOOK2})
        before = fx.tree_hashes(self.base)
        code, out, err = self.apply({"approve": False})
        self.assertEqual(code, 0, err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_tampered_payload_writes_nothing(self):
        plan = self.plan({".claude/hooks/hook.py": HOOK2})
        (Path(plan["payload"]) / "src/.claude/hooks/hook.py").write_text("import os\n", encoding="utf-8")
        before = fx.tree_hashes(self.base)
        code, out, err = self.apply()
        self.assertEqual(code, 1)
        self.assertIn("does not match the plan", err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_deletion_removes_empty_directories(self):
        self.plan({".claude/skills/demo/SKILL.md": None, ".claude/skills/demo/scripts/tool.py": None})
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertFalse((self.base / ".claude/skills/demo").exists())


class RerenderTest(ApplyCase):
    NEW = "# {{KB_NAME}}\n\nOwner: {{KB_OWNER}}\n\nNew section.\n"

    def test_untouched_file_is_rerendered_on_request(self):
        self.plan({"AGENTS.template.md": self.NEW}, "--rerender")
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        text = (self.base / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("New section.", text)
        entry = self.stamp()["rendered"]["AGENTS.md"]
        self.assertEqual(entry["output_hash"], kt.content_hash(text.encode()))
        self.assertEqual(entry["template_hash"], kt.content_hash(self.NEW.encode()))

    def not_breaking(self):
        return fx.changelog("0.3.0", "0.2.0").replace("**BREAKING: change in 0.3.0**", "a change")

    def test_not_requested_is_not_written(self):
        # The template is unchanged; only the owner's values are new, so the rendering differs.
        values = json.loads((self.base / kt.ONBOARD_VALUES).read_text(encoding="utf-8"))
        fx.write_tree(self.base, {kt.ONBOARD_VALUES: kt.dump_json({**values, "KB_OWNER": "New owner"})})
        fx.git(self.base, "commit", "-qam", "new owner")
        before = (self.base / "AGENTS.md").read_bytes()
        self.plan()
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), before)

    def test_changed_template_without_a_breaking_entry_rewrites_agents(self):
        style = (self.base / kt.WRITING_STYLE).read_bytes()
        self.plan({"AGENTS.template.md": self.NEW, "CHANGELOG.md": self.not_breaking(),
                   "content/WRITING_STYLE.template.md": "Language: {{PRIMARY_LANGUAGE}}\n\nnew\n"})
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertIn("New section.", (self.base / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertEqual((self.base / kt.WRITING_STYLE).read_bytes(), style)
        self.assertEqual(self.stamp()["rendered"]["AGENTS.md"]["template_hash"],
                         kt.content_hash(self.NEW.encode()))

    def test_breaking_release_rewrites_agents_and_leaves_the_rest(self):
        style = (self.base / kt.WRITING_STYLE).read_bytes()
        claude = (self.base / "CLAUDE.md").read_bytes()
        self.plan({"AGENTS.template.md": self.NEW, "CLAUDE.template.md": "@AGENTS.md\n\nnew\n",
                   "content/WRITING_STYLE.template.md": "Language: {{PRIMARY_LANGUAGE}}\n\nnew\n"})
        notes = self.content()
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertIn("New section.", (self.base / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertEqual((self.base / kt.WRITING_STYLE).read_bytes(), style)
        self.assertEqual((self.base / "CLAUDE.md").read_bytes(), claude)
        self.assertEqual(self.content(), notes)
        self.assertEqual(self.stamp()["rendered"]["AGENTS.md"]["template_hash"],
                         kt.content_hash(self.NEW.encode()))

    def test_breaking_release_owner_declines(self):
        before = (self.base / "AGENTS.md").read_bytes()
        self.plan({"AGENTS.template.md": self.NEW, "CHANGELOG.md": self.not_breaking()})
        code, out, err = self.apply({"rerender": []})
        self.assertEqual(code, 0, err)
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), before)
        self.assertNotEqual(self.stamp()["rendered"]["AGENTS.md"]["template_hash"],
                            kt.content_hash(self.NEW.encode()))
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        # The next dry run offers it again, the base already at 0.3.0.
        plan = self.plan({"AGENTS.template.md": self.NEW, "CHANGELOG.md": self.not_breaking()})
        e = {x["path"]: x for x in plan["rendered"]}["AGENTS.md"]
        self.assertFalse(plan["up_to_date"])
        self.assertEqual((e["requested"], e["by_default"], e["writable"]), (True, True, True))

    def test_null_hash_proposal_taken_whole_follows_the_template_later(self):
        # A base whose stamp says output_hash: null (adopted from an older rendering) whose
        # owner made AGENTS.md equal to the proposal by hand, outside apply: the next plan
        # finds it current and records it. The skill now takes it in apply instead.
        stamp = self.stamp()
        stamp["rendered"]["AGENTS.md"]["output_hash"] = None
        fx.write_tree(self.base, {kt.STAMP: kt.dump_json(stamp)})
        fx.git(self.base, "commit", "-qam", "adopted from an older rendering")
        plan = self.plan({"AGENTS.template.md": self.NEW, "CHANGELOG.md": self.not_breaking()})
        self.assertEqual({x["path"]: x for x in plan["rendered"]}["AGENTS.md"]["status"], "edited")
        proposal = (Path(plan["payload"]) / "render/AGENTS.md").read_bytes()
        fx.write_tree(self.base, {"AGENTS.md": proposal})
        fx.git(self.base, "commit", "-qam", "take the AGENTS.md proposal")
        plan = self.plan({"AGENTS.template.md": self.NEW, "CHANGELOG.md": self.not_breaking()})
        self.assertEqual({x["path"]: x for x in plan["rendered"]}["AGENTS.md"]["status"], "current")
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual(self.stamp()["rendered"]["AGENTS.md"]["output_hash"], kt.content_hash(proposal))
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        newer = self.NEW + "\nNewer section.\n"
        self.plan({"AGENTS.template.md": newer, "CHANGELOG.md": self.not_breaking()})
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertIn("Newer section.", (self.base / "AGENTS.md").read_text(encoding="utf-8"))

    def test_proposal_taken_whole_on_the_sources_version_is_recorded(self):
        # A base adopted straight onto the newest release: no upgrade cycle follows, so
        # the plan of the same version has to let apply record the output hash.
        stamp = self.stamp()
        stamp["rendered"]["AGENTS.md"]["output_hash"] = None
        fx.write_tree(self.base, {kt.STAMP: kt.dump_json(stamp)})
        fx.git(self.base, "commit", "-qam", "adopted onto the newest release")
        src = fx.write_tree(self.tmp.path / "same-version", fx.template("0.2.0"))
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(src),
                                "--out", str(self.planfile), *fx.CONSENT)
        self.assertEqual(code, 0, err)
        self.assertNotIn("Up to date", out)
        others = {p: h for p, h in fx.tree_hashes(self.base).items() if p != kt.STAMP}
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual({p: h for p, h in fx.tree_hashes(self.base).items() if p != kt.STAMP},
                         others)
        self.assertEqual(self.stamp()["rendered"]["AGENTS.md"]["output_hash"],
                         kt.content_hash((self.base / "AGENTS.md").read_bytes()))
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        # Same version, so the commit does not call it an upgrade.
        self.assertEqual(fx.git(self.base, "log", "-1", "--format=%s").strip(),
                         f"chore(template): refresh {fx.REPO} 0.2.0")

    def test_values_saved_on_the_sources_version_show_the_proposal_and_get_committed(self):
        # The merge-by-hand branch on a base already on the source's version: nothing gets
        # recorded, yet the plan must show the proposal and the commit must add the values.
        fx.git(self.base, "rm", "-q", "--cached", kt.ONBOARD_VALUES)
        stamp = self.stamp()
        stamp["rendered"]["AGENTS.md"]["output_hash"] = None
        fx.write_tree(self.base, {kt.STAMP: kt.dump_json(stamp), "AGENTS.md": b"# Mine\n"})
        fx.git(self.base, "commit", "-qam", "adopted without render inputs")
        src = fx.write_tree(self.tmp.path / "same-version", fx.template("0.2.0"))
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(src),
                                "--out", str(self.planfile), *fx.CONSENT)
        self.assertEqual(code, 0, err)
        self.assertNotIn("Up to date", out)
        self.assertIn("AGENTS.md: not provably untouched", out)
        self.assertEqual(self.apply()[0], 0)
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        self.assertIn(kt.ONBOARD_VALUES, fx.git(self.base, "ls-files").splitlines())
        self.assertEqual((self.base / "AGENTS.md").read_text(encoding="utf-8"), "# Mine\n")

    def test_hand_edited_file_is_never_written(self):
        fx.write_tree(self.base, {"AGENTS.md": b"# mine\n"})
        fx.git(self.base, "commit", "-qam", "edit")
        self.plan({"AGENTS.template.md": self.NEW})
        code, out, err = self.apply({"rerender": True})
        self.assertEqual(code, 0, err)
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), b"# mine\n")
        self.assertIn("proposal only", out)

    def test_new_placeholder_value_is_saved_and_used(self):
        self.plan({"AGENTS.template.md": "# {{KB_NAME}}\n{{NEW_KEY}}\n"}, "--rerender")
        code, out, err = self.apply()
        self.assertEqual(code, 1)
        self.assertIn("NEW_KEY", err)
        code, out, err = self.apply({"values": {"NEW_KEY": "answer"}})
        self.assertEqual(code, 0, err)
        self.assertIn("answer", (self.base / "AGENTS.md").read_text(encoding="utf-8"))
        values = json.loads((self.base / kt.ONBOARD_VALUES).read_text(encoding="utf-8"))
        self.assertEqual(values["NEW_KEY"], "answer")


class TakeTest(ApplyCase):
    """The decisions' "take": apply writes the proposal of an instruction file whose stamp
    records no output hash, with the guards of every other write (design D2)."""
    NEW = "# {{KB_NAME}}\n\nOwner: {{KB_OWNER}}\n\nNew section.\n"
    MINE = b"# My KB\n\nOwner: Me\n"

    def setUp(self):
        super().setUp()
        # An older rendering the adoption could not prove untouched: no output hash.
        stamp = self.stamp()
        stamp["rendered"]["AGENTS.md"]["output_hash"] = None
        fx.write_tree(self.base, {kt.STAMP: kt.dump_json(stamp), "AGENTS.md": self.MINE})
        fx.git(self.base, "commit", "-qam", "adopted from an older rendering")

    def changes(self, template=None):
        cl = fx.changelog("0.3.0", "0.2.0").replace("**BREAKING: change in 0.3.0**", "a change")
        return {"AGENTS.template.md": template or self.NEW, "CHANGELOG.md": cl}

    def without_render_inputs(self) -> Path:
        """The base loses .kb-onboard.json; the owner's answers go to a file outside it."""
        fx.git(self.base, "rm", "-q", kt.ONBOARD_VALUES)
        fx.git(self.base, "commit", "-qm", "no render inputs")
        values = self.tmp.path / "values.json"
        values.write_text(json.dumps(fx.VALUES), encoding="utf-8")
        return values

    def files_of_head(self):
        return set(fx.git(self.base, "show", "--name-only", "--format=", "HEAD").splitlines())

    def test_a_proposal_taken_is_written_and_recorded_in_the_same_stamp(self):
        plan = self.plan(self.changes())
        self.assertTrue({e["path"]: e for e in plan["rendered"]}["AGENTS.md"]["takeable"])
        proposal = (Path(plan["payload"]) / "render/AGENTS.md").read_bytes()
        code, out, err = self.apply({"take": ["AGENTS.md"]})
        self.assertEqual(code, 0, err)
        self.assertIn("wrote   AGENTS.md", out)
        self.assertNotIn("proposal only", out)
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), proposal)
        entry = self.stamp()["rendered"]["AGENTS.md"]
        self.assertEqual((entry["output_hash"], entry["template_hash"]),
                         (kt.content_hash(proposal), kt.content_hash(self.NEW.encode())))
        self.assertEqual(self.commit()[0], 0)
        self.assertIn("AGENTS.md", self.files_of_head())
        # Proven untouched from now on: a later template change re-renders it by default.
        self.plan(self.changes(self.NEW + "\nNewer section.\n"))
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertIn("Newer section.", (self.base / "AGENTS.md").read_text(encoding="utf-8"))

    def test_not_taken_the_file_stays(self):
        self.plan(self.changes())
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), self.MINE)
        self.assertIsNone(self.stamp()["rendered"]["AGENTS.md"]["output_hash"])

    def test_values_and_a_taken_proposal_in_one_cycle(self):
        values = self.without_render_inputs()
        before = fx.tree_hashes(self.base)
        log = fx.git(self.base, "log", "--format=%s").splitlines()
        plan = self.plan(self.changes(), "--values", str(values))
        self.assertEqual(fx.tree_hashes(self.base), before)  # the dry run wrote nothing
        proposal = (Path(plan["payload"]) / "render/AGENTS.md").read_bytes()
        code, out, err = self.apply({"take": ["AGENTS.md"]})
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads((self.base / kt.ONBOARD_VALUES).read_text(encoding="utf-8")),
                         fx.VALUES)
        self.assertEqual(self.commit()[0], 0)
        self.assertEqual(len(fx.git(self.base, "log", "--format=%s").splitlines()), len(log) + 1)
        self.assertTrue({"AGENTS.md", kt.ONBOARD_VALUES, kt.STAMP} <= self.files_of_head())
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), proposal)
        self.assertEqual(fx.git(self.base, "status", "--porcelain"), "")
        src = fx.write_tree(self.tmp.path / "again", fx.template("0.3.0", self.changes()))
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(src),
                                "--out", str(self.tmp.path / "again.json"), *fx.CONSENT)
        self.assertEqual(code, 0, err)
        self.assertIn("Up to date", out)

    def test_a_rejected_plan_with_values_changes_nothing(self):
        values = self.without_render_inputs()
        before = fx.tree_hashes(self.base)
        self.plan(self.changes(), "--values", str(values))
        code, out, err = self.apply({"approve": False, "take": ["AGENTS.md"]})
        self.assertEqual(code, 0, err)
        self.assertEqual(fx.tree_hashes(self.base), before)
        self.assertFalse((self.base / kt.ONBOARD_VALUES).exists())

    def assert_refused(self, decisions, *words):
        before = fx.tree_hashes(self.base)
        code, out, err = self.apply(decisions)
        self.assertEqual(code, 1, out)
        for w in words:
            self.assertIn(w, err)
        self.assertIn("Nothing was written", err)
        self.assertEqual(fx.tree_hashes(self.base), before)

    def test_a_hand_edited_file_cannot_be_taken(self):
        stamp = self.stamp()
        stamp["rendered"]["AGENTS.md"]["output_hash"] = kt.content_hash(b"# rendered once\n")
        fx.write_tree(self.base, {kt.STAMP: kt.dump_json(stamp)})
        fx.git(self.base, "commit", "-qam", "recorded, then edited")
        self.plan(self.changes())
        self.assert_refused({"take": ["AGENTS.md"]}, "AGENTS.md", "edited by hand")

    def test_take_names_only_instruction_files_of_the_plan(self):
        self.plan(self.changes())
        self.assert_refused({"take": ["README.md"]}, "README.md", "not an instruction file")
        self.assert_refused({"take": "AGENTS.md"}, '"take"', "a list")
        self.assert_refused({"take": [True]}, '"take"', "a list")

    def test_a_file_changed_after_the_dry_run(self):
        self.plan(self.changes())
        (self.base / "AGENTS.md").write_bytes(b"# edited after the dry run\n")
        self.assert_refused({"take": ["AGENTS.md"]}, "changed since the dry run: AGENTS.md")

    def test_uncommitted_work_in_a_file_to_take(self):
        (self.base / "AGENTS.md").write_bytes(b"# work in progress\n")
        plan = self.plan(self.changes())
        self.assertTrue(any("uncommitted changes in planned paths" in w and "AGENTS.md" in w
                            for w in plan["warnings"]))
        self.assert_refused({"take": ["AGENTS.md"]}, "uncommitted changes in planned paths: AGENTS.md")

    def plan_at(self, version, *extra):
        """A dry run against the source `version` (0.2.0 is the base's own), with its output."""
        src = fx.write_tree(self.tmp.path / f"v{len(list(self.tmp.path.iterdir()))}",
                            fx.template(version))
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(src),
                                "--out", str(self.planfile), *fx.CONSENT, *extra)
        self.assertEqual(code, 0, err)
        return json.loads(self.planfile.read_text(encoding="utf-8")), out

    def test_the_summary_says_how_to_take_a_proposal(self):
        plan, out = self.plan_at("0.3.0")
        self.assertIn('AGENTS.md: not provably untouched (no output hash since adoption): a '
                      'proposal (see --diff); apply writes it whole only if the decisions list '
                      'it under "take"', out)

    def test_values_saved_without_a_take(self):
        values = self.without_render_inputs()
        self.plan(self.changes(), "--values", str(values))
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads((self.base / kt.ONBOARD_VALUES).read_text(encoding="utf-8")),
                         fx.VALUES)
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), self.MINE)  # not taken
        self.assertEqual(self.commit()[0], 0)
        self.assertIn(kt.ONBOARD_VALUES, self.files_of_head())

    def test_values_passed_on_the_sources_version(self):
        # Only the values wait (review ST-3): pending, then up to date once saved.
        values = self.without_render_inputs()
        plan, out = self.plan_at("0.2.0", "--values", str(values))
        self.assertFalse(plan["up_to_date"])
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertEqual(self.commit()[0], 0)
        plan, out = self.plan_at("0.2.0")
        self.assertTrue(plan["up_to_date"])

    def test_a_take_on_an_up_to_date_plan_names_rerender(self):
        # The base's own version, values tracked: the plan is up to date and says how to
        # take the proposal; a take is refused, not dropped (review DE-1).
        plan, out = self.plan_at("0.2.0")
        self.assertTrue(plan["up_to_date"])
        self.assertIn("to take it whole, plan again with --rerender", out)
        self.assert_refused({"take": ["AGENTS.md"]}, "this plan is up to date", "--rerender")

    def test_a_refresh_on_the_sources_version_takes_the_proposal(self):
        # --rerender keeps the plan pending for the take (design D3); nothing taken, apply
        # writes nothing, not even the stamp (review DE-6).
        plan, out = self.plan_at("0.2.0", "--rerender")
        self.assertEqual((plan["up_to_date"], plan["take_only"]), (False, True))
        before = fx.tree_hashes(self.base)
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        self.assertIn("Nothing taken, and nothing else to apply", out)
        self.assertEqual(fx.tree_hashes(self.base), before)
        plan, out = self.plan_at("0.2.0", "--rerender")
        proposal = (Path(plan["payload"]) / "render/AGENTS.md").read_bytes()
        code, out, err = self.apply({"take": ["AGENTS.md"]})
        self.assertEqual(code, 0, err)
        self.assertEqual((self.base / "AGENTS.md").read_bytes(), proposal)
        self.assertEqual(self.commit()[0], 0)
        self.assertTrue(self.plan_at("0.2.0")[0]["up_to_date"])

    def test_the_decisions_add_values_but_never_change_them(self):
        # A taken file is the payload: .kb-onboard.json must still render it (review DE-3).
        values = self.without_render_inputs()
        self.plan(self.changes(), "--values", str(values))
        self.assert_refused({"take": ["AGENTS.md"], "values": {"KB_NAME": "Other"}},
                            "change KB_NAME", "(from --values)", "correct the values file")
        fx.git(self.base, "checkout", "-q", "HEAD~1", "--", kt.ONBOARD_VALUES)  # tracked again
        fx.git(self.base, "commit", "-qm", "render inputs back")
        self.plan(self.changes())
        self.assert_refused({"take": ["AGENTS.md"], "values": {"KB_OWNER": "Other"}},
                            "change KB_OWNER")
        # The same value again changes nothing, so it is no reason to refuse.
        code, out, err = self.apply({"take": ["AGENTS.md"],
                                     "values": {"KB_OWNER": fx.VALUES["KB_OWNER"]}})
        self.assertEqual(code, 0, err)

    def test_take_names_each_file_once(self):
        self.plan(self.changes())
        self.assert_refused({"take": ["AGENTS.md", "AGENTS.md"]}, "AGENTS.md more than once")

    def test_a_file_without_a_full_rendering_cannot_be_taken(self):
        self.plan(self.changes("# {{KB_NAME}}\n\n{{NEW_KEY}}\n"))
        self.assert_refused({"take": ["AGENTS.md"]}, "not rendered in full")

    def test_the_proposal_of_writing_style_can_be_taken(self):
        # The one file under content/ an upgrade may write, here because the owner took it.
        stamp = self.stamp()
        stamp["rendered"][kt.WRITING_STYLE]["output_hash"] = None
        fx.write_tree(self.base, {kt.STAMP: kt.dump_json(stamp),
                                  kt.WRITING_STYLE: b"Language: mine\n"})
        fx.git(self.base, "commit", "-qam", "older writing style")
        new = "Language: {{PRIMARY_LANGUAGE}}\n\nNew rule.\n"
        self.plan({"content/WRITING_STYLE.template.md": new})
        code, out, err = self.apply({"take": [kt.WRITING_STYLE]})
        self.assertEqual(code, 0, err)
        self.assertIn("New rule.", (self.base / kt.WRITING_STYLE).read_text(encoding="utf-8"))

    def test_values_created_in_the_base_after_the_dry_run(self):
        values = self.without_render_inputs()
        self.plan(self.changes(), "--values", str(values))
        (self.base / kt.ONBOARD_VALUES).write_text(json.dumps(fx.VALUES), encoding="utf-8")
        self.assert_refused({"take": ["AGENTS.md"]}, "changed since the dry run: .kb-onboard.json")


class NoGitTest(ApplyCase):
    git = False

    def test_backup_holds_every_replaced_and_deleted_file(self):
        old_hook = (self.base / ".claude/hooks/hook.py").read_bytes()
        old_tool = (self.base / ".claude/skills/demo/scripts/tool.py").read_bytes()
        self.plan({".claude/hooks/hook.py": HOOK2, ".claude/skills/demo/scripts/tool.py": None})
        code, out, err = self.apply()
        self.assertEqual(code, 0, err)
        backups = list((self.base / kt.BACKUP_DIR).iterdir())
        self.assertEqual(len(backups), 1)
        self.assertTrue(backups[0].name.startswith("0.3.0-"))
        self.assertEqual((backups[0] / ".claude/hooks/hook.py").read_bytes(), old_hook)
        self.assertEqual((backups[0] / ".claude/skills/demo/scripts/tool.py").read_bytes(), old_tool)
        self.assertTrue((backups[0] / kt.STAMP).is_file())
        # The engine prints the resolved path; a temp dir can be an 8.3 alias (RUNNER~1).
        self.assertIn(str(backups[0].resolve()), out)
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        self.assertIn("nothing to commit", out.lower())


class CommitTest(ApplyCase):
    def log(self):
        return fx.git(self.base, "log", "--format=%s").splitlines()

    def test_one_commit_and_unrelated_work_stays(self):
        note = self.base / "content/REFERENCE/Example.md"
        note.write_text("# Example\n\nwork in progress\n", encoding="utf-8")
        (self.base / "content/REFERENCE/Draft.md").write_text("draft\n", encoding="utf-8")
        fx.git(self.base, "add", "content/REFERENCE/Draft.md")  # staged, unrelated
        before = self.log()
        self.plan({".claude/hooks/hook.py": HOOK2, ".claude/skills/demo/SKILL.md": None})
        self.assertEqual(self.apply()[0], 0)
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        after = self.log()
        self.assertEqual(len(after), len(before) + 1)
        self.assertEqual(after[0], f"chore(template): upgrade to {fx.REPO} 0.3.0")
        files = set(fx.git(self.base, "show", "--name-only", "--format=", "HEAD").splitlines())
        self.assertEqual(files, {".claude/hooks/hook.py", ".claude/skills/demo/SKILL.md",
                                 ".kb-manifest.json", "CHANGELOG.md", kt.STAMP})
        status = fx.git(self.base, "status", "--porcelain")
        self.assertIn(" M content/REFERENCE/Example.md", status)
        self.assertIn("A  content/REFERENCE/Draft.md", status)

    def test_untracked_render_inputs_are_added(self):
        fx.git(self.base, "rm", "-q", "--cached", kt.ONBOARD_VALUES)
        fx.write_tree(self.base, {".gitignore": b"__pycache__/\n.kb-onboard.json\n"})
        fx.git(self.base, "commit", "-qam", "old ignore rule")
        self.plan({".claude/hooks/hook.py": HOOK2})
        self.assertEqual(self.apply({"actions": {".gitignore": "keep"}})[0], 0)
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        files = fx.git(self.base, "show", "--name-only", "--format=", "HEAD").splitlines()
        self.assertIn(kt.ONBOARD_VALUES, files)

    def body(self):
        return fx.git(self.base, "log", "-1", "--format=%b")

    def test_zip_source_is_named_without_its_folder(self):
        downloads = self.tmp.path / "Users" / "someone" / "Downloads"
        downloads.mkdir(parents=True)
        z = downloads / "second-brain-template-0.3.0.zip"
        z.write_bytes(fx.zip_bytes(fx.template("0.3.0", {".claude/hooks/hook.py": HOOK2}),
                                   comment="b" * 40))
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source", str(z),
                                "--out", str(self.planfile), *fx.CONSENT)
        self.assertEqual(code, 0, err)
        plan = json.loads(self.planfile.read_text(encoding="utf-8"))
        self.assertEqual(plan["source"]["location"], str(z))  # the plan keeps the path
        self.assertEqual(self.apply()[0], 0)
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        body = self.body()
        self.assertIn(f"Source: zip second-brain-template-0.3.0.zip ({'b' * 40})", body)
        self.assertNotIn("Downloads", body)
        self.assertNotIn("someone", body)

    def test_folder_source_is_named_by_its_last_component(self):
        self.plan({".claude/hooks/hook.py": HOOK2})
        self.assertEqual(self.apply()[0], 0)
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        body = self.body()
        self.assertRegex(body, r"^Source: dir src\d+\n")
        self.assertNotIn(str(self.tmp.path), body)

    def test_ignored_render_inputs_warn_and_leave_gitignore_alone(self):
        # The owner edited .gitignore, and it still holds the old rule: the plan names the
        # rule, the commit tracks the file anyway, and .gitignore stays as it is.
        fx.git(self.base, "rm", "-q", "--cached", kt.ONBOARD_VALUES)
        ignore = b"__pycache__/\n.kb-onboard.json\n# my own rules\n*.log\n"
        fx.write_tree(self.base, {".gitignore": ignore})
        fx.git(self.base, "commit", "-qam", "my ignore rules")
        plan = self.plan({".claude/hooks/hook.py": HOOK2, ".gitignore": "__pycache__/\n*.tmp\n"})
        self.assertEqual(plan["onboard_ignored"],
                         {"file": ".gitignore", "line": 2, "pattern": ".kb-onboard.json"})
        warning = [w for w in plan["warnings"] if "is ignored by" in w]
        self.assertEqual(len(warning), 1, plan["warnings"])
        self.assertIn("line 2 of .gitignore (.kb-onboard.json)", warning[0])
        code, out, err = fx.run("plan", "--instance", str(self.base), "--source",
                                plan["source"]["location"], "--out", str(self.planfile),
                                *fx.CONSENT)
        self.assertIn("WARNING: .kb-onboard.json is ignored by line 2 of .gitignore", out)
        self.assertEqual(self.apply({"actions": {".gitignore": "keep"}})[0], 0)
        code, out, err = self.commit()
        self.assertEqual(code, 0, err)
        self.assertIn(kt.ONBOARD_VALUES,
                      fx.git(self.base, "show", "--name-only", "--format=", "HEAD").splitlines())
        self.assertEqual((self.base / ".gitignore").read_bytes(), ignore)
        self.assertEqual(fx.git(self.base, "show", "HEAD:.gitignore").encode() + b"\n", ignore)

    def test_a_negated_rule_is_no_warning(self):
        fx.git(self.base, "rm", "-q", "--cached", kt.ONBOARD_VALUES)
        fx.write_tree(self.base, {".gitignore": b"__pycache__/\n*.json\n!.kb-onboard.json\n"})
        fx.git(self.base, "commit", "-qam", "ignore json, but not the values")
        plan = self.plan({".claude/hooks/hook.py": HOOK2})
        self.assertTrue(plan["track_onboard"])
        self.assertNotIn("onboard_ignored", plan)
        self.assertFalse([w for w in plan["warnings"] if "is ignored by" in w])

    def test_commit_needs_apply(self):
        self.plan({".claude/hooks/hook.py": HOOK2})
        code, out, err = self.commit()
        self.assertEqual(code, 1)


# No test may leave a kb-upgrade-* folder in the temp directory (fixtures.py).
tearDownModule = fx.tear_down_module


if __name__ == "__main__":
    unittest.main()
