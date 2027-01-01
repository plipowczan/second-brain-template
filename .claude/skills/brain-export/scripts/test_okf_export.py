#!/usr/bin/env python3
"""Tests for okf_export.py — run from repo root:
python .claude/skills/brain-export/scripts/test_okf_export.py

Every note below is made up for the test."""

import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import okf_export as okf  # noqa: E402

SCRIPT = HERE / "okf_export.py"
BUILD_INDEXES = HERE.parents[1] / "brain-reindex" / "scripts" / "build_indexes.py"
WIKILINK = re.compile(r"\[\[[^\]\n]+\]\]")


def note(body="Text.\n", **header):
    """A note with a header; a value is written as given, so quoting is the test's."""
    header = {"title": '"T"', "type": "basic-note", **header}
    lines = "".join(f"{k}: {v}\n" for k, v in header.items() if v is not None)
    return f"---\n{lines}---\n\n{body}"


class Base(unittest.TestCase):
    """A throwaway base in <tmp>/garden, so its neighbours can be watched too."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.area = Path(self.tmp.name).resolve()
        self.root = self.area / "garden"
        (self.root / "content").mkdir(parents=True)

    def put(self, path, text):
        p = self.root / "content" / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        return p

    def base_bytes(self):
        return {p.relative_to(self.root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob("*") if p.is_file()}

    def neighbours(self):
        return sorted(p.name for p in self.area.iterdir() if p.name != "garden")

    def run_main(self, *args):
        """(exit code, report or None, stderr); the base must be untouched."""
        before = self.base_bytes()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = okf.main(["--root", str(self.root), *args])
            except SystemExit as e:
                code = e.code
        self.assertEqual(self.base_bytes(), before, "the base changed")
        return code, json.loads(out.getvalue()) if out.getvalue() else None, err.getvalue()

    def preview(self, *args):
        code, report, err = self.run_main("--preview", *args)
        self.assertEqual(code, 0, err or report)
        self.assertEqual(self.neighbours(), [], "the preview wrote something")
        return report

    def export(self, *args):
        """(folder, report) of an export that must succeed."""
        code, report, err = self.run_main("--out", str(self.area / "copy"), *args)
        self.assertEqual(code, 0, err or report)
        self.assertEqual(self.neighbours(), ["copy"])
        return self.area / "copy", report

    def body(self, folder, path):
        return (folder / path).read_bytes().decode("utf-8").split("---\n", 2)[2].strip("\n")

    def header(self, folder, path):
        return yaml.safe_load((folder / path).read_text(encoding="utf-8").split("---\n", 2)[1])

    def converted(self, line, *args, at="HERBS/Start.md"):
        """What one line of a note becomes in the copy."""
        self.put(at, note(line + "\n"))
        folder, report = self.export(*args)
        self.links = report["links"]
        return self.body(folder, at)


class WhatIsInTheCopy(Base):
    def reasons(self, report):
        return {x["path"]: x["reason"] for x in report["left_out"]}

    def test_infrastructure_is_neither_exported_nor_listed(self):
        self.put("HERBS/Mint.md", note())
        for path in ("_raw/inbox/a.md", "_indexes/graph.md", "_outputs/log.md", "_graveyard/Old.md",
                     "templates/tool.md", "_privacy.md", "_privacy.local.md", ".obsidian/x.md",
                     "WRITING_STYLE.md", "HERBS/plant.template.md"):
            self.put(path, note("secret-word\n"))
        folder, report = self.export()
        self.assertEqual(sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md")),
                         ["HERBS/Mint.md", "HERBS/index.md", "index.md"])
        self.assertEqual(report["left_out"], [])
        self.assertEqual(report["notes"], {"in_scope": 1, "exported": 1, "without_type": 0,
                                           "left_out": {}})

    def test_folder_rules_do_not_depend_on_case_or_depth(self):
        self.put("HERBS/Mint.md", note())
        self.put("HERBS/Private/A.md", note())
        self.put("PRIVATE/deep/B.md", note())
        self.put("HERBS/_drafts/C.md", note())
        self.put("HERBS/.hidden/D.md", note())
        self.put("HERBS/.E.md", note())
        self.put("Templates/F.md", note())
        self.put("HERBS/Private notes/G.md", note())
        report = self.preview()
        self.assertEqual(self.reasons(report), {
            "HERBS/Private/A.md": "private folder", "PRIVATE/deep/B.md": "private folder",
            "HERBS/_drafts/C.md": "infrastructure", "HERBS/.hidden/D.md": "infrastructure",
            "HERBS/.E.md": "infrastructure", "Templates/F.md": "template"})
        self.assertEqual(report["notes"]["left_out"],
                         {"infrastructure": 3, "private folder": 2, "template": 1})
        self.assertEqual(report["notes"]["in_scope"], 8)
        self.assertEqual(report["notes"]["exported"], 2)

    def test_reserved_names_in_any_case(self):
        self.put("HERBS/Mint.md", note("[[index]] and [[Log]]\n"))
        for name in ("HERBS/index.md", "HERBS/deep/Index.md", "LOG.md", "HERBS/log.md"):
            self.put(name, note())
        folder, report = self.export()
        self.assertEqual(set(self.reasons(report).values()), {"reserved name"})
        self.assertEqual(len(report["left_out"]), 4)
        self.assertEqual(self.body(folder, "HERBS/Mint.md"), "index and Log")

    def test_marks_of_the_owner(self):
        held = {"draft: true": "marked draft", 'Draft: "TRUE"': "marked draft",
                "draft: yes": "marked draft", "draft: 'in progress'": "marked draft",
                "private: true": "marked private", "PRIVATE: 'True'": "marked private",
                "private: 1": "marked private", "private: [x]": "marked private",
                "publish: false": "marked publish: false", "publish: 'False'": "marked publish: false",
                "Publish: no": "marked publish: false", "publish: 0": "marked publish: false"}
        free = ["draft: false", "draft: 'No'", "draft:", 'private: ""', "private: off",
                "publish: true", "publish:", "publish: 2026-05-01", "status: draft", "drafts: true"]
        for i, line in enumerate(held):
            self.put(f"HELD/{i}.md", f"---\ntype: x\n{line}\n---\n")
        for i, line in enumerate(free):
            self.put(f"FREE/{i}.md", f"---\ntype: x\n{line}\n---\n")
        report = self.preview()
        self.assertEqual(self.reasons(report),
                         {f"HELD/{i}.md": why for i, why in enumerate(held.values())})
        self.assertEqual(report["folders"], {"FREE": len(free)})

    def test_note_without_a_type_or_header_is_exported_and_counted(self):
        self.put("HERBS/Mint.md", note(type=None))
        self.put("HERBS/Sage.md", "# Sage\n")
        folder, report = self.export()
        self.assertEqual(report["notes"]["without_type"], 2)
        self.assertEqual((folder / "HERBS/Sage.md").read_text(encoding="utf-8"), "# Sage\n")

    def test_a_folder_that_cannot_be_opened_stops_the_run(self):
        self.put("HERBS/Mint.md", note())

        def walk(top, onerror=None):
            onerror(PermissionError(13, "Permission denied", "HERBS"))
            return []
        with mock.patch.object(okf.os, "walk", walk):
            code, report, err = self.run_main("--preview")
        self.assertEqual((code, report), (1, None))
        self.assertIn("Permission denied", err)

    def test_folders(self):
        self.put("HERBS/Mint.md", note("[[Oak]] [[Basil]]\n"))
        self.put("HERBS/WILD/Basil.md", note())
        self.put("TREES/Oak.md", note())
        self.put("Loose.md", note())
        for name in ("HERBS", "HERBS/", "content/HERBS", ".\\HERBS", "herbs"):
            with self.subTest(name):
                report = self.preview(name)
                self.assertEqual(report["folders"], {"HERBS": 2})
                self.assertEqual(report["notes"]["in_scope"], 2)
        self.assertEqual(self.preview()["folders"], {"(root)": 1, "HERBS": 2, "TREES": 1})
        self.assertEqual(self.preview("TREES", "HERBS/WILD")["folders"], {"HERBS": 1, "TREES": 1})
        folder, report = self.export("HERBS")
        self.assertEqual(self.body(folder, "HERBS/Mint.md"), "Oak [Basil](WILD/Basil.md)")
        self.assertEqual(report["links"]["not_in_copy"], 1)
        self.assertFalse((folder / "TREES").exists())

    def test_a_symbolic_link_stays_home(self):
        self.put("HERBS/Mint.md", note())
        secret = self.put("HERBS/private/Secret.md", note("secret-word\n"))
        elsewhere = tempfile.TemporaryDirectory()
        self.addCleanup(elsewhere.cleanup)
        outside = Path(elsewhere.name) / "Outside.md"
        outside.write_text(note("outside-word\n"), encoding="utf-8")
        try:
            (self.root / "content/HERBS/Shared.md").symlink_to(secret)
            (self.root / "content/HERBS/Far.md").symlink_to(outside)
        except OSError as e:     # Windows without the right to make links
            self.skipTest(f"no symbolic links here: {e}")
        folder, report = self.export("HERBS")
        self.assertEqual(self.reasons(report), {"HERBS/private/Secret.md": "private folder",
                                                "HERBS/Shared.md": "symbolic link",
                                                "HERBS/Far.md": "symbolic link"})
        copied = "".join(p.read_text(encoding="utf-8") for p in folder.rglob("*.md"))
        self.assertNotIn("secret-word", copied)
        self.assertNotIn("outside-word", copied)

    def test_a_note_below_a_junction_stays_home(self):
        if sys.platform != "win32":     # elsewhere os.walk does not go into a linked folder
            self.skipTest("junctions are Windows only")
        self.put("HERBS/Mint.md", note())
        elsewhere = tempfile.TemporaryDirectory()
        self.addCleanup(elsewhere.cleanup)
        (Path(elsewhere.name) / "Secret.md").write_text(note("secret-word\n"), encoding="utf-8")
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.root / "content/HERBS/linked"),
                               elsewhere.name], capture_output=True)
        if made.returncode:
            self.skipTest(f"no junction here: {made.stderr or made.stdout!r}")
        folder, report = self.export("HERBS")
        self.assertEqual(self.reasons(report), {"HERBS/linked/Secret.md": "symbolic link"})
        copied = "".join(p.read_text(encoding="utf-8") for p in folder.rglob("*.md"))
        self.assertNotIn("secret-word", copied)

    def test_a_folder_named_content_inside_content(self):
        self.put("content/HERBS/Mint.md", note())
        self.assertEqual(self.preview("content/HERBS")["folders"], {"content": 1})
        self.put("HERBS/Sage.md", note())
        self.assertEqual(self.preview("content/HERBS")["folders"], {"content": 1})
        self.assertEqual(self.preview("HERBS")["folders"], {"HERBS": 1})

    def test_a_folder_content_without_notes_inside_content_stops_the_run(self):
        self.put("HERBS/Mint.md", note())
        self.put("content/HERBS/photo.png", b"")
        code, report, err = self.run_main("--preview", "content/HERBS")
        self.assertEqual((code, report), (1, None))
        self.assertIn("content/HERBS", err)

    def test_a_name_that_is_no_folder_stops_the_run(self):
        self.put("HERBS/Mint.md", note())
        (self.root / "content/EMPTY").mkdir()
        for name in ("#tag", "[[Mint]]", "HERBS/Mint.md", "EMPTY", "NOPE", "..", "../garden", "_raw", "HER"):
            with self.subTest(name):
                code, report, err = self.run_main("--preview", "HERBS", name)
                self.assertEqual((code, report), (1, None))
                self.assertIn(name, err)
                self.assertIn("folder", err)

    def test_nothing_to_export(self):
        self.put("HERBS/Mint.md", note(draft="true"))
        code, report, err = self.run_main()
        self.assertEqual((code, report, self.neighbours()), (1, None, []))
        self.assertIn("marked draft", err)


class Headers(Base):
    def test_unreadable_headers_stay_home(self):
        ok = "---\ntype: x\n---\nBody\n"
        cases = {
            "bom": b"\xef\xbb\xbf" + ok.encode(),
            "blank line first": "\n" + ok,
            "space before": " " + ok,
            "space after": ok.replace("---\n", "--- \n", 1),
            "never closed": "---\ntype: x\n\nBody\n",
            "closed with a space": "---\ntype: x\n--- \nBody\n",
            "not a mapping": "---\njust text\n---\nBody\n",
            "a list": "---\n- a\n---\nBody\n",
            "bad yaml": "---\ntitle: Talk: part two\n---\nBody\n",
            "key twice": "---\nprivate: true\nprivate: false\n---\nBody\n",
            "key twice below": "---\na: {b: 1, b: 2}\n---\nBody\n",
            "template variable": "---\ndate: {{date}}\n---\nBody\n",
            "empty, then a line": "---\n---\n\n---\nBody\n",
            "impossible date": "---\ndate: 2026-02-31\n---\nBody\n",
            "a value that does not fit its tag": "---\nn: !!bool x\n---\nBody\n",
            "no date where the tag says one": "---\nn: !!timestamp x\n---\nBody\n",
            "nothing where the tag says a number": "---\nn: !!int ''\n---\nBody\n",
        }
        for name, text in cases.items():
            self.put(f"HERBS/{name}.md", text)
        self.put("HERBS/utf16.md", ok.encode("utf-16"))
        self.put("HERBS/Mint.md", note())
        folder, report = self.export()
        self.assertEqual(report["notes"]["left_out"], {"header": len(cases), "unreadable": 1})
        self.assertTrue(all(x["detail"] for x in report["left_out"]), report["left_out"])
        self.assertEqual(report["notes"]["exported"], 1)

    def test_a_first_line_that_only_starts_with_dashes_keeps_the_mark(self):
        """OKF reads no header after a first line such as `----`, but lint reads the lines
        below it as one: a `publish: false` there must keep the note at home. Lint reads a
        file with only CR line ends as lines too, where the export sees one long line."""
        rest = "type: x\npublish: false\n---\n\nBody\n"
        firsts = {"comment": "--- # c", "four dashes": "----", "a letter": "---x",
                  "an anchor": "--- &x"}
        for name, first in firsts.items():
            self.put(f"HERBS/{name}.md", f"{first}\n{rest}")
            self.put(f"HERBS/{name}, CRLF.md", f"{first}\n{rest}".replace("\n", "\r\n"))
        self.put("HERBS/CR only.md", f"---\n{rest}".replace("\n", "\r"))
        self.put("HERBS/a space.md", f"--- \n{rest}")
        self.put("HERBS/Sage.md", "# Sage\n\n----\n--- # c\n")
        self.put("HERBS/Mint.md", note())
        folder, report = self.export()
        held = {name: "line 1: the opening line is not exactly ---"
                for name in [*firsts, *(f"{x}, CRLF" for x in firsts), "CR only"]}
        held["a space"] = "the first line of the file is not exactly ---"
        self.assertEqual({x["path"]: (x["reason"], x["detail"]) for x in report["left_out"]},
                         {f"HERBS/{name}.md": ("header", why) for name, why in held.items()})
        self.assertEqual(sorted(p.name for p in (folder / "HERBS").iterdir()),
                         ["Mint.md", "Sage.md", "index.md"])

    def test_dashes_that_open_the_text_further_down_keep_the_mark_too(self):
        """A byte-order mark, white space or a blank line in front changes nothing: the lines
        below were meant as a header."""
        rest = "type: x\npublish: false\n---\n\nBody\n"
        cases = {"mark": ("\ufeff--- # c\n", 1), "a space": (" --- # c\n", 1),
                 "a blank line": ("\n--- # c\n", 2), "all of them": ("\ufeff \n\t\n ----\n", 3),
                 "CRLF": ("\r\n--- &x\r\n", 2)}
        for name, (first, _) in cases.items():
            self.put(f"HERBS/{name}.md", first + rest)
        self.put("HERBS/Sage.md", "\nSage\n\n--- # c\n")
        folder, report = self.export()
        self.assertEqual({x["path"]: (x["reason"], x["detail"]) for x in report["left_out"]},
                         {f"HERBS/{name}.md":
                          ("header", f"line {line}: the opening line is not exactly ---")
                          for name, (_, line) in cases.items()})
        self.assertEqual(sorted(p.name for p in (folder / "HERBS").iterdir()),
                         ["Sage.md", "index.md"])

    def test_an_indented_dash_line_in_a_value_does_not_end_the_header(self):
        self.put("HERBS/Rule.md", "---\ntype: x\nsummary: |\n  Before\n  ---\n  After\n---\n"
                                  "See [[Mint]]\n")
        self.put("HERBS/Mint.md", note())
        folder, report = self.export()
        self.assertEqual(report["notes"]["left_out"], {})
        self.assertEqual((folder / "HERBS/Rule.md").read_text(encoding="utf-8"),
                         "---\ntype: x\ndescription: |\n  Before\n  ---\n  After\n---\n"
                         "See [Mint](Mint.md)\n")

    def test_an_indented_dash_line_elsewhere_makes_the_header_unreadable(self):
        self.put("HERBS/Quoted.md", '---\ntype: x\ntitle: "Before\n  ---\n  after"\n---\nB\n')
        for name, text in {
                "mark": "---\npublish: false\n ---\n# Heading\n\n---\nBody\n",
                "list": "---\ntype: x\ntags:\n  - a\n  ---\n---\nBody\n",
        }.items():
            self.put(f"HERBS/{name}.md", text)
        folder, report = self.export()
        self.assertEqual(sorted((x["path"], x["reason"]) for x in report["left_out"]),
                         [("HERBS/list.md", "header"), ("HERBS/mark.md", "header")])
        self.assertTrue((folder / "HERBS/Quoted.md").is_file())

    def test_windows_line_endings_stay(self):
        text = note("Line [[Sage]]\nNext\n", summary='"S"', source='"_raw/processed/a.md"')
        self.put("HERBS/Mint.md", text.replace("\n", "\r\n"))
        self.put("HERBS/Sage.md", note())
        folder, report = self.export()
        data = (folder / "HERBS/Mint.md").read_bytes()
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertIn(b"Line [Sage](Sage.md)\r\nNext\r\n", data)
        self.assertIn(b'description: "S"\r\n', data)
        self.assertEqual(report["notes"]["left_out"], {})

    def test_other_lines_keep_their_bytes(self):
        text = ("---\n"
                "# a comment\n"
                "type:   basic-note\n"
                "title: 'It''s mint'\n"
                "mastery: practiced  # since May\n"
                "summary: >-\n  Two\n  lines.\n"
                "tags: [ a,b ]\n"
                "\n"
                "related: \"[[Sage]]\"\n"
                "---\nBody\n")
        self.put("HERBS/Mint.md", text)
        folder, report = self.export()
        self.assertEqual((folder / "HERBS/Mint.md").read_text(encoding="utf-8"),
                         text.replace("summary:", "description:"))
        self.assertEqual(report["links"]["in_headers"], 1)

    def test_summary_stays_next_to_a_description(self):
        self.put("HERBS/Mint.md", note(summary='"S"', description='"D"'))
        folder, _ = self.export()
        h = self.header(folder, "HERBS/Mint.md")
        self.assertEqual((h["summary"], h["description"]), ("S", "D"))
        self.assertIn("- D\n", (folder / "HERBS/index.md").read_text(encoding="utf-8"))

    def test_an_empty_header_is_not_written(self):
        self.put("HERBS/Mint.md", "---\n---\nBody\n")
        self.put("HERBS/Sage.md", "---\n# only a comment\n---\nBody\n---\n")
        self.put("HERBS/Dill.md", "---\nsource:\n---\nBody\n")
        folder, _ = self.export()
        self.assertEqual((folder / "HERBS/Mint.md").read_text(encoding="utf-8"), "\nBody\n")
        self.assertEqual((folder / "HERBS/Sage.md").read_text(encoding="utf-8"), "\nBody\n---\n")
        self.assertEqual((folder / "HERBS/Dill.md").read_text(encoding="utf-8"), "\nBody\n")

    def test_header_in_braces_or_with_anchors(self):
        self.put("HERBS/Mint.md", "---\n{type: x, summary: S, source: https://example.org/a}\n---\nB\n")
        self.put("HERBS/Sage.md", "---\ntype: x\na: &s https://example.org/b\nsource: *s\ndate: 2026-05-01\n---\nB\n")
        folder, _ = self.export()
        self.assertEqual(self.header(folder, "HERBS/Mint.md"), {
            "type": "x", "description": "S", "sources": [{"resource": "https://example.org/a"}]})
        h = self.header(folder, "HERBS/Sage.md")
        self.assertEqual(h["sources"], [{"resource": "https://example.org/b"}])
        self.assertEqual(str(h["date"]), "2026-05-01")

    def test_a_value_that_holds_itself_keeps_only_its_note_home(self):
        self.put("HERBS/Mint.md", note())
        self.put("HERBS/Shared.md", "---\ntype: x\ntags: &t [a]\nkeywords: *t\n---\nB\n")
        self.put("HERBS/List.md", "---\ntype: x\nsource: &s [*s]\n---\nB\n")
        self.put("HERBS/Map.md", "---\ntype: x\nmeta: &m {a: *m}\n---\nB\n")
        folder, report = self.export()
        self.assertEqual(sorted((x["path"], x["reason"]) for x in report["left_out"]),
                         [("HERBS/List.md", "header"), ("HERBS/Map.md", "header")])
        self.assertTrue(all("holds itself" in x["detail"] for x in report["left_out"]))
        self.assertEqual(self.header(folder, "HERBS/Shared.md")["keywords"], ["a"])
        self.assertTrue((folder / "HERBS/Mint.md").is_file())

    def test_aliases_that_repeat_too_much_keep_only_their_note_home(self):
        """Each line repeats the one above it twice: 40 lines stand for a million million
        values. test_alias_limit.py of brain-lint has the other forms and the limit."""
        for name, item in {"list": "[{0}, {0}]", "merge": "{{<<: [{0}, {0}]}}"}.items():
            lines = ["v0: &v0 {k: x}"] + [f"v{i}: &v{i} " + item.format(f"*v{i - 1}")
                                          for i in range(1, 40)]
            self.put(f"HERBS/{name}.md", "---\ntype: x\n" + "\n".join(lines) + "\n---\nB\n")
        self.put("HERBS/Mint.md", note())
        self.put("HERBS/Long.md", "---\ntype: x\ntags: [" + "a, " * 20_000 + "a]\n---\nB\n")
        folder, report = self.export()
        self.assertEqual({x["path"]: (x["reason"], x["detail"].split(": ")[1])
                          for x in report["left_out"]},
                         dict.fromkeys(["HERBS/list.md", "HERBS/merge.md"],
                                       ("header", "aliases that repeat more than 10000 values")))
        self.assertEqual(report["notes"]["exported"], 2)

    def test_a_header_nested_too_deep_keeps_only_its_note_home(self):
        # PyYAML composes a header a few hundred levels deep; the walks over it, and the writer
        # of a header in braces or with aliases, used to end the run. Where depends on the stack,
        # so the depths are spread out, and the last one is too deep even for PyYAML.
        limit = okf.MAX_NESTING

        def nested(n, inner="x"):   # a value n lists deep
            return "[" * n + inner + "]" * n

        def braces(n):
            return f"---\n{{type: x, a: {nested(n)}}}\n---\nB\n"

        def alias(n):
            return f"---\ntype: x\nk: &k y\nz: *k\na: {nested(n)}\n---\nB\n"

        self.put("HERBS/Mint.md", note())
        self.put("HERBS/Braces at the limit.md", braces(limit - 1))
        self.put("HERBS/Alias at the limit.md", alias(limit - 1))
        deep = {"HERBS/Deep through an alias.md":     # 1 + 50 + 50: counted as the copy writes it
                f"---\ntype: x\na: &a {nested(limit // 2)}\nb: {nested(limit // 2, '*a')}\n---\nB\n"}
        for n in (limit, 250, 360, 450, 2000):
            deep[f"HERBS/Dash {n}.md"] = f"---\ntype: tool\na: {nested(n)}\nb: c\n ---\n---\nB\n"
            deep[f"HERBS/Block {n}.md"] = f"---\ntype: x\na: {nested(n)}\nb: c\n---\nB\n"
            deep[f"HERBS/Braces {n}.md"] = braces(n)
            deep[f"HERBS/Alias {n}.md"] = alias(n)
        for path, text in deep.items():
            self.put(path, text)
        folder, report = self.export()
        self.assertEqual({x["path"]: x["reason"] for x in report["left_out"]},
                         dict.fromkeys(deep, "header"))
        self.assertTrue(all(x["detail"] for x in report["left_out"]), report["left_out"])
        self.assertEqual(report["notes"]["exported"], 3)
        self.assertEqual(self.header(folder, "HERBS/Braces at the limit.md")["a"],
                         yaml.safe_load(nested(limit - 1)))
        self.assertTrue((folder / "HERBS/Alias at the limit.md").is_file())

    def test_the_walks_over_a_header_need_no_stack(self):
        """Nodes nested deeper than any stack allows: each walk answers as for a shallow header."""
        def mark(line):
            return yaml.Mark("", 0, line, 0, None, None)

        def scalar(value, line=0, end=None, style=None):
            return yaml.ScalarNode("tag:yaml.org,2002:str", value, mark(line), mark(end or line), style)

        def chain(n, inner):
            for _ in range(n):
                inner = yaml.SequenceNode("tag:yaml.org,2002:seq", [inner])
            return inner

        twice = yaml.MappingNode("tag:yaml.org,2002:map", [(scalar("a", 1), scalar("1", 1)),
                                                           (scalar("a", 2), scalar("2", 2))])
        self.assertIs(okf.repeated_key(chain(5000, twice)), twice.value[1][0])
        self.assertIsNone(okf.repeated_key(chain(5000, scalar("a"))))
        loop = yaml.SequenceNode("tag:yaml.org,2002:seq", [])
        loop.value.append(chain(5000, loop))
        self.assertIs(okf.in_itself(loop), loop)
        self.assertIsNone(okf.in_itself(chain(5000, scalar("a"))))
        block = chain(5000, scalar("a\n---\n", 2, 5, "|"))
        self.assertTrue(okf.in_written_value(block, 3))
        self.assertFalse(okf.in_written_value(block, 5))
        root = chain(5000, scalar("x"))
        expected = root
        for _ in range(okf.MAX_NESTING):
            expected = expected.value[0]
        self.assertIs(okf.too_deep(root), expected)
        self.assertIsNone(okf.too_deep(chain(okf.MAX_NESTING, scalar("x"))))


class Sources(Base):
    def sources(self, lines, counts=None):
        self.put("HERBS/Sage leaf.md", note())
        self.put("HERBS/Held.md", note(draft="true"))
        self.put("_raw/processed/2026-05-03_article.md", "raw\n")
        self.put("HERBS/Mint.md", f"---\ntype: x\n{lines}date: 2026-05-01  # kept\n---\nB\n")
        folder, report = self.export()
        text = (folder / "HERBS/Mint.md").read_text(encoding="utf-8")
        self.assertIn("\ndate: 2026-05-01  # kept\n---\nB\n", text)
        if counts:
            self.assertEqual(report["sources"], {"url": 0, "note": 0, "description": 0, **counts})
        h = self.header(folder, "HERBS/Mint.md")
        self.assertNotIn("source", h)
        return h.get("sources")

    OUT = "file of the base, not in this copy: "

    def test_every_kind_of_value(self):
        got = self.sources(
            "sources:\n"
            '  - "_raw/processed/2026-05-03_article.md"  # archived\n'
            "  - https://example.org/a#part\n"
            "  # a comment between\n"
            '  - "[[Sage leaf]]"\n'
            "  - HERBS/Sage leaf.md\n"
            "  - content/HERBS/Held.md\n"
            '  - "_raw/inbox/gone.pdf"\n'
            "  - A talk at the garden fair\n"
            "  - Fairground\n"
            "  - /r/herbs\n"
            '  - "[A page](https://example.org/b)"\n'
            "  - two pages https://example.org/c https://example.org/d\n",
            {"url": 2, "note": 2, "description": 7})
        self.assertEqual(got, [
            {"resource": self.OUT + "_raw/processed/2026-05-03_article.md"},
            {"resource": "https://example.org/a#part"},
            {"resource": "/HERBS/Sage%20leaf.md"},
            {"resource": "/HERBS/Sage%20leaf.md"},
            {"resource": self.OUT + "HERBS/Held.md"},
            {"resource": self.OUT + "_raw/inbox/gone.pdf"},
            {"resource": "A talk at the garden fair"},
            {"resource": "source as written in the base: Fairground"},
            {"resource": "source as written in the base: /r/herbs"},
            {"resource": "https://example.org/b", "title": "[A page](https://example.org/b)"},
            {"resource": "two pages https://example.org/c https://example.org/d"}])

    def test_ways_to_write_them(self):
        url = {"resource": "https://example.org/a"}
        for lines, want in {
                "source: https://example.org/a\n": [url],
                "source: 'https://example.org/a'  # note\n": [url],
                "sources: [https://example.org/a,\n  A long walk]\n": [url, {"resource": "A long walk"}],
                "sources:\n- https://example.org/a\n\n": [url],
                "source: |\n  A long\n  walk\n": [{"resource": "A long\nwalk"}],
                "source: A long walk\nmid: 1\nsources: [https://example.org/a]\n":
                    [{"resource": "A long walk"}, url],
                "source: [[Sage leaf]]\n": [{"resource": "/HERBS/Sage%20leaf.md"}],
                "sources:\n  - [[Sage leaf|leaf]]\n": [{"resource": "/HERBS/Sage%20leaf.md"}],
                "source: 2024\n": [{"resource": "source as written in the base: 2024"}],
                "source: ''\nsources: []\n": None,
        }.items():
            with self.subTest(lines):
                self.assertEqual(self.sources(lines), want)
                shutil.rmtree(self.area / "copy")

    def test_a_path_from_the_folder_of_the_note(self):
        """It names one of two notes with the name, in the header and in the text."""
        self.put("A/Sage leaf.md", note())
        for source, path in ("./Sage leaf", "/HERBS/Sage%20leaf.md"), ("../A/Sage leaf", "/A/Sage%20leaf.md"):
            with self.subTest(source):
                self.put("TEXT/Two.md", note("[[../HERBS/Sage leaf|one]] [[../A/Sage leaf|other]]\n"))
                self.assertEqual(self.sources(f"source: '[[{source}]]'\n"), [{"resource": path}])
                self.assertIn("[one](../HERBS/Sage%20leaf.md) [other](../A/Sage%20leaf.md)",
                              (self.area / "copy/TEXT/Two.md").read_text(encoding="utf-8"))
                shutil.rmtree(self.area / "copy")

    def test_a_source_with_the_name_of_a_note(self):
        """A note is often named after its source: the link is to that file, not to the note."""
        for name, text in (("Sage leaf", "Sage leaf"), ("No such note", "No such note"),
                           ("Mint", "source as written in the base: Mint")):
            with self.subTest(name):
                self.assertEqual(self.sources(f"source: '[[_raw/processed/{name}]]'\n"),
                                 [{"resource": text}])
                shutil.rmtree(self.area / "copy")

    def test_entries_that_are_mappings(self):
        got = self.sources(
            "sources:\n  - {id: a, resource: _raw/processed/2026-05-03_article.md, author: 'team:x'}\n"
            "  - title: A long walk\n  - author: me\n")
        self.assertEqual(got, [
            {"id": "a", "resource": self.OUT + "_raw/processed/2026-05-03_article.md", "author": "team:x"},
            {"title": "A long walk", "resource": "A long walk"},
            {"author": "me", "resource": "source without an address in the base"}])

    def test_sources_that_need_no_change_keep_their_bytes(self):
        text = "---\ntype: x\nsources:\n  - resource: https://example.org/a   # kept\n---\nB\n"
        self.put("HERBS/Mint.md", text)
        folder, report = self.export()
        self.assertEqual((folder / "HERBS/Mint.md").read_text(encoding="utf-8"), text)
        self.assertEqual(report["sources"]["url"], 1)


class Links(Base):
    def setUp(self):
        super().setUp()
        self.put("HERBS/Mint.md", note())
        self.put("TREES/Źródła (old) wiedzy.md", note())
        self.put("TREES/deep/Oak.md", note())
        self.put("ATTACHMENTS/shot 1.png", b"\x89PNG")
        self.put("templates/plant.md", note())

    def test_rows_of_the_table(self):
        path = "../TREES/%C5%B9r%C3%B3d%C5%82a%20%28old%29%20wiedzy.md"
        rows = [
            ("[[Mint]]", "[Mint](Mint.md)", "to_note"),
            ("[[HERBS/Mint]]", "[Mint](Mint.md)", "to_note"),
            ("[[mint]]", "[mint](Mint.md)", "to_note"),
            ("[[Źródła (old) wiedzy|sources]]", f"[sources]({path})", "to_note"),
            ("[[Oak#Bark]]", "[Oak > Bark](../TREES/deep/Oak.md)", "to_note"),
            ("[[Oak#Bark#Inner]]", "[Oak > Bark > Inner](../TREES/deep/Oak.md)", "to_note"),
            ("[[Oak#^b1]]", "[Oak](../TREES/deep/Oak.md)", "to_note"),
            ("[[Oak#Bark|bark]]", "[bark](../TREES/deep/Oak.md)", "to_note"),
            ("![[Oak]]", "[Oak](../TREES/deep/Oak.md)", "to_note"),
            ("[[Start]]", "[Start](Start.md)", "to_note"),
            ("[[#Heading here]]", "Heading here", "same_note"),
            ("[[#^b1]]", "^b1", "same_note"),
            ("[[#Heading here|up]]", "up", "same_note"),
            ("[[Not written yet]]", "Not written yet", "no_such_note"),
            ("[[FAR/Not written|soon]]", "soon", "no_such_note"),
            ("[[C#]]", "C#", "no_such_note"),
            ("Template: [[templates/plant]]", "Template: plant", "file"),
            ("![[shot 1.png|300]]", "shot 1.png", "file"),
            ("[[shot 1.png|the shot]]", "the shot", "file"),
            ("![[gone.png]]", "gone.png", "file"),
        ]
        self.put("HERBS/Start.md", note("".join(f"- {a}\n" for a, _, _ in rows)))
        folder, report = self.export()
        self.assertEqual(self.body(folder, "HERBS/Start.md").split("\n"),
                         [f"- {b}" for _, b, _ in rows])
        kinds = [k for _, _, k in rows]
        self.assertEqual({k: report["links"][k] for k in set(kinds)},
                         {k: kinds.count(k) for k in set(kinds)})
        self.assertFalse(list(folder.rglob("*.png")))

    def test_table_heading_and_quote(self):
        self.assertEqual(
            self.converted("| a | b |\n|---|---|\n| [[Mint\\|x]] | [[Mint]] |\n\n## On [[Mint]]\n\n> [[Mint]]"),
            "| a | b |\n|---|---|\n| [x](Mint.md) | [Mint](Mint.md) |\n\n## On [Mint](Mint.md)\n\n> [Mint](Mint.md)")

    def test_text_that_markdown_would_read_as_formatting(self):
        self.assertEqual(self.converted(
            "[[snake_case]] [[__init__]]\n[[1. Intro]]\n[[- dash|- dash]]\n[[Mint|see [1]]\n[[Mint|**m**]]"),
            "snake_case \\_\\_init\\_\\_\n1\\. Intro\n\\- dash\n[see \\[1](Mint.md)\n[**m**](Mint.md)")

    def test_what_is_not_a_wikilink(self):
        same = ("[[1]](https://example.org/a) \\[[Mint]] [[ ]] [[]] [[1, 2], [3, 4]]\n"
                "[[over\nlines]]\n"
                "`[[Mint]]` ``a ` [[Mint]]``\n"
                "```\n[[Mint]]\n```\n"
                "~~~ text\n[[Mint]]\n```\n[[Mint]]\n~~~\n"
                "````\n```\n[[Mint]]\n```\n````\n"
                "> [!tip]\n> ```\n> [[Mint]]\n> ```\n"
                "- ```\n  [[Mint]]\n  ```")
        self.assertEqual(self.converted(same), same)
        self.assertEqual(sum(self.links.values()), 0)

    def test_links_next_to_code(self):
        for line, want in {
                "a lone ` and [[Mint]]": "a lone ` and [Mint](Mint.md)",
                "\\`[[Mint]]`": "\\`[Mint](Mint.md)`",
                "    [[Mint]]": "    [Mint](Mint.md)",
                "~~~\nx\n~~~\n[[Mint]]": "~~~\nx\n~~~\n[Mint](Mint.md)",
                "> ```\n> x\n\n[[Mint]]": "> ```\n> x\n\n[Mint](Mint.md)",
                "``` not a fence ``` [[Mint]]": "``` not a fence ``` [Mint](Mint.md)",
                "[[Mint|the `mint` one]]": "[the `mint` one](Mint.md)",
                "[[[Mint]]]": "[[Mint](Mint.md)]",
                "[[Mint]](2024)": "[Mint](Mint.md)(2024)",
                "```\nnever closed\n[[Mint]]": "```\nnever closed\n[[Mint]]",
        }.items():
            with self.subTest(line):
                self.assertEqual(self.converted(line), want)
                shutil.rmtree(self.area / "copy")

    def test_ordinary_links_stay_and_are_counted(self):
        same = ("[m](Mint.md) [m](../TREES/deep/Oak.md#bark \"Oak\") [dead](Gone.md) ![s](../ATTACHMENTS/shot%201.png)\n"
                "[w](https://example.org) [h](#part) <https://example.org> [z](<Mint.md>)\n"
                "`[c](Mint.md)`\n\n[r]: ../TREES/deep/Oak.md\n[u]: https://example.org\n[^1]: Mint.md")
        self.put("HERBS/Start.md", note(same + "\n[[Mint]]\n"))
        folder, report = self.export()
        self.assertEqual(self.body(folder, "HERBS/Start.md"), same + "\n[Mint](Mint.md)")
        self.assertEqual(report["links"]["ordinary"], 6)
        self.assertEqual(report["readable_links"], {"before": 4, "after": 5})

    def test_left_out_and_unselected_notes_get_one_rule(self):
        self.put("HERBS/Held.md", note(private="true"))
        self.assertEqual(self.converted("[[Held]] [[Held|h]] [[Oak]]", "HERBS"), "Held h Oak")
        self.assertEqual(self.links["not_in_copy"], 3)

    def test_counts_add_up(self):
        text = ("[[Mint]] [[Mint|a]] ![[Oak]] [[Nope]] [[#H]] ![[shot 1.png]] `[[Mint]]`\n"
                "[[templates/plant]] [o](Mint.md)\n")
        self.put("HERBS/Start.md", note(text))
        self.put("HERBS/Second.md", note("[[Start]] and [[Held]]\n"))
        self.put("HERBS/Held.md", note(draft="true"))
        found = len(WIKILINK.findall(text)) - 1 + 2
        report = self.preview()
        links, readable = report["links"], report["readable_links"]
        self.assertEqual(sum(links[k] for k in okf.WIKILINK_KINDS), found)
        self.assertEqual(readable["after"] - readable["before"], links["to_note"])
        self.assertEqual(readable["before"], 1)


class SameNoteAsGraph(Base):
    """The script's own resolver against graph.md, built by build_indexes.py for this base."""

    def test_names_mean_what_graph_md_shows(self):
        self.put("B/Twin.md", note("One.\n"))
        self.put("a/Twin.md", note("Two.\n"))
        self.put("C/Twin.md", note("Three.\n"))
        self.put("S/Twin.md", note("Four.\n"))
        self.put("C/Źródło wiedzy.md", note())
        self.put("C/Guide to AGENTS.md.md", note())
        self.put("C/Held.md", note(draft="true"))
        self.put("templates/plant.md", note())
        self.put("C/plant.md", note())
        targets = ["Twin", "C/Twin", "X/Twin", "a/Twin", "Źródło wiedzy", "Guide to AGENTS.md",
                   "Held", "Nope", "templates/plant", "Twin.md", "S/Start", "C/Źródło wiedzy",
                   "plant", "../templates/plant", "_raw/x/plant", "ATTACHMENTS/plant", "_graveyard/plant",
                   "../B/Twin", "./Twin", "../c/Twin", "../X/Twin", "./B/Twin", "../S/../C/Twin", "../"]
        self.put("S/Start.md", note("".join(
            f"[[{t}{tail}]]\n" for t, tail in zip(targets, ["", "|x", "#H", "#^b", "\\|y"] * 5))))
        (self.root / "content/_indexes").mkdir()
        r = subprocess.run([sys.executable, str(BUILD_INDEXES)], cwd=self.root,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        graph = (self.root / "content/_indexes/graph.md").read_text(encoding="utf-8")
        line = next(x for x in graph.splitlines() if x.startswith("S/Start -> "))
        shown = line.removeprefix("S/Start -> ").split(", ")
        self.assertEqual(len(shown), len(targets))
        notes, _ = okf.walk(self.root / "content")
        names = okf.Names(notes)
        for target, node in zip(targets, shown):
            with self.subTest(target):
                self.assertEqual(names.find(target, "S/Start"), node if node + ".md" in notes else None)
        # Where graph.md shows no note, letter case does not count, as in lint.
        self.assertEqual(names.find("źródło WIEDZY", "S/Start"), "C/Źródło wiedzy")

    def test_notes_are_the_nodes_of_graph_md(self):
        for path in ("A/One.md", "_raw/a.md", "A/_x.md", "A/x.template.md", "templates/t.md",
                     "A/templates/t.md", "_index.md", "Root.md", "A/_y/Two.md", ".trash/Three.md"):
            self.put(path, note())
        (self.root / "content/_indexes").mkdir()
        r = subprocess.run([sys.executable, str(BUILD_INDEXES)], cwd=self.root,
                           capture_output=True, text=True)
        notes, _ = okf.walk(self.root / "content")
        self.assertIn(f"notes={len(notes)} ", r.stdout)

    def test_a_link_never_moves_to_another_note_of_the_same_name(self):
        self.put("A/Twin.md", note())
        self.put("B/Twin.md", note())
        self.put("B/Start.md", note("[[Twin]] [[B/Twin]]\n"))
        folder, _ = self.export("B")
        self.assertEqual(self.body(folder, "B/Start.md"), "Twin [Twin](Twin.md)")


class Indexes(Base):
    def test_top_and_folders(self):
        self.put("HERBS/Mint tea.md", note(title='"Tea [hot]"', summary='"A [[Sage|leaf]] drink\n  for two."'))
        self.put("HERBS/WILD/Sage.md", note(title="2024"))
        self.put("TREES/deep/Oak.md", note(title=None))
        self.put("Loose.md", note(title='"Loose"'))
        folder, report = self.export("--title", 'My "garden"')
        top = (folder / "index.md").read_text(encoding="utf-8")
        head = yaml.safe_load(top.split("---\n")[1])
        self.assertEqual(sorted(head), ["description", "okf_version", "title"])
        self.assertEqual((head["okf_version"], head["title"]), ("0.3", 'My "garden"'))
        self.assertIn('okf_version: "0.3"\n', top)
        for text in (head["description"], top.split("---\n", 2)[2]):
            self.assertIn("own tools", text)
            self.assertIn("unchanged", text)
            self.assertIn("not send it on", text)
        self.assertIn("* [HERBS](HERBS/index.md) - 2 notes\n", top)
        self.assertIn("* [TREES](TREES/index.md) - 1 note\n", top)
        self.assertTrue(top.endswith("# Notes\n\n* [Loose](Loose.md)\n"), top)
        self.assertEqual((folder / "HERBS/index.md").read_text(encoding="utf-8"),
                         "# Folders\n\n* [WILD](WILD/index.md) - 1 note\n\n"
                         "# Notes\n\n* [Tea \\[hot\\]](Mint%20tea.md) - A leaf drink for two.\n")
        self.assertEqual((folder / "HERBS/WILD/index.md").read_text(encoding="utf-8"),
                         "# Notes\n\n* [2024](Sage.md)\n")
        self.assertEqual((folder / "TREES/deep/index.md").read_text(encoding="utf-8"),
                         "# Notes\n\n* [Oak](Oak.md)\n")

    def test_every_note_can_be_reached_from_the_top(self):
        for path in ("A/One.md", "A/B/C/Two (x).md", "Żaba/Three.md", "Four.md"):
            self.put(path, note())
        folder, _ = self.export()
        todo, seen = [folder / "index.md"], set()
        while todo:
            page = todo.pop()
            for target in re.findall(r"^\* \[.*?\]\((\S+)\)", page.read_text(encoding="utf-8"), re.M):
                p = (page.parent / okf.unquote(target)).resolve()
                self.assertTrue(p.is_file(), target)
                (todo.append(p) if p.name == "index.md" else seen.add(p))
        notes = {p for p in folder.rglob("*.md") if p.name != "index.md"}
        self.assertEqual(seen, notes)
        self.assertEqual(len(notes), 4)

    def test_title_is_the_folder_of_the_base_unless_given(self):
        self.put("HERBS/Mint.md", note())
        self.assertEqual(self.preview()["title"], "garden")


class PreviewAndExport(Base):
    def test_same_numbers_under_the_same_names(self):
        self.put("HERBS/Mint.md", note("[[Sage]] [[Nope]]\n", source="_raw/a.md"))
        self.put("HERBS/Sage.md", note("[[Mint]]\n"))
        self.put("HERBS/Held.md", note(draft="true"))
        out = str(self.area / "copy")
        planned = self.preview("--out", out)
        _, done = self.export()
        self.assertEqual((planned.pop("mode"), done.pop("mode")), ("preview", "export"))
        self.assertEqual(planned, done)
        self.assertEqual(list(done), ["title", "target", "folders", "notes", "left_out", "links",
                                      "sources", "readable_links", "problems"])
        self.assertEqual(done["readable_links"], {"before": 0, "after": 2})

    def test_command_line(self):
        self.put("HERBS/Mint.md", note("[[Źdźbło]]\n"))
        r = subprocess.run([sys.executable, str(SCRIPT), "--preview"], cwd=self.root, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.decode("utf-8"))["links"]["no_such_note"], 1)
        r = subprocess.run([sys.executable, str(SCRIPT), "--nope"], cwd=self.root, capture_output=True)
        self.assertEqual(r.returncode, 1)
        r = subprocess.run([sys.executable, str(SCRIPT)], cwd=self.area, capture_output=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn(b"content", r.stderr)


class WhereItGoes(Base):
    def setUp(self):
        super().setUp()
        self.put("HERBS/Mint.md", note())

    def test_default_name_and_the_next_free_one(self):
        with mock.patch.object(okf, "today", lambda: "2026-05-01"):
            for name in ("garden-okf-2026-05-01", "garden-okf-2026-05-01-2", "garden-okf-2026-05-01-3"):
                code, report, err = self.run_main()
                self.assertEqual(code, 0, err)
                self.assertEqual(Path(report["target"]), self.area / name)
                self.assertTrue((self.area / name / "HERBS/Mint.md").is_file())

    def refused(self, *args):
        before = sorted(p for p in self.area.rglob("*"))
        code, report, err = self.run_main(*args)
        self.assertEqual((code, report), (1, None), err)
        self.assertEqual(sorted(p for p in self.area.rglob("*")), before)
        return err

    def test_target_that_exists(self):
        (self.area / "copy").mkdir()
        self.assertIn("copy-2", self.refused("--out", str(self.area / "copy")))
        (self.area / "file").write_text("x", encoding="utf-8")
        self.assertIn("exists", self.refused("--out", str(self.area / "file")))
        self.assertIn("exists", self.refused("--preview", "--out", str(self.area / "copy")))

    def test_target_inside_the_base(self):
        for out in (self.root, self.root / "copy", self.root / "content/HERBS/copy",
                    self.area / "x" / ".." / "garden" / "copy"):
            self.assertIn("base", self.refused("--out", str(out)))

    def test_parent_that_does_not_exist(self):
        self.assertIn("nowhere", self.refused("--out", str(self.area / "nowhere/copy")))

    def test_public_is_refused_with_the_reason(self):
        for args in (["--public"], ["--public", "--preview"], ["--public", "HERBS"]):
            err = self.refused(*args)
            self.assertIn("privacy", err)
            self.assertIn("without --okf", err)


class WhenItFails(Base):
    def setUp(self):
        super().setUp()
        self.put("HERBS/Mint.md", note("[[Sage]]\n"))
        self.put("HERBS/Sage.md", note())
        self.out = self.area / "copy"

    def test_a_failed_check_leaves_nothing(self):
        with mock.patch.object(okf, "link_path", lambda *a: "Gone.md"):
            code, report, _ = self.run_main("--out", str(self.out))
        self.assertEqual((code, self.neighbours()), (2, []))
        self.assertTrue(any("HERBS/Mint.md" in p and "Gone.md" in p for p in report["problems"]),
                        report["problems"])
        with mock.patch.object(okf, "link_path", lambda *a: "Gone.md"):
            code, again, _ = self.run_main("--preview", "--out", str(self.out))
        self.assertEqual((code, again["problems"]), (2, report["problems"]))

    def test_what_was_written_is_what_is_checked(self):
        real = okf.write_files

        def spoil(folder, files):
            real(folder, files)
            (folder / "HERBS/Mint.md").write_text("[[left]]\n", encoding="utf-8")
            (folder / "extra.md").write_text("x\n", encoding="utf-8")
        with mock.patch.object(okf, "write_files", spoil):
            code, report, _ = self.run_main("--out", str(self.out))
        self.assertEqual((code, self.neighbours()), (2, []))
        self.assertTrue(any("extra.md" in p for p in report["problems"]))
        self.assertTrue(any("[[left]]" in p for p in report["problems"]))

    def test_exception_and_ctrl_c_leave_nothing(self):
        for error, want in ((OSError("disk full"), 1), (KeyboardInterrupt(), 130)):
            for where in ("write_files", "read_files", "check", "move"):
                with self.subTest(where, error=error):
                    seen = []

                    def fail(*args, **kwargs):
                        seen.append(self.neighbours())
                        raise error
                    with mock.patch.object(okf, where, fail):
                        code, report, err = self.run_main("--out", str(self.out))
                    self.assertEqual((code, report, self.neighbours()), (want, None, []), err)
                    self.assertTrue(seen[0][0].endswith(".unfinished"), seen)
                    self.assertTrue(err)

    def test_an_error_nobody_expected_is_cleaned_up_too(self):
        with mock.patch.object(okf, "check", side_effect=RuntimeError("bug")):
            with self.assertRaises(RuntimeError):
                self.run_main("--out", str(self.out))
        self.assertEqual(self.neighbours(), [])

    def test_folder_that_cannot_be_removed_is_named(self):
        with mock.patch.object(okf, "write_files", side_effect=OSError("disk full")), \
                mock.patch.object(okf.shutil, "rmtree", side_effect=PermissionError("in use")), \
                mock.patch.object(okf.time, "sleep"):
            code, report, err = self.run_main("--out", str(self.out))
        self.assertEqual((code, report), (3, None))
        left = self.neighbours()
        self.assertEqual(len(left), 1)
        self.assertIn(left[0], err)
        self.assertIn("disk full", err)


class Conformance(unittest.TestCase):
    """check() on files nobody converted: OKF 0.3 §11.1 and the links."""
    INDEX = "---\nokf_version: \"0.3\"\n---\n\n# Notes\n\n* [A](A.md)\n"

    def problems(self, **files):
        files = {k.replace("__", "/") + ".md": v for k, v in files.items()}
        return okf.check({"index.md": self.INDEX, "A.md": "---\ntype: x\n---\nB\n", **files}, {})

    def test_good_copy(self):
        self.assertEqual(self.problems(), [])
        self.assertEqual(self.problems(D__index="# Notes\n\n* [A](../A.md) - x\n"), [])

    def test_bad_ones(self):
        for name, files in {
                "empty header": {"B": "---\n---\nB\n"},
                "list": {"B": "---\n- a\n---\nB\n"},
                "loose end": {"B": "---\na: 1\n--- \nB\n"},
                "not closed": {"B": "---\na: 1\n"},
                "bom": {"B": "\ufeff---\na: 1\n---\n"},
                "key twice": {"B": "---\na: 1\na: 2\n---\n"},
                "reserved name": {"D__Index": "# Notes\n\n* [A](../A.md)\n"},
                "log": {"D__log": "x\n"},
                "header below the top": {"D__index": "---\na: 1\n---\n# Notes\n\n* [A](../A.md)\n"},
                "no entries": {"D__index": "# Notes\n\ntext\n"},
                "entry before a heading": {"D__index": "* [A](../A.md)\n"},
                "empty section": {"D__index": "# Folders\n\n# Notes\n\n* [A](../A.md)\n"},
                "wikilink": {"B": "see [[A]]\n"},
                "dead link": {"B": "[x](Gone.md)\n"},
                "wrong case": {"B": "[x](a.md)\n"},
                "outside": {"B": "[x](../A.md)\n"},
                "dead source": {"B": "---\nsources:\n- resource: /Gone.md\n---\n"},
                "source without resource": {"B": "---\nsources:\n- title: x\n---\n"},
        }.items():
            with self.subTest(name):
                self.assertEqual(len(self.problems(**files)), 1, self.problems(**files))

    def test_top_index_must_name_the_version(self):
        self.assertEqual(len(okf.check({"index.md": "# Notes\n\n* [A](A.md)\n", "A.md": "x\n"}, {})), 1)
        self.assertEqual(len(okf.check({"A.md": "x\n"}, {})), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
