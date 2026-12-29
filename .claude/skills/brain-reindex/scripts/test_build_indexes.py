"""build_indexes.py ends a note's frontmatter where /b:lint ends it (lint_scan.split_fm).

Run: python -m unittest test_build_indexes (from this folder). The script runs as a
subprocess in a temporary base: importing it would rewrite the indexes of this one."""

import importlib.util
import io
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "build_indexes.py"
LINT_SCAN = HERE.parents[1] / "brain-lint" / "scripts" / "lint_scan.py"
INDEXES = ("catalog.md", "graph.md", "vault-map.md")
# - **title** | type | date | [tags] | summary | → links
ROW = re.compile(r"^- \*\*(.*)\*\* \| (.*?) \| (.*?) \| \[(.*?)\] \| (.*) \| → (.*)$")


def build(notes):
    """The three indexes the script writes for a base of these notes, {path below content/:
    bytes}, as {file name: text}. The notes are written as bytes, so their line ends stay."""
    with tempfile.TemporaryDirectory() as tmp:
        content = Path(tmp) / "content"
        (content / "_indexes").mkdir(parents=True)
        for path, data in notes.items():
            (content / path).parent.mkdir(parents=True, exist_ok=True)
            (content / path).write_bytes(data)
        run = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp, capture_output=True,
                             text=True, encoding="utf-8")
        if run.returncode:
            raise AssertionError(f"build_indexes.py failed:\n{run.stdout}\n{run.stderr}")
        return {name: (content / "_indexes" / name).read_text(encoding="utf-8")
                for name in INDEXES}


def catalog_rows(catalog):
    """{folder: [(title, type, date, tags, summary)]} from catalog.md."""
    rows, folder = {}, None
    for line in catalog.splitlines():
        if line.startswith("## "):
            folder = line[3:]
            rows[folder] = []
        elif folder and ROW.match(line):
            rows[folder].append(ROW.match(line).groups()[:5])
    return rows


class DashesInAValue(unittest.TestCase):
    """The note from the bug report: an indented `---` inside a `|` block."""

    NOTE = ("---\n"
            "type: tool\n"
            "summary: |\n"
            "  a\n"
            "  ---\n"
            "title: N\n"
            "tags: [x]\n"
            "date: 2026-01-02\n"
            'related: "[[Other]]"\n'
            "---\n"
            "See [[Real]].\n")

    @classmethod
    def setUpClass(cls):
        cls.indexes = build({"T/block.md": cls.NOTE.encode("utf-8")})

    def test_catalog_has_every_key(self):
        self.assertEqual(catalog_rows(self.indexes["catalog.md"]),
                         {"T": [("N", "tool", "2026-01-02", "x", "a ---")]})

    def test_vault_map_counts_the_tag(self):
        cloud = self.indexes["vault-map.md"].split("## Tag Cloud\n", 1)[1].split("\n", 1)[0]
        self.assertEqual(cloud, "x:1")

    def test_only_the_body_gives_edges(self):
        graph = self.indexes["graph.md"]
        self.assertIn("T/block -> Real\n", graph)
        self.assertNotIn("Other", graph)


def load_lint_scan():
    spec = importlib.util.spec_from_file_location("lint_scan_for_reindex", LINT_SCAN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Every header has these keys; {n} is the case's name, so each note's values are its own.
KEYS = "type: tool\ntitle: T-{n}\ntags: [t-{n}]\n"
HEADERS = {
    "plain": "---\n{k}---\nBody\n",
    "pipe": "---\nsummary: |\n  a\n  ---\n{k}---\nBody\n",
    "fold": "---\nsummary: >\n  a\n  ---\n{k}---\nBody\n",
    "double-quoted": '---\nsummary: "a\n  ---\n  b"\n{k}---\nBody\n',
    "single-quoted": "---\nsummary: 'a\n  ---\n  b'\n{k}---\nBody\n",
    "plain-continued": "---\nsummary: a\n  ---\n{k}---\nBody\n",
    "nested-pipe": "---\nmeta:\n  text: |\n    a\n    ---\n{k}---\nBody\n",
    "end-with-space-in-front": "---\n{k}publish: false\n ---\nBody\n",
    "end-with-space-in-front-and-rule": "---\n{k}publish: false\n ---\nBody\n\n---\n\nMore\n",
    "closing-space": "---\n{k}--- \nBody\n",
    "closing-tab": "---\n{k}---\t\nBody\n",
    "closing-four": "---\n{k}----\nBody\n",
    "closing-x": "---\n{k}---x\nBody\n",
    "opening-space": "--- \n{k}---\nBody\n",
    "opening-tab": "---\t\n{k}---\nBody\n",
    "opening-four": "----\n{k}---\nBody\n",
    "quoted-four-at-column-0": '---\n{k}note: "a\n----\n  b"\n---\nBody\n',
    "no-closing-line": "---\n{k}Body\n",
    "empty": "---\n---\nBody\n",
    "none": "Body\n",
}
CRLF = ("pipe", "end-with-space-in-front", "closing-four")


class RepeatedAliases(unittest.TestCase):
    """A header whose aliases repeat too much is one that does not load; it does not hold up
    the build. test_alias_limit.py of brain-lint compares the check with lint's."""

    def test_only_their_note_loses_its_header(self):
        notes = {"plain/Mint.md": b"---\ntype: tool\ntitle: Mint\n---\nBody\n",
                 "twice/Twice.md": b"---\ntype: tool\na: &x [t1]\ntags: *x\n---\nBody\n",
                 "loop/Loop.md": b"---\ntype: tool\nrel: &x [*x]\n---\nBody\n"}
        for name, item in {"list": "[{0}, {0}]", "merge": "{{<<: [{0}, {0}]}}"}.items():
            lines = ["v0: &v0 {k: x}"] + [f"v{i}: &v{i} " + item.format(f"*v{i - 1}")
                                          for i in range(1, 40)]
            for key in ("summary", "tags"):
                text = "---\ntype: tool\n" + "\n".join(lines) + f"\n{key}: *v39\n---\nBody\n"
                notes[f"{name}-{key}/N.md"] = text.encode("utf-8")
        rows = catalog_rows(build(notes)["catalog.md"])
        self.assertEqual({folder: [r[:2] + r[3:4] for r in found] for folder, found in rows.items()},
                         {"plain": [("Mint", "tool", "")], "twice": [("Twice", "tool", "t1")],
                          "loop": [("Loop", "tool", "")],
                          **{f"{name}-{key}": [("N", "untyped", "")]
                             for name in ("list", "merge") for key in ("summary", "tags")}})


class HeaderThatDoesNotLoad(unittest.TestCase):
    """PyYAML raises more than YAMLError: ValueError for an impossible date, KeyError for a
    value that does not fit its tag, RecursionError for deep nesting."""

    def test_only_its_note_loses_its_header(self):
        headers = {"date": "---\ndate: 2026-02-30\n", "tag": "---\nn: !!bool x\n",
                   "comment": "--- # c\ndate: 2026-02-30\n",
                   "deep": "---\nn: " + "[" * 5000 + "]" * 5000 + "\n"}
        notes = {f"{name}/N.md": f"{header}type: tool\n---\nBody\n".encode("utf-8")
                 for name, header in headers.items()}
        notes["plain/Mint.md"] = b"---\ntype: tool\ntitle: Mint\n---\nBody\n"
        rows = catalog_rows(build(notes)["catalog.md"])
        self.assertEqual({folder: [r[:2] for r in found] for folder, found in rows.items()},
                         {"plain": [("Mint", "tool")],
                          **{name: [("N", "untyped")] for name in headers}})


class SameKeysAsLint(unittest.TestCase):
    """On one table of headers, catalog.md has the title, type and tags lint reads."""

    @classmethod
    def setUpClass(cls):
        cls.lint = load_lint_scan()
        cls.notes = {}
        for name, header in HEADERS.items():
            text = header.format(k=KEYS.format(n=name))
            cls.notes[name] = text.encode("utf-8")
            if name in CRLF:
                cls.notes[name + "-crlf"] = text.replace("\n", "\r\n").encode("utf-8")
        cls.rows = catalog_rows(build({f"{name}/note.md": data
                                       for name, data in cls.notes.items()})["catalog.md"])

    def read_by_lint(self, data):
        """The header as lint takes it, loaded by PyYAML; {} where lint finds none or it does
        not load. Read in text mode, as both scripts read a note."""
        text = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8").read()
        split = self.lint.split_fm(text)
        if split is None:
            return {}
        try:
            meta = yaml.safe_load(split[0])
        except yaml.YAMLError:
            return {}
        return meta if isinstance(meta, dict) else {}

    def test_title_type_and_tags_are_lints(self):
        for name, data in self.notes.items():
            with self.subTest(header=name):
                meta = self.read_by_lint(data)
                tags = meta.get("tags") or []
                expected = (str(meta.get("title") or "note").strip(),
                            meta.get("type") or "untyped",
                            ", ".join(str(t).strip() for t in tags))
                self.assertEqual([row[:2] + row[3:4] for row in self.rows[name]], [expected])

    def test_the_table_covers_both_kinds_of_reading(self):
        """The table holds headers lint reads and headers it does not, so the test above
        cannot pass with a builder that reads everything or nothing."""
        read = {name for name, data in self.notes.items() if self.read_by_lint(data)}
        self.assertIn("pipe", read)
        self.assertIn("closing-four", read)
        self.assertNotIn("end-with-space-in-front", read)
        self.assertNotIn("quoted-four-at-column-0", read)


if __name__ == "__main__":
    unittest.main()
