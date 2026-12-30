#!/usr/bin/env python3
"""Aliases that repeat too much: lint, the OKF export, the index builder and /b:watch each
find such a frontmatter before they load it, with their own copy of repeated_too_often().
This suite compares the copies and what lint and the export say, and skips the skills this
base does not have. Run: python -m unittest -v test_alias_limit"""

import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path

import lint_scan

try:
    import yaml
except ImportError:
    yaml = None

SKILLS = Path(__file__).resolve().parents[2]
COPIES = ("brain-lint/scripts/lint_scan.py", "brain-export/scripts/okf_export.py",
          "brain-reindex/scripts/build_indexes.py", "brain-watch/scripts/watch.py")
PROBLEM = "aliases that repeat more than 10000 values"


def chain(n, item):
    """n lines, each made from the line above it."""
    return "\n".join(["v0: &v0 {k: x}"] + [f"v{i}: &v{i} " + item.format(f"*v{i - 1}")
                                           for i in range(1, n)])


# frontmatter: the line lint and the export name, or None when they load it
HEADERS = {
    "a list of lists": (chain(40, "[{0}, {0}]"), 13),
    "a mapping of mappings": (chain(40, "{{a: {0}, b: {0}}}"), 12),
    "a merge of merges": (chain(40, "{{<<: [{0}, {0}]}}"), 12),
    "one value many times": ("a: &a [" + "x, " * 200 + "x]\nb: [" + "*a, " * 60 + "*a]", 3),
    "a long text many times": ("a: &a " + "x" * 50_000 + "\nb: [" + "*a, " * 30 + "*a]", 3),
    "a short chain": (chain(8, "[{0}, {0}]"), None),
    "a value used twice": ("a: &a [1, 2]\nb: *a", None),
    "a long list without aliases": ("a: [" + "x, " * 20_000 + "x]", None),
    "a long text used twice": ("a: &a " + "x" * 50_000 + "\nb: *a", None),
}


@unittest.skipIf(yaml is None, "needs PyYAML")
class AliasLimitTest(unittest.TestCase):
    def lint(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "content" / "T" / "N.md"
            path.parent.mkdir(parents=True)
            path.write_text(text, encoding="utf-8")
            (path.parent / "Other.md").write_text("---\ntype: [\n---\n", encoding="utf-8")
            found = lint_scan.scan(str(Path(d) / "content"))["issues"]["invalid_yaml"]
        self.assertTrue(any("Other.md" in x for x in found), "the scan did not go on")
        return [x.split("content/", 1)[1] for x in found if "N.md" in x]

    def test_lint_names_the_line(self):
        for name, (header, line) in HEADERS.items():
            with self.subTest(name):
                text = f"---\n{header}\ntype: tool\ntitle: N\n---\n\nText.\n"
                self.assertEqual(self.lint(text), [] if line is None else
                                 [f"T/N.md (line={line}, problem={PROBLEM})"])

    def test_the_export_says_the_same(self):
        path = SKILLS / COPIES[1]
        if not path.is_file():
            self.skipTest("brain-export is not installed")
        spec = importlib.util.spec_from_file_location("okf_export_for_limit", path)
        okf = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(okf)
        for name, (header, line) in HEADERS.items():
            with self.subTest(name):
                text = f"---\n{header}\ntype: tool\n---\n\nText.\n"
                if line is None:
                    self.assertEqual(okf.read_header(text).data["type"], "tool")
                else:
                    with self.assertRaisesRegex(okf.HeaderError, f"^line {line}: {PROBLEM}$"):
                        okf.read_header(text)

    def test_a_value_inside_itself(self):
        """Lint names it as a loop; only what such a value repeats besides counts."""
        def name(text):
            found = lint_scan.repeated_too_often(yaml.compose(text))
            return found and found.value
        self.assertIsNone(name("a: &x [1, *x]"))
        self.assertIsNone(name("a: &x {b: [*x, *x]}"))
        self.assertEqual(name("a: &x {<<: *x}"), "a")
        self.assertEqual(name("t: 1\na: &x {b: {<<: [*x, {c: 1}]}}"), "a")
        many = "\n".join(f"  - &k{i} [*x{''.join(f', *k{j}' for j in range(i))}]"
                         for i in range(30))
        self.assertEqual(name(f"a: &x\n{many}"), "a")

    def test_the_limit_itself(self):
        """10,000 repeated values are read, one more is not, whatever the frontmatter is."""
        for shape in ("a: &a x\nb: [{}]", "- &a x\n- [{}]"):
            for count, named in ((lint_scan.MAX_REPEATED, False),
                                 (lint_scan.MAX_REPEATED + 1, True)):
                with self.subTest(shape=shape, count=count):
                    root = yaml.compose(shape.format(", ".join(["*a"] * count)))
                    self.assertEqual(lint_scan.repeated_too_often(root) is not None, named)

    def test_nothing_to_name(self):
        self.assertIsNone(lint_scan.repeated_too_often(None))
        self.assertIsNone(lint_scan.repeated_too_often(yaml.compose("just text")))

    def test_the_copies_are_the_same(self):
        texts = {}
        for copy in COPIES:
            path = SKILLS / copy
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                texts[copy] = [ast.get_source_segment(text, n) for n in ast.parse(text).body
                               if isinstance(n, ast.FunctionDef) and n.name == "repeated_too_often"
                               or isinstance(n, ast.Assign) and n.targets[0].id == "MAX_REPEATED"]
        first = texts[COPIES[0]]
        self.assertEqual(len(first), 2)
        self.assertEqual(texts, dict.fromkeys(texts, first))


if __name__ == "__main__":
    unittest.main()
