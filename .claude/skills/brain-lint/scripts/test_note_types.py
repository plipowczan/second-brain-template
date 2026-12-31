"""Tests for note_types.py: the declaration in schema.yml (show), the fallback sources,
the folder rules, and init, which builds a declaration from a base as it is."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import note_types as nt  # noqa: E402

SCRIPT = HERE / "note_types.py"
LINT = HERE / "lint_scan.py"
REPO = HERE.parents[3]
yaml = __import__("yaml")

TEMPLATE_FILES = {
    "basic_notes.md": "basic-note", "knowledge_note_info.md": "knowledge-note",
    "knowledge_note_how_to.md": "knowledge-note", "tool.md": "tool", "book.md": "book-note",
}
V1_SCHEMA = """# my own comment
types:
  basic-note:
    required: [title, date, type]
  knowledge-note:
    required: [title, date, type, tags, summary]
  tool:
    required: [title, date, type, tags, summary]
  book-note:
    required: [title, date, type, tags]
  answer-note:
    required: [title, date, type, summary]
  compiled-note:
    required: [title, date, type, tags, summary]
"""
DECL = """format: 2
types:
  knowledge-note:
    required: [title, date, type, tags, summary]
    templates:
      knowledge_note_info.md: KNOWLEDGE/INFO
      knowledge_note_how_to.md: KNOWLEDGE/HOWTO
  recipe-note:
    required: [title, date, type]
    folders: [RECIPES, Kitchen/Old]
  compiled-note:
    required: [title]
"""


def note(ntype, title="N", extra=""):
    return (f'---\ntitle: "{title}"\ndate: 2026-01-01\ntype: {ntype}\ntags: [a]\n'
            f'summary: "s"\n{extra}---\n# {title}\n' + "text " * 60 + "\n")


def make_base(root, files):
    root = Path(root)
    for path, text in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return str(root)


def templates():
    return {f"content/templates/{f}": f"---\ntitle: x\ntype: {t}\n---\n# {{{{title}}}}\n"
            for f, t in TEMPLATE_FILES.items()}


def run(script, args, cwd):
    r = subprocess.run([sys.executable, str(script), *args], cwd=cwd, capture_output=True)
    return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")


class ShowTest(unittest.TestCase):
    def load(self, files):
        with tempfile.TemporaryDirectory() as d:
            return nt.load(make_base(d, {**templates(), **files}))

    def test_declaration_with_templates_folders_and_required(self):
        info = self.load({"schema.yml": DECL})
        self.assertEqual(info["source"], nt.DECLARATION)
        self.assertEqual(info["problems"], [])
        k = info["types"]["knowledge-note"]
        self.assertEqual(k["required"], ["title", "date", "type", "tags", "summary"])
        self.assertEqual(k["templates"], [
            {"file": "knowledge_note_info.md", "folder": "KNOWLEDGE/INFO"},
            {"file": "knowledge_note_how_to.md", "folder": "KNOWLEDGE/HOWTO"}])
        self.assertEqual(k["accepted"], ["KNOWLEDGE/INFO", "KNOWLEDGE/HOWTO"])
        self.assertEqual((k["new_note_folder"], k["default_template"]),
                         ("KNOWLEDGE/INFO", "knowledge_note_info.md"))

    def test_new_note_folder_without_a_template_and_without_folders(self):
        info = self.load({"schema.yml": DECL})
        r = info["types"]["recipe-note"]
        self.assertEqual((r["accepted"], r["new_note_folder"], r["default_template"]),
                         (["RECIPES", "Kitchen/Old"], "RECIPES", None))
        c = info["types"]["compiled-note"]
        self.assertEqual((c["accepted"], c["new_note_folder"]), ([], "."))

    def test_template_without_folder_falls_back_to_folders(self):
        info = self.load({"schema.yml": "format: 2\ntypes:\n  tool:\n    templates:\n"
                                        "      tool.md:\n    folders: [APPS]\n"})
        t = info["types"]["tool"]
        self.assertEqual((t["accepted"], t["new_note_folder"]), (["APPS"], "APPS"))

    def test_problems(self):
        info = self.load({"schema.yml": (
            "format: 2\ntypes:\n  recipe-note:\n    templates:\n      recipe.md: RECIPES\n"
            "    folders: [../up, /abs, 'C:/x', ok]\n    folder: [typo]\n")})
        problems = "\n".join(info["problems"])
        self.assertIn("recipe.md does not exist", problems)
        self.assertIn("'../up'", problems)
        self.assertIn("'/abs'", problems)
        self.assertIn("'C:/x'", problems)
        self.assertIn("unknown key `folder`", problems)
        self.assertEqual(info["types"]["recipe-note"]["folders"], ["ok"])
        info = self.load({"schema.yml": "format: 2\ntypes: [a, b]\n"})
        self.assertTrue(info["problems"])

    def test_format_2_ignores_note_types(self):
        info = self.load({"schema.yml": DECL,
                          ".kb-onboard.json": json.dumps({"NOTE_TYPES": "quote-note"})})
        self.assertNotIn("quote-note", info["types"])

    def test_format_1_keys_plus_note_types(self):
        info = self.load({"schema.yml": V1_SCHEMA,
                          ".kb-onboard.json": json.dumps({"NOTE_TYPES": "recipe-note | tool"})})
        self.assertEqual(info["source"], nt.SCHEMA_V1)
        self.assertEqual(info["types"]["tool"]["required"],
                         ["title", "date", "type", "tags", "summary"])
        self.assertEqual(info["types"]["recipe-note"]["required"], [])
        self.assertTrue(all(not s["accepted"] for s in info["types"].values()))

    def test_no_schema_and_empty_schema_are_the_builtin_list(self):
        for files in ({}, {"schema.yml": "# nothing\n"}, {"schema.yml": "types:\n"}):
            info = self.load({**files, ".kb-onboard.json": '{"NOTE_TYPES": "recipe-note"}'})
            self.assertEqual(info["source"], nt.BUILTIN, files)
            self.assertEqual(set(info["types"]), set(nt.lint_scan.DEFAULT_TYPES) | {"recipe-note"})
            self.assertTrue(all(s["required"] == [] for s in info["types"].values()))

    def test_without_pyyaml_the_builtin_list(self):
        with mock.patch.dict(sys.modules, {"yaml": None}):
            info = self.load({"schema.yml": DECL})
        self.assertEqual(info["source"], nt.BUILTIN_NO_YAML)
        self.assertIn("PyYAML", info["problems"][0])
        self.assertNotIn("recipe-note", info["types"])

    def test_invalid_yaml_exits_naming_file_and_line(self):
        with tempfile.TemporaryDirectory() as d:
            make_base(d, {"schema.yml": "format: 2\ntypes:\n  tool:\n    required: [title\n"
                                        "  book-note: {}\n"})
            for script, args in ((SCRIPT, ["show"]), (LINT, [])):
                code, out, err = run(script, args, d)
                self.assertEqual(code, 2, (script, out, err))
                self.assertIn("schema.yml", err)
                self.assertRegex(err, r"line \d+")

    def test_show_prints_json(self):
        with tempfile.TemporaryDirectory() as d:
            make_base(d, {**templates(), "schema.yml": DECL})
            code, out, err = run(SCRIPT, ["show"], d)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["types"]["recipe-note"]["new_note_folder"], "RECIPES")


class MatchingTest(unittest.TestCase):
    def test_below_a_folder_case_insensitive(self):
        self.assertTrue(nt.inside("TOOLS/cli", ["TOOLS"]))
        self.assertTrue(nt.inside("tools", ["TOOLS"]))
        self.assertTrue(nt.inside("Knowledge/Info/deep", ["KNOWLEDGE/INFO"]))
        self.assertFalse(nt.inside("TOOLSET", ["TOOLS"]))
        self.assertFalse(nt.inside("KNOWLEDGE", ["KNOWLEDGE/INFO"]))

    def test_topic_folder_only_matches_itself(self):
        self.assertTrue(nt.inside(".", ["."]))
        self.assertFalse(nt.inside("KNOWLEDGE", ["."]))
        self.assertFalse(nt.inside(".", ["TOOLS"]))

    def test_note_place(self):
        self.assertEqual(nt.note_place("content/AI/TOOLS/x.md", "content"), ("AI", "TOOLS"))
        self.assertEqual(nt.note_place("content/AI/x.md", "content"), ("AI", "."))
        self.assertIsNone(nt.note_place("content/x.md", "content"))

    def test_norm_folder(self):
        self.assertEqual(nt.norm_folder("./TOOLS/"), "TOOLS")
        self.assertEqual(nt.norm_folder("A\\B"), "A/B")
        self.assertEqual(nt.norm_folder("."), ".")
        self.assertIsNone(nt.norm_folder(""))
        for bad in ("..", "a/../b", "/x", "C:/x", "a//b"):
            with self.assertRaises(ValueError, msg=bad):
                nt.norm_folder(bad)


class ClosestTest(unittest.TestCase):
    INFO = {"source": nt.DECLARATION, "problems": [], "types": {
        "recipe-note": nt.type_entry([], folders=["RECIPES"]),
        "quote-note": nt.type_entry([]),
        "answer-note": nt.type_entry([], folders=["."]),
        "tool": nt.type_entry([], [("tool.md", "TOOLS")])}}

    def near(self, ntype, path="content/A/x.md", info=None):
        return nt.closest(info or self.INFO, ntype, path, "content")

    def test_by_name(self):
        self.assertEqual(self.near("recipe-notes"), "recipe-note")
        self.assertEqual(self.near("quote"), "quote-note")
        self.assertEqual(self.near("Tools"), "tool")

    def test_shared_ending_is_not_a_match(self):
        self.assertIsNone(self.near("mystery-note"))
        self.assertIsNone(self.near("zzz"))

    def test_by_folder_when_no_name_is_close(self):
        self.assertEqual(self.near("zzz", "content/A/RECIPES/x.md"), "recipe-note")
        self.assertIsNone(self.near("zzz", "content/A/OTHER/x.md"))

    def test_never_without_a_declaration(self):
        info = dict(self.INFO, source=nt.SCHEMA_V1)
        self.assertIsNone(self.near("recipe-notes", info=info))


class RenderTest(unittest.TestCase):
    def test_round_trip_and_quoting(self):
        types = {
            "recipe-note": {"required": ["title", "date", "type"], "templates": [],
                            "folders": ["RECIPES", "Kuchnia/Żurek", "2024", "yes", "a: b"]},
            "odd #type": {"required": [], "templates": [("tool.md", "."), ("book.md", None)],
                          "folders": []},
        }
        text = nt.render(types)
        data = yaml.safe_load(text)
        self.assertEqual(data["format"], 2)
        self.assertEqual(data["types"]["recipe-note"]["folders"],
                         ["RECIPES", "Kuchnia/Żurek", "2024", "yes", "a: b"])
        self.assertEqual(data["types"]["odd #type"]["templates"], {"tool.md": ".", "book.md": None})
        self.assertEqual(data["types"]["odd #type"]["required"], [])
        self.assertTrue(text.startswith(nt.HEADER))

    def test_names_yaml_reads_as_numbers_or_dates_are_quoted(self):
        # YAML 1.1 reads these unquoted as 255, 2, 0.0015, 15, 1000 and a date.
        tricky = ["0xFF", "0b10", "1.5e-3", "017", "1_000", "2024-01-02"]
        plain = ["3D Prints", "12 Rules", "x1.5e-3"]
        types = {"0x1F": {"required": [], "templates": [("0b1.md", "0xFF")],
                          "folders": tricky + plain}}
        text = nt.render(types)
        data = yaml.safe_load(text)
        self.assertEqual(list(data["types"]), ["0x1F"])
        self.assertEqual(data["types"]["0x1F"]["templates"], {"0b1.md": "0xFF"})
        self.assertEqual(data["types"]["0x1F"]["folders"], tricky + plain)
        for name in plain:
            self.assertNotIn(f'"{name}"', text)


@unittest.skipIf((REPO / ".kb-template.json").exists(),
                 "a base's own schema.yml may differ from the template's")
class TemplateDeclarationTest(unittest.TestCase):
    """The template's own schema.yml: a declaration with no problems, the same header
    init writes, and the folders init pairs templates with."""

    def test_template_schema(self):
        info = nt.load(str(REPO))
        self.assertEqual((info["source"], info["problems"]), (nt.DECLARATION, []))
        shipped = {t["file"]: t["folder"] for s in info["types"].values() for t in s["templates"]}
        self.assertEqual(shipped, nt.DEFAULT_TEMPLATE_FOLDERS)
        text = (REPO / "schema.yml").read_text(encoding="utf-8")
        self.assertTrue(text.startswith(nt.HEADER))


class InitTest(unittest.TestCase):
    def build(self, files):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = make_base(self.tmp.name, files)
        return base, nt.build(base)

    def test_format_1_types_and_fields_carried_over(self):
        _, r = self.build({**templates(), "schema.yml": V1_SCHEMA,
                           ".kb-onboard.json": '{"NOTE_TYPES": "recipe-note"}',
                           "content/T/A.md": note("mystery")})
        self.assertEqual(list(r["types"])[:6], ["basic-note", "knowledge-note", "tool",
                                                "book-note", "answer-note", "compiled-note"])
        self.assertEqual(r["types"]["book-note"]["required"], ["title", "date", "type", "tags"])
        self.assertEqual(r["types"]["recipe-note"]["required"], [])
        self.assertNotIn("mystery", r["types"])

    def test_without_schema_note_types_and_used_builtin_types(self):
        _, r = self.build({".kb-onboard.json": '{"NOTE_TYPES": "recipe-note"}',
                           "content/T/A.md": note("quote"), "content/T/B.md": note("tool")})
        self.assertEqual(set(r["types"]), {"recipe-note", "quote", "tool"})
        self.assertTrue(all(s["required"] == [] for s in r["types"].values()))
        self.assertIn("Required fields: none", nt.preview(r))

    def test_templates_found_by_their_type(self):
        files = {**templates(), "schema.yml": "types:\n  tool: {}\n  knowledge-note: {}\n",
                 "content/templates/quote.md": "---\ntype: quote\n---\n"}
        _, r = self.build(files)
        self.assertEqual([f for f, _ in r["types"]["knowledge-note"]["templates"]],
                         ["knowledge_note_info.md", "knowledge_note_how_to.md"])
        self.assertEqual([f for f, _ in r["types"]["tool"]["templates"]], ["tool.md"])
        left = dict(r["left_out"])
        self.assertEqual(left["quote.md"], "quote")
        self.assertEqual(left["book.md"], "book-note")

    def test_folder_rule(self):
        files = {**templates(), "schema.yml": V1_SCHEMA}
        for i in range(3):
            files[f"content/AI/TOOLS/T{i}.md"] = note("tool")
            files[f"content/DEV/KNOWLEDGE/INFO/K{i}.md"] = note("knowledge-note")
        files["content/DEV/KNOWLEDGE/INFO/T9.md"] = note("tool")          # an outlier
        files["content/AI/Mixed/M1.md"] = note("book-note")
        files["content/AI/Mixed/M2.md"] = note("book-note")
        files["content/AI/Mixed/M3.md"] = note("basic-note")
        files["content/AI/Mixed/M4.md"] = note("basic-note")
        files["content/AI/Mixed/M5.md"] = note("basic-note")               # basic-note leads
        files["content/AI/R1.md"] = note("answer-note")
        files["content/AI/R2.md"] = note("answer-note")
        files["content/AI/R3.md"] = note("compiled-note")
        files["content/AI/R4.md"] = note("compiled-note")
        files["content/AI/R5.md"] = note("compiled-note")                 # root is exempt
        _, r = self.build(files)
        t = r["types"]
        self.assertEqual(t["tool"]["templates"], [("tool.md", "TOOLS")])
        self.assertEqual(t["tool"]["folders"], [])
        self.assertEqual(t["knowledge-note"]["templates"],
                         [("knowledge_note_info.md", "KNOWLEDGE/INFO"),
                          ("knowledge_note_how_to.md", "KNOWLEDGE/INFO")])
        self.assertEqual(t["book-note"]["templates"], [("book.md", None)])
        self.assertEqual(t["basic-note"]["templates"], [("basic_notes.md", "Mixed")])
        self.assertEqual(t["answer-note"]["folders"], ["."])
        self.assertEqual(t["compiled-note"]["folders"], ["."])
        warn = nt.would_warn(r)
        self.assertEqual(len(warn), 1, warn)   # the tool outlier; book-note has no folder
        self.assertTrue(any("T9.md (type=tool, folder=KNOWLEDGE/INFO" in w for w in warn))

    def test_nested_folder_covered_by_its_parent(self):
        files = {"schema.yml": "types:\n  tool: {}\n"}
        for i in range(2):
            files[f"content/AI/TOOLS/T{i}.md"] = note("tool")
            files[f"content/AI/TOOLS/cli/C{i}.md"] = note("tool")
        _, r = self.build(files)
        self.assertEqual(r["types"]["tool"]["folders"], ["TOOLS"])

    def test_all_notes_in_topic_folders_gives_no_warning(self):
        files = {**templates(), "schema.yml": V1_SCHEMA}
        for i, t in enumerate(["knowledge-note", "knowledge-note", "tool", "basic-note"]):
            files[f"content/T{i % 2}/N{i}.md"] = note(t)
        _, r = self.build(files)
        self.assertEqual(nt.would_warn(r), [])
        self.assertIn("would then find every note inside", nt.preview(r))

    def test_a_note_that_is_not_utf_8_does_not_stop_it(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "content" / "A" / "BOOKS"
            folder.mkdir(parents=True)
            for name in ("One", "Two"):
                (folder / f"{name}.md").write_text(
                    f"---\ntitle: {name}\ntype: book-note\n---\n", encoding="utf-8")
            (folder / "Old.md").write_bytes("---\ntype: tool\n---\nZażółć\n".encode("cp1250"))
            types = nt.build(d)["types"]
        self.assertEqual(list(types), ["book-note"])
        self.assertEqual(types["book-note"]["folders"], ["BOOKS"])

    def test_preview_groups_warnings(self):
        files = {"schema.yml": "types:\n  tool: {}\n  knowledge-note: {}\n"}
        for i in range(4):
            files[f"content/A/K/K{i}.md"] = note("knowledge-note")
            files[f"content/A/TOOLS/T{i}.md"] = note("tool")
        files["content/A/K/T9.md"] = note("tool")
        files["content/B/K/T8.md"] = note("tool")
        _, r = self.build(files)
        self.assertIn("tool in K/ (2, topics: A, B; accepted: TOOLS)", nt.preview(r))

    def test_folder_spelling_tie_same_in_any_disk_order(self):
        files = {"schema.yml": "types:\n  recipe-note: {}\n"}
        for i in range(2):
            files[f"content/A/Soups/S{i}.md"] = note("recipe-note")
            files[f"content/B/SOUPS/S{i}.md"] = note("recipe-note")
        base, first = self.build(files)
        walk = nt.lint_scan.iter_notes
        with mock.patch.object(nt.lint_scan, "iter_notes",
                               lambda root: list(walk(root))[::-1]):
            second = nt.build(base)
        self.assertEqual(first["types"]["recipe-note"]["folders"], ["Soups"])
        self.assertEqual(second["types"]["recipe-note"]["folders"], ["Soups"])

    def test_group_sorts_topics_and_paths_whatever_the_disk_order(self):
        """os.walk order differs between file systems; the preview must not."""
        details = [f"content/{t}/K/{n}.md (type=tool, folder=K, accepted=TOOLS)"
                   for t, n in (("b", "T7"), ("B", "T8"), ("A", "T9"), ("A", "T1"))]
        for given in (details, details[::-1]):
            [g] = nt.group(given)
            self.assertEqual(g["topics"], ["A", "B", "b"])
            self.assertEqual(g["paths"], ["content/A/K/T1.md", "content/A/K/T9.md",
                                          "content/b/K/T7.md", "content/B/K/T8.md"])


class InitCommandTest(unittest.TestCase):
    """init on disk, and the hook check: what the pre-commit hook blocks on (and the
    unknown types) is the same before and after the declaration is written."""

    def lint(self, d):
        code, out, err = run(LINT, [], d)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def hook_view(self, scan):
        """The blocking classes as they are, and the notes with an unknown type (a
        declaration adds the closest type to their detail)."""
        view = {k: sorted(scan["issues"][k])
                for k in ("missing_frontmatter", "missing_type", "schema_violation")}
        view["bad_type"] = sorted(s.split(" (type=")[0] for s in scan["issues"]["bad_type"])
        return view

    def bases(self):
        common = {"content/T/NoFm.md": "# no frontmatter\n",
                  "content/T/Bare.md": '---\ntitle: "Bare"\ntype: tool\n---\n# Bare\n',
                  "content/T/NoType.md": '---\ntitle: "NoType"\n---\n# x\n',
                  "content/T/Odd.md": note("mystery-note"),
                  "content/T/Mine.md": '---\ntitle: "Mine"\ntype: recipe-note\n---\n# x\n',
                  "content/T/TOOLS/A.md": note("tool"), "content/T/TOOLS/B.md": note("tool"),
                  ".kb-onboard.json": '{"NOTE_TYPES": "recipe-note | basic-note"}'}
        yield "format 1", {**templates(), **common, "schema.yml": V1_SCHEMA}
        yield "format 1, type in both", {**common, "schema.yml":
                                         "types:\n  recipe-note:\n    required: [title, summary]\n"}
        yield "format 1, empty types", {**common, "schema.yml": "types:\n"}
        yield "format 1, null type", {**common, "schema.yml": "types:\n  tool:\n  answer-note: {}\n"}
        yield "no schema", dict(common)

    def test_hook_view_unchanged_by_init(self):
        for name, files in self.bases():
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                make_base(d, files)
                before = self.hook_view(self.lint(d))
                code, out, err = run(SCRIPT, ["init", "--write"], d)
                self.assertEqual(code, 0, err)
                after = self.lint(d)
                self.assertEqual(after["types"]["source"], nt.DECLARATION)
                self.assertEqual(self.hook_view(after), before)
                self.assertEqual(nt.load(d)["problems"], [])

    def test_preview_writes_nothing_and_write_refuses_a_declaration(self):
        with tempfile.TemporaryDirectory() as d:
            make_base(d, {"schema.yml": V1_SCHEMA, "content/T/A.md": note("tool")})
            code, out, err = run(SCRIPT, ["init"], d)
            self.assertEqual(code, 0, err)
            self.assertIn("format: 2", out)
            self.assertIn("Comments in the current schema.yml are not carried over", out)
            self.assertEqual(Path(d, "schema.yml").read_text(encoding="utf-8"), V1_SCHEMA)
            code, out, err = run(SCRIPT, ["init", "--write"], d)
            self.assertEqual(code, 0, err)
            backups = list(Path(d, ".kb-upgrade-backup").glob("schema-*.yml"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), V1_SCHEMA)
            self.assertNotIn(b"\r\n", Path(d, "schema.yml").read_bytes())
            code, out, err = run(SCRIPT, ["init", "--write"], d)
            self.assertEqual(code, 1)
            self.assertIn("already holds a declaration", err)

    def test_refuses_when_no_type_can_be_declared(self):
        """No format-1 types, no NOTE_TYPES and no note of a built-in type: a declaration
        would list no type, which every new note then fails, so init writes nothing."""
        cases = {"no schema, no notes": {},
                 "no schema, an unknown type only": {"content/T/A.md": note("mystery")},
                 "format 1 without types": {"schema.yml": "types:\n"}}
        for name, files in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                make_base(d, files)
                before = Path(d, "schema.yml").read_bytes() if "schema.yml" in files else None
                for args in (["init"], ["init", "--write"]):
                    code, out, err = run(SCRIPT, args, d)
                    self.assertEqual(code, 1, out)
                    self.assertIn("no type to declare", err)
                after = Path(d, "schema.yml")
                self.assertEqual(after.read_bytes() if after.exists() else None, before)
                self.assertFalse(Path(d, ".kb-upgrade-backup").exists())

    def test_git_base_gets_no_backup(self):
        with tempfile.TemporaryDirectory() as d:
            make_base(d, {"schema.yml": V1_SCHEMA, "content/T/A.md": note("tool")})
            os.mkdir(os.path.join(d, ".git"))
            code, _, err = run(SCRIPT, ["init", "--write"], d)
            self.assertEqual(code, 0, err)
            self.assertFalse(Path(d, ".kb-upgrade-backup").exists())


if __name__ == "__main__":
    unittest.main()
